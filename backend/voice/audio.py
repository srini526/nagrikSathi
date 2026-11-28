import asyncio
import io
import sys
import wave
from array import array

from .provider import VoiceError

SAMPLE_RATE = 16000
AUDIO_FORMATS = {
    'audio/webm': 'matroska',
    'audio/ogg': 'ogg',
    'audio/mp4': 'mov',
    'audio/wav': 'wav',
}


async def prepare_recording(audio: bytes | bytearray, media_type: str, max_seconds: int, ffmpeg: str) -> bytes:
    signatures = {
        'audio/webm': audio.startswith(b'\x1a\x45\xdf\xa3'),
        'audio/ogg': audio.startswith(b'OggS'),
        'audio/mp4': audio[4:8] == b'ftyp',
        'audio/wav': audio.startswith(b'RIFF') and audio[8:12] == b'WAVE',
    }
    if not audio:
        raise VoiceError(422, 'The recording was empty. Try again or type your message.')
    if not signatures[media_type]:
        raise VoiceError(422, 'The recording does not match its audio format. Try recording again.')

    # Decode through pipes and stop just past the limit to measure actual audio duration.
    try:
        process = await asyncio.create_subprocess_exec(
            ffmpeg, '-nostdin', '-hide_banner', '-v', 'error', '-xerror', '-protocol_whitelist', 'pipe',
            '-threads', '1', '-filter_threads', '1', '-f', AUDIO_FORMATS[media_type], '-i', 'pipe:0',
            '-map', '0:a:0', '-vn', '-sn', '-dn', '-t', str(max_seconds + .25),
            '-ac', '1', '-ar', str(SAMPLE_RATE), '-f', 's16le', 'pipe:1',
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
        )
    except (OSError, NotImplementedError):
        raise VoiceError(503, 'Recording validation is unavailable. You can continue with text.') from None
    try:
        async with asyncio.timeout(5):
            pcm, _ = await process.communicate(audio)
    except TimeoutError:
        raise VoiceError(422, 'The recording could not be decoded. Try a shorter recording.') from None
    finally:
        if process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            await process.communicate()

    if len(pcm) > SAMPLE_RATE * 2 * max_seconds:
        raise VoiceError(413, f'Recordings are limited to {max_seconds} seconds.')
    if process.returncode or len(pcm) < SAMPLE_RATE // 2 or len(pcm) % 2:
        raise VoiceError(422, 'The recording is invalid or too short. Try speaking again or type your message.')
    samples = array('h', pcm)
    if sys.byteorder != 'little':
        samples.byteswap()
    if sum(sample * sample for sample in samples) < len(samples) * 32 ** 2:
        raise VoiceError(422, 'The recording is too quiet. Try speaking closer to the microphone or type your message.')
    output = io.BytesIO()
    with wave.open(output, 'wb') as wav:
        wav.setparams((1, 2, SAMPLE_RATE, 0, 'NONE', 'not compressed'))
        wav.writeframes(pcm)
    return output.getvalue()
