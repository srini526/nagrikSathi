import asyncio

import httpx
import pytest
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient

from chat.retrieval import SchemeRetriever
from chat.sessions import VOICE_RESPONSE_HEADER
from main import app


def test_health_returns_ok():
    async def request_health():
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            return await client.get("/api/health")

    response = asyncio.run(request_health())
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize('credentials', [None, 'replace-me'])
def test_startup_without_working_credentials(monkeypatch, tmp_path, credentials):
    for name in ('CLOUDFLARE_ACCOUNT_ID', 'CLOUDFLARE_API_TOKEN', 'SARVAM_API_KEY'):
        if credentials is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, credentials)
    if credentials:
        # Even with a valid-looking account ID, the example token must keep Workers AI disabled.
        monkeypatch.setenv('CLOUDFLARE_ACCOUNT_ID', 'a' * 32)
    monkeypatch.setenv('CHAT_INDEX_DIR', str(tmp_path))

    async def unexpected_call(*args, **kwargs):
        pytest.fail('Local mode must not contact providers or initialize FAISS')

    monkeypatch.setattr(httpx.AsyncClient, 'send', unexpected_call)
    monkeypatch.setattr(SchemeRetriever, '_index', unexpected_call)
    with TestClient(app) as client:
        assert client.get('/api/health').json() == {'status': 'ok'}
        voice = client.get('/api/voice/status').json()
        assert not voice['transcription_available'] and not voice['synthesis_available']
        conversation_id = client.post('/api/conversations').json()['conversation_id']
        reply = client.post('/api/chat', json={
            'conversation_id': conversation_id, 'message': 'Find pension schemes', 'language': 'en',
        })
        assert reply.status_code == 200
        assert reply.json()['status'] == 'degraded'
        assert len(reply.json()['scheme_ids']) == 3 and reply.json()['sources']
        assert client.post('/api/voice/transcribe').status_code == 503
        assert client.post('/api/voice/synthesize', json={
            'conversation_id': conversation_id, 'response_id': reply.headers[VOICE_RESPONSE_HEADER],
        }).status_code == 503
    assert not list(tmp_path.iterdir())
