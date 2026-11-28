import asyncio
import secrets
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass, field

from .graph import new_context
from .models import ChatResponse, Context, Language
from .providers import Settings


class SessionNotFound(LookupError):
    pass


class SessionExpired(SessionNotFound):
    pass


class SessionsBusy(RuntimeError):
    pass


VOICE_RESPONSE_HEADER = 'X-Voice-Response-Id'


@dataclass(frozen=True)
class VoiceReply:
    id: str
    text: str
    language: Language


@dataclass
class Session:
    touched_at: float
    context: Context = field(default_factory=new_context)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    reservations: int = 0
    voice_reply: VoiceReply | None = None

    def set_voice_reply(self, response: ChatResponse) -> str | None:
        if response.status == 'rejected':
            self.voice_reply = None
            return None
        current = self.voice_reply
        if current is None or (current.text, current.language) != (response.speech_text, response.language):
            current = VoiceReply(secrets.token_urlsafe(24), response.speech_text, response.language)
            self.voice_reply = current
        return current.id


class Sessions:
    # All bookkeeping runs on the FastAPI event loop, before any await.
    def __init__(self, settings: Settings):
        self.ttl = settings.chat_session_ttl_seconds
        self.capacity = settings.chat_session_capacity
        self._sessions: dict[str, Session] = {}

    def create(self) -> str:
        now = time.monotonic()
        for key, session in list(self._sessions.items()):
            if not session.reservations and now - session.touched_at >= self.ttl:
                del self._sessions[key]
        if len(self._sessions) >= self.capacity:
            idle = [(session.touched_at, key) for key, session in self._sessions.items() if not session.reservations]
            if not idle:
                raise SessionsBusy
            del self._sessions[min(idle)[1]]
        key = secrets.token_urlsafe(24)
        while key in self._sessions:
            key = secrets.token_urlsafe(24)
        self._sessions[key] = Session(now)
        return key

    @asynccontextmanager
    async def use(self, key: str):
        session = self._sessions.get(key)
        if session is None:
            raise SessionNotFound
        if not session.reservations and time.monotonic() - session.touched_at >= self.ttl:
            del self._sessions[key]
            raise SessionExpired
        session.reservations += 1
        try:
            async with session.lock:
                if self._sessions.get(key) is not session:
                    raise SessionNotFound
                yield session
                if self._sessions.get(key) is not session:
                    raise SessionNotFound
                session.touched_at = time.monotonic()
        finally:
            session.reservations -= 1

    async def delete(self, key: str) -> None:
        session = self._sessions.pop(key, None)
        if session is None:
            raise SessionNotFound
        if not session.reservations and time.monotonic() - session.touched_at >= self.ttl:
            raise SessionExpired
