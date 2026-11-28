import pytest
from fastapi.testclient import TestClient

from main import app
from request_limits import MAX_JSON_BYTES


@pytest.mark.parametrize('path', [
    '/api/chat', '/api/voice/synthesize', '/api/eligibility/check', '/api/checklist/generate',
])
def test_json_requests_have_a_bounded_body_and_keep_cors(path):
    origin = 'http://127.0.0.1:4173'
    with TestClient(app) as client:
        response = client.post(path, content=b' ' * (MAX_JSON_BYTES + 1), headers={'Origin': origin})
    assert response.status_code == 413
    assert response.headers['Access-Control-Allow-Origin'] == origin
    assert response.headers['Cache-Control'] == 'no-store'


@pytest.mark.parametrize('path', ['/api/chat', '/api/conversations'])
def test_public_request_budgets_release_slots_and_bound_requests(path):
    with TestClient(app) as client:
        budget = app.state.request_budgets[path]
        budget.per_client = 1
        budget.active = budget.concurrent
        busy = client.post(path, json={})
        assert busy.status_code == 429 and busy.headers['Retry-After'] == '2'
        budget.active = 0
        assert client.post(path, json={}).status_code == (422 if path.endswith('chat') else 201)
        assert budget.active == 0
        limited = client.post(path, json={})
        assert limited.status_code == 429 and limited.headers['Retry-After'] == '60'
        assert client.get('/api/health').status_code == 200
