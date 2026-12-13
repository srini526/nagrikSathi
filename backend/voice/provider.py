import asyncio
import base64
import io
import re
import wave
from typing import Annotated, Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from chat.interpret import SENSITIVE, plain_digits
from chat.language import LANGUAGE_CODE_PATTERN
from chat.models import Language
from chat.providers import continuous_voice

LANGUAGE_CODES: dict[Language, str] = {'en': 'en-IN', 'hi': 'hi-IN', 'mr': 'mr-IN'}
MAX_TTS_BYTES = 4 * 1024 * 1024


class VoiceSettings(BaseSettings):
    model_config = SettingsConfigDict(extra='ignore')

    sarvam_api_key: SecretStr = SecretStr('')
    sarvam_stt_model: str = 'saaras:v4'
    sarvam_stt_mode: Literal['codemix', 'transcribe', 'verbatim'] = 'codemix'
    sarvam_tts_model: str = 'bulbul:v3'
    sarvam_tts_speaker: str = 'priya'
    voice_timeout_seconds: float = Field(default=12, gt=0, le=30)
    voice_max_audio_seconds: int = Field(default=25, ge=2, le=29)
    voice_max_audio_bytes: int = Field(default=2 * 1024 * 1024, ge=65536, le=4 * 1024 * 1024)


class VoiceError(RuntimeError):
    def __init__(self, status: int, message: str, retry_after: str | None = None):
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after


class SarvamTranscript(BaseModel):
    model_config = ConfigDict(strict=True, str_strip_whitespace=True)

    transcript: str = Field(max_length=1200)
    language_code: str | None = Field(default=None, pattern=LANGUAGE_CODE_PATTERN)
    language_probability: float | None = Field(default=None, ge=0, le=1)


class Transcript(SarvamTranscript):
    language: Language | None = None


class SarvamAudio(BaseModel):
    model_config = ConfigDict(strict=True)

    audios: Annotated[list[str], Field(min_length=1, max_length=1)]


def usable_wav(audio: bytes) -> bool:
    try:
        with wave.open(io.BytesIO(audio)) as wav:
            frames = wav.getnframes()
            return frames > 0 and len(wav.readframes(frames)) == frames * wav.getsampwidth() * wav.getnchannels()
    except (wave.Error, EOFError, ValueError):
        return False


class Sarvam:
    def __init__(self, settings: VoiceSettings, client: httpx.AsyncClient):
        self.settings = settings
        self.client = client

    @property
    def enabled(self) -> bool:
        return self.settings.sarvam_api_key.get_secret_value().strip() not in {'', 'replace-me'}

    async def _post(self, path: str, *, max_bytes: int, **payload) -> bytes:
        if not self.enabled:
            raise VoiceError(503, 'Speech services are unavailable. You can continue with text.')

        timeout = self.settings.voice_timeout_seconds
        headers = {'api-subscription-key': self.settings.sarvam_api_key.get_secret_value().strip()}
        attempts = 1 if continuous_voice.get() else 2
        for attempt in range(attempts):
            last_attempt = attempt == attempts - 1
            try:
                async with asyncio.timeout(timeout):
                    async with self.client.stream('POST', f'https://api.sarvam.ai/{path}', headers=headers,
                                                  timeout=timeout, **payload) as response:
                        status = response.status_code
                        if response.is_success:
                            body = bytearray()
                            async for chunk in response.aiter_bytes():
                                if len(body) + len(chunk) > max_bytes:
                                    raise VoiceError(502, 'The speech provider returned an invalid response.')
                                body.extend(chunk)
                            return bytes(body)
            except (TimeoutError, httpx.TimeoutException):
                # A timeout may occur after the provider has billed the request.
                raise VoiceError(504, 'The speech provider timed out. Please try again.') from None
            except httpx.ConnectError:
                if last_attempt:
                    raise VoiceError(502, 'Could not reach the speech provider. Please try again.') from None
            except (httpx.TransportError, httpx.DecodingError):
                raise VoiceError(502, 'Could not use the speech provider response. Please try again.') from None
            else:
                if status in {401, 403}:
                    raise VoiceError(503, 'Speech provider authentication failed. You can continue with text.')
                if status == 429:
                    retry = response.headers.get('Retry-After', '')
                    raise VoiceError(429, 'The speech provider is busy. Try again shortly.',
                                     retry if re.fullmatch(r'\d{1,5}', retry) else '5')
                if status == 400 and path == 'speech-to-text':
                    raise VoiceError(422, 'The speech provider could not transcribe this recording. Try again or type your message.')
                if status != 503 or last_attempt:
                    raise VoiceError(502, 'The speech provider could not complete the request.')
            await asyncio.sleep(.2)
        raise VoiceError(502, 'The speech provider could not complete the request.')

    async def transcribe(self, audio: bytes) -> Transcript:
        raw = await self._post(
            'speech-to-text', max_bytes=32768,
            files={'file': ('recording.wav', audio, 'audio/wav')},
            data={'model': self.settings.sarvam_stt_model, 'mode': self.settings.sarvam_stt_mode,
                  'language_code': 'unknown'},
        )
        try:
            result = SarvamTranscript.model_validate_json(raw)
        except ValidationError:
            raise VoiceError(502, 'The speech provider returned an invalid transcript.') from None
        transcript = result.transcript
        words = re.sub(r'\[[^\]]*\]|\([^)]*\)|<[^>]*>', '', transcript)
        if not any(char.isalnum() for char in words):
            raise VoiceError(422, 'No clear speech was detected. Try a quieter place or type your message.')
        if SENSITIVE.search(plain_digits(transcript)):
            raise VoiceError(422, 'The recording may contain private information. Try again without identifiers or credentials.')
        code = (result.language_code or '').partition('-')[0].lower()
        return Transcript(
            **result.model_dump(), language={'en': 'en', 'hi': 'hi', 'mr': 'mr'}.get(code),
        )

    @property
    def voice_configuration(self) -> tuple[str, str, str]:
        return self.settings.sarvam_tts_model, self.settings.sarvam_tts_speaker, 'wav'

    async def synthesize(self, text: str, language: Language) -> bytes:
        if not 1 <= len(text) <= 2500:
            raise VoiceError(422, 'This reply is outside the supported length for spoken audio.')
        model, speaker, codec = self.voice_configuration
        raw = await self._post(
            'text-to-speech', max_bytes=(MAX_TTS_BYTES * 4 // 3) + 1024,
            json={'text': text, 'language_code': LANGUAGE_CODES[language], 'model': model,
                  'speaker': speaker, 'output_audio_codec': codec,
                  'enable_cached_responses': False},
        )
        try:
            audio = base64.b64decode(SarvamAudio.model_validate_json(raw).audios[0], validate=True)
        except ValueError:
            raise VoiceError(502, 'The speech provider returned invalid audio.') from None
        if len(audio) > MAX_TTS_BYTES or not usable_wav(audio):
            raise VoiceError(502, 'The speech provider returned invalid audio.')
        return audio
