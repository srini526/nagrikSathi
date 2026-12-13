"""Run a bounded, opt-in API timing pair against synthetic microphone fixtures."""

import argparse
from collections import Counter
import io
import json
import sys
from pathlib import Path
from time import perf_counter
import wave


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixtures', type=Path, required=True)
    parser.add_argument('--allow-paid', action='store_true')
    args = parser.parse_args()
    if not args.allow_paid:
        parser.error('Explicit approval is required before running live')
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))

    import httpx
    from fastapi.testclient import TestClient
    from main import app

    jobs = (
        ('Marathi eligibility', 'm83/voices/mr/select-mic.wav', 'mr', None),
        ('Marathi checklist', 'm83/voices/mr/documents-mic.wav', 'mr', None),
        # Fix the reviewed wording so provider transcription differences cannot change this workload.
        ('Code-mixed follow-up', 'hinglish.wav', 'hi', 'इसके लिए दफ्तर में कौन से पहचान प्रमाण लेकर जाना होगा, can you guide me?'),
    )
    recordings = []
    seconds = 0.0
    for name, filename, language, edit in jobs:
        content = (args.fixtures / filename).read_bytes()
        with wave.open(io.BytesIO(content)) as audio:
            duration = audio.getnframes() / audio.getframerate()
        if duration > 10:
            raise ValueError('Benchmark fixture exceeds ten seconds')
        seconds += duration
        recordings.append((name, content, language, edit))

    budget = {'speech-to-text': 6, 'text-to-speech': 6, 'completions': 2}
    calls = Counter()
    chars = 0

    async def guard(request: httpx.Request):
        nonlocal chars
        action = request.url.path.rsplit('/', 1)[-1]
        hosts = {'speech-to-text': 'api.sarvam.ai', 'text-to-speech': 'api.sarvam.ai', 'completions': 'api.cloudflare.com'}
        if request.url.host != hosts.get(action) or calls[action] >= budget.get(action, 0):
            raise httpx.ConnectError('The approved benchmark call budget was reached', request=request)
        if action == 'completions':
            if len(request.content) > 8000 or json.loads(request.content)['max_tokens'] > 768:
                raise httpx.ConnectError('The benchmark model payload exceeds its limit', request=request)
        if action == 'text-to-speech':
            length = len(json.loads(request.content)['text'])
            if length > 500:
                raise httpx.ConnectError('The benchmark speech reply exceeds 500 characters', request=request)
            chars += length
        calls[action] += 1

    def timed(client, path, **kwargs):
        started = perf_counter()
        response = client.post(path + '?continuous=true', **kwargs)
        if not response.is_success:
            raise RuntimeError(f'{path} returned HTTP {response.status_code}')
        return response, round((perf_counter() - started) * 1000, 1)

    results = []
    try:
        with TestClient(app) as client:
            voice = app.state.voice.provider
            worker = app.state.chat_graph.provider
            if not (voice.enabled and worker.enabled):
                raise RuntimeError('Both configured providers are required')
            voice.client.event_hooks['request'].append(guard)
            for short in (False, True):
                app.state.settings.finale_short_speech = short
                conversation = client.post('/api/conversations').json()['conversation_id']
                try:
                    for name, recording, language, edit in recordings:
                        initial = perf_counter()
                        transcript, stt = timed(client, '/api/voice/transcribe', content=recording,
                                                headers={'Content-Type': 'audio/wav'})
                        reply, chat = timed(client, '/api/chat', json={
                            'conversation_id': conversation, 'message': edit or transcript.json()['transcript'],
                            'language': language, 'confirm_reset': False,
                        })
                        body = reply.json()
                        if body.get('provider_failed') or body['status'] != 'ok':
                            raise RuntimeError('The measured chat turn reported a degraded response')
                        if name.endswith('eligibility') and not body['eligibility']:
                            raise RuntimeError('The measured eligibility response had no assessment')
                        if name.endswith('checklist') and not body['checklist']:
                            raise RuntimeError('The measured document response had no checklist')
                        if edit and 'llm;dur=' not in reply.headers.get('server-timing', ''):
                            raise RuntimeError('The mixed follow-up did not exercise the configured model')
                        audio, tts = timed(client, '/api/voice/synthesize', json={
                            'conversation_id': conversation, 'response_id': reply.headers['x-voice-response-id'],
                        })
                        if audio.content[:4] != b'RIFF':
                            raise RuntimeError('The measured audio response was invalid')
                        results.append({
                            'workload': name, 'short': short, 'stt_ms': stt, 'chat_ms': chat, 'tts_ms': tts,
                            'total_ms': round((perf_counter() - initial) * 1000, 1),
                            'chat_stages': reply.headers.get('server-timing'), 'tts_stages': audio.headers.get('server-timing'),
                            'characters': len(body['speech_text']),
                        })
                finally:
                    client.delete('/api/conversations/' + conversation)

    finally:
        print(json.dumps({'samples': results, 'calls': calls, 'speech_characters': chars,
                          'stt_fixture_seconds': round(seconds * 2, 2)}))


if __name__ == '__main__':
    main()
