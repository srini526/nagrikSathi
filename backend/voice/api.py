import asyncio
import hashlib
import shutil
import time
from collections import OrderedDict, deque
from contextlib import contextmanager
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from starlette.requests import ClientDisconnect

from chat.api import continuous_request
from chat.interpret import safe_voice_question
from chat.language import detect_input
from chat.retrieval import normalize
from chat.models import Contract, ConversationID
from chat.timing import collect_timings, server_timing, time_stage
from chat.sessions import SessionExpired, SessionNotFound, VoiceReply

from .audio import AUDIO_FORMATS, prepare_recording
from .provider import Sarvam, Transcript, VoiceError

router = APIRouter(prefix='/api/voice', tags=['voice'])
NO_STORE = {'Cache-Control': 'no-store'}
MAX_ACTIVE = 4
PER_CLIENT_PER_MINUTE = 20
TOTAL_PER_MINUTE = 120
CACHED_REPLIES = 8


class VoiceStatus(BaseModel):
    provider: Literal['sarvam'] = 'sarvam'
    transcription_available: bool
    synthesis_available: bool
    voice_configuration: str
    max_audio_seconds: int
    max_audio_bytes: int
    audio_types: list[str]


class SynthesisRequest(Contract):
    conversation_id: ConversationID
    response_id: ConversationID


class ReviewedTranscript(Transcript):
    auto_submit_safe: Literal[True] | None = None


class VoiceService:
    def __init__(self, provider: Sarvam):
        self.provider = provider
        self.ffmpeg = shutil.which('ffmpeg')
        self.active = 0
        self.recent: deque[tuple[float, str]] = deque()
        self.replies: OrderedDict[str, tuple[tuple[str, str, str, str, str], bytes]] = OrderedDict()

    @contextmanager
    def limit(self, request: Request):
        now = time.monotonic()
        client = request.client.host if request.client else 'unknown'
        while self.recent and self.recent[0][0] <= now - 60:
            self.recent.popleft()
        if len(self.recent) >= TOTAL_PER_MINUTE or sum(ip == client for _, ip in self.recent) >= PER_CLIENT_PER_MINUTE:
            raise VoiceError(429, 'Too many speech requests. Please wait before trying again.', '60')
        if self.active >= MAX_ACTIVE:
            raise VoiceError(429, 'Speech is busy. Try again shortly.', '2')
        self.recent.append((now, client))
        self.active += 1
        try:
            yield
        finally:
            self.active -= 1

    async def speak(self, reply: VoiceReply) -> bytes:
        signature = (reply.language, reply.text, *self.provider.voice_configuration)
        cached = self.replies.get(reply.id)
        if cached and cached[0] == signature:
            with time_stage('cache-hit'):
                self.replies.move_to_end(reply.id)
                return cached[1]
        with time_stage('tts-generation'):
            audio = await self.provider.synthesize(reply.text, reply.language)
        self.replies[reply.id] = (signature, audio)
        self.replies.move_to_end(reply.id)
        if len(self.replies) > CACHED_REPLIES:
            self.replies.popitem(last=False)
        return audio

    def discard_audio(self, response_id: str) -> None:
        self.replies.pop(response_id, None)


def voice_http_error(error: VoiceError) -> HTTPException:
    headers = NO_STORE | ({'Retry-After': error.retry_after} if error.retry_after else {})
    return HTTPException(error.status, str(error), headers=headers)


@router.get('/status')
async def status(request: Request, response: Response) -> VoiceStatus:
    voice: VoiceService = request.app.state.voice
    response.headers.update(NO_STORE)
    return VoiceStatus(
        transcription_available=voice.provider.enabled and bool(voice.ffmpeg),
        synthesis_available=voice.provider.enabled,
        voice_configuration=hashlib.sha256('\0'.join(voice.provider.voice_configuration).encode()).hexdigest()[:16],
        max_audio_seconds=voice.provider.settings.voice_max_audio_seconds,
        max_audio_bytes=voice.provider.settings.voice_max_audio_bytes,
        audio_types=list(AUDIO_FORMATS),
    )


@router.post('/transcribe', dependencies=[Depends(continuous_request)], response_model_exclude_none=True, openapi_extra={
    'requestBody': {'required': True, 'content': {
        media_type: {'schema': {'type': 'string', 'format': 'binary'}} for media_type in AUDIO_FORMATS
    }},
})
async def transcribe(request: Request, response: Response) -> ReviewedTranscript:
    voice: VoiceService = request.app.state.voice
    settings = voice.provider.settings
    try:
        if not voice.provider.enabled or voice.ffmpeg is None:
            raise VoiceError(503, 'Speech recognition is unavailable. You can continue with text.')
        media_type = request.headers.get('Content-Type', '').partition(';')[0].strip().lower()
        if media_type not in AUDIO_FORMATS:
            raise VoiceError(415, 'This recording format is unsupported. You can continue with text.')
        size = request.headers.get('Content-Length')
        if size is not None:
            if not size.isascii() or not size.isdecimal() or len(size) > 12:
                raise VoiceError(400, 'The recording upload has an invalid length.')
            if int(size) > settings.voice_max_audio_bytes:
                raise VoiceError(413, 'The recording is too large. Try a shorter recording.')

        with voice.limit(request):
            audio = bytearray()
            async with asyncio.timeout(10):
                async for chunk in request.stream():
                    if len(audio) + len(chunk) > settings.voice_max_audio_bytes:
                        raise VoiceError(413, 'The recording is too large. Try a shorter recording.')
                    audio.extend(chunk)
            wav = await prepare_recording(audio, media_type, settings.voice_max_audio_seconds, voice.ffmpeg)
            result = await voice.provider.transcribe(wav)
    except VoiceError as error:
        raise voice_http_error(error) from None
    except (TimeoutError, ClientDisconnect):
        raise HTTPException(408, 'The recording upload was interrupted. Please try again.', headers=NO_STORE) from None
    response.headers.update(NO_STORE)
    detected = detect_input(normalize(result.transcript), result.language_code, result.language_probability)
    public = result.model_dump() | {'language': detected.language if detected.language in {'en', 'hi', 'mr'} else None}
    return ReviewedTranscript(**public, auto_submit_safe=True if safe_voice_question(result.transcript) else None)


@router.post('/synthesize', dependencies=[Depends(continuous_request)], response_class=Response, responses={
    200: {'content': {'audio/wav': {'schema': {'type': 'string', 'format': 'binary'}}}},
})
async def synthesize(body: SynthesisRequest, request: Request) -> Response:
    voice: VoiceService = request.app.state.voice
    reply = None
    try:
        with voice.limit(request), collect_timings() as timings:
            # Bound time spent behind a chat turn as well as the provider request itself.
            async with asyncio.timeout(voice.provider.settings.voice_timeout_seconds + 2):
                async with request.app.state.chat_sessions.use(body.conversation_id, touch=False) as session:
                    reply = session.voice_reply
                    if reply is None or reply.id != body.response_id:
                        raise HTTPException(404, 'The spoken reply is no longer available.', headers=NO_STORE)
                    audio = await voice.speak(reply)
    except SessionExpired:
        if reply is not None:
            voice.discard_audio(reply.id)
        raise HTTPException(410, 'Conversation expired. Start a new conversation.', headers=NO_STORE) from None
    except SessionNotFound:
        if reply is not None:
            voice.discard_audio(reply.id)
        raise HTTPException(404, 'Conversation not found. Start a new conversation.', headers=NO_STORE) from None
    except VoiceError as error:
        raise voice_http_error(error) from None
    except TimeoutError:
        raise HTTPException(504, 'Spoken audio took too long. Please try again.', headers=NO_STORE) from None
    return Response(audio, media_type='audio/wav', headers=NO_STORE | {'Server-Timing': server_timing(timings)})
