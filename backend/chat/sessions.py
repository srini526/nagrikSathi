import asyncio
import secrets
import time
from contextlib import asynccontextmanager
from collections.abc import Callable
from dataclasses import dataclass, field

from .graph import new_context
from .models import ChatResponse, Context, Intent, Language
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
    expiry: asyncio.TimerHandle | None = None

    def set_voice_reply(self, response: ChatResponse) -> str | None:
        if response.status == 'rejected':
            self.voice_reply = None
            return None
        current = self.voice_reply
        if (current is None or response.applicant_changed or response.intent == Intent.RESET
                or (current.text, current.language) != (response.speech_text, response.language)):
            current = VoiceReply(secrets.token_urlsafe(24), response.speech_text, response.language)
            self.voice_reply = current
        return current.id


class Sessions:
    # All bookkeeping runs on the FastAPI event loop, before any await.
    def __init__(self, settings: Settings, discard_audio: Callable[[str], None] = lambda _: None):
        self.ttl = settings.chat_session_ttl_seconds
        self.capacity = settings.chat_session_capacity
        self._sessions: dict[str, Session] = {}
        self.discard_audio = discard_audio

    def _remove(self, key: str) -> Session | None:
        session = self._sessions.pop(key, None)
        if session:
            if session.expiry:
                session.expiry.cancel()
            if session.voice_reply:
                self.discard_audio(session.voice_reply.id)
        return session

    def _renew(self, key: str, session: Session) -> None:
        if session.expiry:
            session.expiry.cancel()
        session.touched_at = time.monotonic()
        session.expiry = asyncio.get_running_loop().call_later(self.ttl, self._remove, key)

    def require(self, key: str) -> Session:
        session = self._sessions.get(key)
        if session is None:
            raise SessionNotFound
        if time.monotonic() - session.touched_at >= self.ttl:
            self._remove(key)
            raise SessionExpired
        return session

    def create(self) -> str:
        now = time.monotonic()
        for key, session in list(self._sessions.items()):
            if now - session.touched_at >= self.ttl:
                self._remove(key)
        if len(self._sessions) >= self.capacity:
            idle = [(session.touched_at, key) for key, session in self._sessions.items() if not session.reservations]
            if not idle:
                raise SessionsBusy
            self._remove(min(idle)[1])
        key = secrets.token_urlsafe(24)
        while key in self._sessions:
            key = secrets.token_urlsafe(24)
        self._sessions[key] = Session(now)
        self._renew(key, self._sessions[key])
        return key

    @asynccontextmanager
    async def use(self, key: str, *, touch: bool = True):
        session = self.require(key)
        session.reservations += 1
        try:
            async with session.lock:
                self.require(key)
                yield session
                self.require(key)
                if touch:
                    self._renew(key, session)
        finally:
            session.reservations -= 1

    async def delete(self, key: str) -> None:
        self.require(key)
        self._remove(key)
