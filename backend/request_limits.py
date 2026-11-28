import asyncio
import time
from collections import deque
from dataclasses import dataclass, field

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

JSON_ROUTES = {
    '/api/chat', '/api/voice/synthesize', '/api/eligibility/check', '/api/checklist/generate',
}
CHAT_BUDGETS = {
    '/api/chat': (20, 60, 4),
    '/api/conversations': (8, 40, 8),
}
MAX_JSON_BYTES = 16 * 1024


@dataclass
class RequestBudget:
    per_client: int
    total: int
    concurrent: int
    recent: deque[tuple[float, str]] = field(default_factory=deque)
    active: int = 0


class RequestLimits:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope['type'] != 'http' or scope['method'] != 'POST':
            await self.app(scope, receive, send)
            return
        path = scope['path']
        budget = scope['app'].state.request_budgets.get(path)
        if budget is None:
            if path in JSON_ROUTES:
                await self.read_body(scope, receive, send)
            else:
                await self.app(scope, receive, send)
            return

        client = (scope.get('client') or ('unknown',))[0]
        now = time.monotonic()
        recent = budget.recent
        while recent and recent[0][0] <= now - 60:
            recent.popleft()
        if len(recent) >= budget.total or sum(ip == client for _, ip in recent) >= budget.per_client:
            await self.error(scope, receive, send, 429, 'Too many requests. Try again shortly.', '60')
            return
        if budget.active >= budget.concurrent:
            await self.error(scope, receive, send, 429, 'The service is busy. Try again shortly.', '2')
            return
        recent.append((now, client))
        budget.active += 1
        try:
            if path in JSON_ROUTES:
                await self.read_body(scope, receive, send)
            else:
                await self.app(scope, receive, send)
        finally:
            budget.active -= 1

    async def read_body(self, scope: Scope, receive: Receive, send: Send) -> None:
        body = bytearray()
        try:
            async with asyncio.timeout(10):
                while True:
                    message = await receive()
                    if message['type'] == 'http.disconnect':
                        return
                    chunk = message.get('body', b'')
                    if len(body) + len(chunk) > MAX_JSON_BYTES:
                        await self.error(scope, receive, send, 413, 'The request is too large.')
                        return
                    body.extend(chunk)
                    if not message.get('more_body'):
                        break
        except TimeoutError:
            await self.error(scope, receive, send, 408, 'The request upload timed out. Try again.')
            return

        pending = True

        async def replay_body() -> Message:
            nonlocal pending
            if pending:
                pending = False
                return {'type': 'http.request', 'body': bytes(body)}
            return await receive()

        await self.app(scope, replay_body, send)

    @staticmethod
    async def error(scope: Scope, receive: Receive, send: Send, status: int, detail: str,
                    retry_after: str | None = None) -> None:
        headers = {'Cache-Control': 'no-store'}
        if retry_after:
            headers['Retry-After'] = retry_after
        await JSONResponse({'detail': detail}, status, headers=headers)(scope, receive, send)
