import asyncio
import base64
import io
import json
import math
import struct
import subprocess
import wave
from contextlib import ExitStack
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from chat.sessions import VOICE_RESPONSE_HEADER
from main import app
from voice.audio import prepare_recording
from voice.provider import Sarvam, VoiceError, VoiceSettings


def wav(seconds=1, amplitude=4000):
    output = io.BytesIO()
    with wave.open(output, 'wb') as audio:
        audio.setparams((1, 2, 16000, 0, 'NONE', 'not compressed'))
        audio.writeframes(b''.join(
            struct.pack('<h', int(amplitude * math.sin(2 * math.pi * 440 * i / 16000)))
            for i in range(int(16000 * seconds))
        ))
    return output.getvalue()


def run_provider(handler, callback, **settings):
    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await callback(Sarvam(VoiceSettings(sarvam_api_key='test-key', **settings), client))

    return asyncio.run(scenario())


@pytest.mark.parametrize(('code', 'language'), [
    ('mr-IN', 'mr'), ('hi-IN', 'hi'), ('en-US', 'en'), ('ta-IN', None), (None, None),
])
def test_stt_contract_and_language_detection(code, language):
    def handler(request):
        assert request.url == 'https://api.sarvam.ai/speech-to-text'
        assert request.headers['api-subscription-key'] == 'test-key'
        assert request.headers['content-type'].startswith('multipart/form-data;')
        for value in (b'filename="recording.wav"', b'Content-Type: audio/wav', b'RIFF',
                      b'saaras:v4', b'codemix', b'language_code', b'unknown'):
            assert value in request.content
        return httpx.Response(200, json={'transcript': 'माझं annual income 20,000 आहे.', 'language_code': code,
                                         'language_probability': .94})

    result = run_provider(handler, lambda provider: provider.transcribe(wav()))
    assert result.transcript == 'माझं annual income 20,000 आहे.'
    assert result.language == language and result.language_code == code
    assert result.language_probability == .94


def test_stt_rejects_noise_and_unusable_output_without_echoing_it():
    for payload, status in [
        ({'transcript': '[noise] ...'}, 422),
        ({'transcript': 'My OTP is 123456'}, 422),
        ({'transcript': 123}, 502),
        ({'transcript': 'Pension', 'language_probability': 1.01}, 502),
    ]:
        with pytest.raises(VoiceError) as raised:
            run_provider(lambda _: httpx.Response(200, json=payload), lambda provider: provider.transcribe(wav()))
        assert raised.value.status == status
        assert '123456' not in str(raised.value)


@pytest.mark.parametrize(('language', 'code'), [('mr', 'mr-IN'), ('hi', 'hi-IN'), ('en', 'en-IN')])
def test_tts_contract_and_wav_response(language, code):
    sample = wav()

    def handler(request):
        assert request.url == 'https://api.sarvam.ai/text-to-speech'
        assert request.headers['api-subscription-key'] == 'test-key'
        assert json.loads(request.content) == {
            'text': '₹1,500', 'language_code': code, 'model': 'bulbul:v3', 'speaker': 'priya',
            'output_audio_codec': 'wav', 'enable_cached_responses': False,
        }
        return httpx.Response(200, json={'audios': [base64.b64encode(sample).decode()]})

    assert run_provider(handler, lambda provider: provider.synthesize('₹1,500', language)) == sample


@pytest.mark.parametrize('audio', ['***', 'YWJj', 'UklGRg=='])
def test_invalid_synthesized_audio(audio):
    with pytest.raises(VoiceError) as raised:
        run_provider(lambda _: httpx.Response(200, json={'audios': [audio]}),
                     lambda provider: provider.synthesize('Pension guidance', 'en'))
    assert raised.value.status == 502


@pytest.mark.parametrize(('upstream', 'status', 'attempts'), [
    (403, 503, 1), (429, 429, 1), (503, 502, 2), (400, 422, 1),
])
def test_provider_errors_do_not_expose_response_body(upstream, status, attempts):
    calls = 0

    def handler(_):
        nonlocal calls
        calls += 1
        return httpx.Response(upstream, headers={'Retry-After': '7'}, text='untrusted provider message')

    with pytest.raises(VoiceError) as raised:
        run_provider(handler, lambda provider: provider.transcribe(wav()))
    assert raised.value.status == status and calls == attempts
    assert 'untrusted' not in str(raised.value)
    if status == 429:
        assert raised.value.retry_after == '7'


def test_timeouts_are_bounded_and_not_retried():
    calls = 0

    async def handler(_):
        nonlocal calls
        calls += 1
        await asyncio.sleep(1)
        pytest.fail('Slow provider did not time out')

    with pytest.raises(VoiceError) as raised:
        run_provider(handler, lambda provider: provider.transcribe(wav()), voice_timeout_seconds=.02)
    assert raised.value.status == 504 and calls == 1


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv('SARVAM_API_KEY', 'test-key')
    monkeypatch.setenv('VOICE_MAX_AUDIO_SECONDS', '2')
    monkeypatch.setenv('VOICE_MAX_AUDIO_BYTES', '131072')
    monkeypatch.delenv('CLOUDFLARE_ACCOUNT_ID', raising=False)
    monkeypatch.delenv('CLOUDFLARE_API_TOKEN', raising=False)
    with TestClient(app) as session:
        yield session


def test_missing_credentials(monkeypatch):
    monkeypatch.delenv('SARVAM_API_KEY', raising=False)
    with TestClient(app) as client:
        status = client.get('/api/voice/status').json()
        assert not status['transcription_available'] and not status['synthesis_available']
        assert client.post('/api/voice/transcribe', content=wav(), headers={'Content-Type': 'audio/wav'}).status_code == 503
        key, response = chat(client, 'hello')
        assert speak(client, key, response.headers[VOICE_RESPONSE_HEADER]).status_code == 503
        assert response.json()['display_text']


def test_audio_validation_and_sensitive_transcript(client, monkeypatch):
    if not app.state.voice.ffmpeg:
        pytest.skip('FFmpeg is required for audio decoding')
    provider = app.state.voice.provider
    calls = []

    async def mock_post(path, **kwargs):
        assert path == 'speech-to-text'
        content = kwargs['files']['file'][1]
        with wave.open(io.BytesIO(content)) as normalized:
            assert normalized.getframerate() == 16000 and normalized.getnchannels() == 1
        calls.append(path)
        if len(calls) == 1:
            return b'{"transcript":"Pension application","language_code":"en-IN"}'
        return '{"transcript":"आधार क्रमांक १२३४ ५६७८ ९०१२"}'.encode()

    monkeypatch.setattr(provider, '_post', mock_post)
    headers = {'Content-Type': 'audio/wav'}
    for audio, media, code in [
        (b'', 'audio/wav', 422), (b'bad', 'audio/wav', 422), (b'RIFFabcdWAVE', 'audio/wav', 422),
        (wav(.1), 'audio/wav', 422), (wav(amplitude=0), 'audio/wav', 422),
        (wav(2.1), 'audio/wav', 413), (b'x' * 131073, 'audio/wav', 413), (wav(), 'audio/mpeg', 415),
    ]:
        assert client.post('/api/voice/transcribe', content=audio, headers={'Content-Type': media}).status_code == code
    assert client.post('/api/voice/transcribe', content=iter([b'x' * 70000] * 2), headers=headers).status_code == 413
    assert not calls
    valid = client.post('/api/voice/transcribe', content=wav(), headers=headers)
    assert valid.json() == {'transcript': 'Pension application', 'language_code': 'en-IN', 'language': 'en'}
    assert valid.headers['cache-control'] == 'no-store'
    sensitive = client.post('/api/voice/transcribe', content=wav(), headers=headers)
    assert sensitive.status_code == 422 and '१२३४' not in sensitive.text


@pytest.mark.parametrize(('media_type', 'encoder', 'format_args'), [
    ('audio/ogg', 'libopus', ('-f', 'ogg')),
    ('audio/mp4', 'aac', ('-movflags', 'frag_keyframe+empty_moov', '-f', 'mp4')),
])
def test_browser_audio_containers(client, media_type, encoder, format_args):
    ffmpeg = app.state.voice.ffmpeg
    if not ffmpeg:
        pytest.skip('FFmpeg is required for audio decoding')
    conversion = subprocess.run(
        [ffmpeg, '-v', 'error', '-f', 'wav', '-i', 'pipe:0', '-c:a', encoder, *format_args, 'pipe:1'],
        input=wav(), capture_output=True, timeout=5,
    )
    if conversion.returncode and b'Unknown encoder' in conversion.stderr:
        pytest.skip(f'The installed FFmpeg does not have the {encoder} test encoder')
    conversion.check_returncode()
    audio = asyncio.run(prepare_recording(conversion.stdout, media_type, 2, ffmpeg))
    with wave.open(io.BytesIO(audio)) as normalized:
        assert normalized.getframerate() == 16000
        # AAC can add encoder delay and pad the last frame.
        assert .95 < normalized.getnframes() / normalized.getframerate() < 1.15


def chat(client, message, session=None):
    key = session or client.post('/api/conversations').json()['conversation_id']
    response = client.post('/api/chat', json={'conversation_id': key, 'message': message, 'language': 'en'},
                           headers={'Origin': 'http://127.0.0.1:5173'})
    assert response.status_code == 200
    return key, response


def speak(client, key, response_id, **extra):
    return client.post('/api/voice/synthesize', json={'conversation_id': key, 'response_id': response_id, **extra})


def test_synthesis_requires_latest_reply_and_isolated_conversation(client, monkeypatch):
    sample = wav()
    calls = []

    async def synthesize(text, language):
        calls.append((text, language))
        return sample

    monkeypatch.setattr(app.state.voice.provider, 'synthesize', synthesize)
    key, reply = chat(client, 'How much is the Indira Gandhi pension benefit?')
    other, _ = chat(client, 'hello')
    token = reply.headers[VOICE_RESPONSE_HEADER]
    assert VOICE_RESPONSE_HEADER.lower() in reply.headers['access-control-expose-headers'].lower()
    assert speak(client, other, token).status_code == 404
    assert speak(client, key, token, text='Arbitrary speech').status_code == 422
    assert not calls
    for _ in range(2):
        audio = speak(client, key, token)
        assert audio.status_code == 200 and audio.content == sample
        assert audio.headers['content-type'] == 'audio/wav' and audio.headers['cache-control'] == 'no-store'
    assert calls == [(reply.json()['speech_text'], 'en')]
    _, changed = chat(client, 'reset conversation', key)
    assert changed.headers[VOICE_RESPONSE_HEADER] != token
    assert speak(client, key, token).status_code == 404
    _, rejected = chat(client, 'My OTP is 123456', key)
    assert rejected.json()['status'] == 'rejected' and VOICE_RESPONSE_HEADER not in rejected.headers
    assert speak(client, key, changed.headers[VOICE_RESPONSE_HEADER]).status_code == 404
    assert client.delete(f'/api/conversations/{key}').status_code == 204
    assert speak(client, key, token).status_code == 404


def test_voice_rate_limit(client, monkeypatch):
    monkeypatch.setattr('voice.api.PER_CLIENT_PER_MINUTE', 1)
    key, result = chat(client, 'hello')
    assert speak(client, key, 'x' * 32).status_code == 404
    limited = speak(client, key, result.headers[VOICE_RESPONSE_HEADER])
    assert limited.status_code == 429 and limited.headers['retry-after'] == '60'


def test_synthesis_and_replay_do_not_extend_session_and_expiry_removes_audio(client, monkeypatch):
    async def synthesize(*_):
        return wav()

    monkeypatch.setattr(app.state.voice.provider, 'synthesize', synthesize)
    key, reply = chat(client, 'hello')
    token = reply.headers[VOICE_RESPONSE_HEADER]
    session = app.state.chat_sessions.require(key)
    original = session.touched_at
    for _ in range(2):
        assert speak(client, key, token).status_code == 200
    assert session.touched_at == original and token in app.state.voice.replies
    session.touched_at -= 1800
    assert speak(client, key, token).status_code == 410
    assert token not in app.state.voice.replies


def test_voice_concurrency_limit_releases_slots(client, monkeypatch):
    monkeypatch.setattr('voice.api.MAX_ACTIVE', 2)
    voice = app.state.voice
    request = SimpleNamespace(client=SimpleNamespace(host='test'))
    with ExitStack() as active:
        active.enter_context(voice.limit(request))
        active.enter_context(voice.limit(request))
        with pytest.raises(VoiceError) as raised:
            active.enter_context(voice.limit(request))
        assert raised.value.status == 429
    with voice.limit(request):
        assert voice.active == 1
    assert voice.active == 0


def test_tts_failure_preserves_chat_and_can_retry(client, monkeypatch):
    async def unavailable(*_):
        raise VoiceError(504, 'The speech provider timed out.')

    monkeypatch.setattr(app.state.voice.provider, 'synthesize', unavailable)
    key, reply = chat(client, 'IGNOAPS documents')
    assert reply.json()['status'] == 'degraded' and reply.json()['checklist']
    assert speak(client, key, reply.headers[VOICE_RESPONSE_HEADER]).status_code == 504
    assert chat(client, 'repeat', key)[1].json()['speech_text'] == reply.json()['speech_text']


def test_continuous_speech_does_not_retry_transient_provider_errors(client, monkeypatch):
    calls = []

    def fail(request):
        calls.append(request.url.path)
        return httpx.Response(503)

    transport = httpx.AsyncClient(transport=httpx.MockTransport(fail))
    monkeypatch.setattr(app.state.voice.provider, 'client', transport)
    try:
        headers = {'Content-Type': 'audio/wav'}
        response = client.post('/api/voice/transcribe?continuous=true', content=wav(), headers=headers)
        assert response.status_code == 502
        assert calls == ['/speech-to-text']

        response = client.post('/api/voice/transcribe', content=wav(), headers=headers)
        assert response.status_code == 502
        assert calls == ['/speech-to-text'] * 3

        key = client.post('/api/conversations').json()['conversation_id']
        reply = client.post('/api/chat', json={'conversation_id': key, 'message': 'Where do I apply for IGNOAPS?'})
        response = client.post('/api/voice/synthesize?continuous=true', json={
            'conversation_id': key, 'response_id': reply.headers[VOICE_RESPONSE_HEADER],
        })
        assert response.status_code == 502
        assert calls == ['/speech-to-text'] * 3 + ['/text-to-speech']
    finally:
        client.portal.call(transport.aclose)
