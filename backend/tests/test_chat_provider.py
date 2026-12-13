import asyncio
import json
from pathlib import Path

import httpx
import pytest

from chat.graph import ConversationGraph, new_context
from chat.models import ChatRequest, Classification
from chat.providers import InvalidProviderOutput, ProviderError, Settings, WorkersAI, WorkersEmbeddings
from chat.retrieval import SchemeRetriever
from schemes.knowledge import load_knowledge_base


def settings(path: Path, **overrides) -> Settings:
    return Settings(**({
        'cloudflare_account_id': 'a' * 32, 'cloudflare_api_token': 'test-token', 'chat_index_dir': path,
    } | overrides))


def completion(data: dict) -> httpx.Response:
    return httpx.Response(200, json={'choices': [{
        'message': {'role': 'assistant', 'content': json.dumps(data)}, 'finish_reason': 'stop',
    }]})


def embeddings(inputs: list[str]) -> httpx.Response:
    return httpx.Response(200, json={'data': [
        {'index': i, 'embedding': [float(i + 1), 1.0, 0.0]} for i in reversed(range(len(inputs)))
    ]})


def test_workers_ai_wire_format_and_one_recovery(tmp_path):
    async def run():
        calls = []

        def handle(request):
            data = json.loads(request.content)
            calls.append((request.url.path, data))
            assert request.headers['Authorization'] == 'Bearer test-token'
            if request.url.path.endswith('/embeddings'):
                assert data == {'model': '@cf/baai/bge-m3', 'input': ['मराठी', 'हिंदी']}
                return embeddings(data['input'])
            assert request.url.path == f'/client/v4/accounts/{"a" * 32}/ai/v1/chat/completions'
            assert data['model'] == '@cf/openai/gpt-oss-120b' and data['reasoning_effort'] == 'low'
            assert data['stream'] is False and data['messages'][0]['role'] == 'system'
            return completion({'unknown': 'ignore this'}) if len(calls) == 2 else completion({'intent': 'scheme_discovery'})

        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            provider = WorkersAI(settings(tmp_path), client)
            assert await provider.embed(['मराठी', 'हिंदी']) == [[1, 1, 0], [2, 1, 0]]
            assert (await provider.structured('Classify', {'message': 'pension'}, Classification)).intent == 'scheme_discovery'
        assert len(calls) == 3

    asyncio.run(run())


@pytest.mark.parametrize('payload', [
    {'data': [{'index': 1, 'embedding': [1]}]},
    {'data': [{'index': 0, 'embedding': [0, 0]}]},
    {'data': [{'index': 0, 'embedding': ['bad']}]},
])
def test_embedding_response_validation(tmp_path, payload):
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda _: httpx.Response(200, json=payload))) as client:
            with pytest.raises(InvalidProviderOutput):
                await WorkersAI(settings(tmp_path), client).embed(['test'])

    asyncio.run(run())


@pytest.mark.parametrize(('status_code', 'expected_attempts'), [(401, 1), (503, 2), (429, 1), (408, 1)])
def test_workers_ai_retry_and_sanitized_errors(tmp_path, status_code, expected_attempts):
    async def run():
        calls = []

        def handle(request):
            calls.append(request)
            return httpx.Response(status_code, json={'errors': ['private upstream details']})

        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            with pytest.raises(ProviderError, match=fr'^Workers AI rejected the request \(HTTP {status_code}\)$'):
                await WorkersAI(settings(tmp_path), client).embed(['test'])
        assert len(calls) == expected_attempts

    asyncio.run(run())


def test_lexical_and_faiss_multilingual_search_persistence_and_invalidation(tmp_path):
    async def run():
        batch_sizes = []

        def handle(request):
            batch = json.loads(request.content)['input']
            batch_sizes.append(len(batch))
            if batch == ['Tell me more']:
                return httpx.Response(200, json={'data': [{'index': 0, 'embedding': [12, 1, 0]}]})
            return embeddings(batch)

        knowledge = load_knowledge_base()
        config = settings(tmp_path)
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            provider = WorkersAI(config, client)
            retrieval = SchemeRetriever(knowledge, config, WorkersEmbeddings(provider))
            for query, topic, expected in (
                ('श्रावणबाळ कागदपत्रे', 'documents', 'shravan_bal'),
                ('संजय गांधी आवेदन', 'application', 'sanjay_gandhi'),
                ('Indira Gandhi लाभ कितना?', 'benefits', 'ignoaps'),
                ('BPL pension', 'eligibility', 'ignoaps'),
            ):
                result = await retrieval.search(query, topic=topic)
                assert not result.used_fallback
                first = result.documents[0]
                assert first.metadata['scheme_id'] == expected
                assert first.metadata['topic'] == topic and first.metadata['verified_on'] and first.metadata['sources']
                assert first.metadata['limitations']
            assert batch_sizes == [12, 1]
            restored = SchemeRetriever(knowledge, config, WorkersEmbeddings(provider))
            assert restored.path == retrieval.path and restored.path.is_file()
            assert not (await restored.search('IGNOAPS')).used_fallback
            assert batch_sizes == [12, 1, 1]
            top_one = settings(tmp_path, chat_retrieval_top_k=1)
            semantic = SchemeRetriever(knowledge, top_one, WorkersEmbeddings(provider))
            result = await semantic.search('Tell me more', topic='application')
            assert [doc.metadata['scheme_id'] for doc in result.documents] == ['sanjay_gandhi']
            assert batch_sizes == [12, 1, 1, 1]
            changed = settings(tmp_path, embedding_model='another-model')
            assert SchemeRetriever(knowledge, changed, WorkersEmbeddings(provider)).path != retrieval.path
            changed_knowledge = knowledge.model_copy(update={'sources': tuple(reversed(knowledge.sources))})
            assert SchemeRetriever(changed_knowledge, config, WorkersEmbeddings(provider)).path != retrieval.path
            provider.base_url = None
            fallback = await restored.search('संजय गांधी कागदपत्रे', topic='documents')
            assert fallback.used_fallback and fallback.documents[0].metadata['scheme_id'] == 'sanjay_gandhi'

    asyncio.run(run())


def test_mocked_graph_terminates_and_model_cannot_invent_facts(tmp_path):
    async def run():
        calls = []

        def handle(request):
            payload = json.loads(request.content)
            if request.url.path.endswith('/embeddings'):
                return embeddings(payload['input'])
            data = json.loads(payload['messages'][1]['content'])
            calls.append(data)
            if 'message' in data:
                return completion({'intent': 'benefit_information', 'detected_language': 'en'})
            return completion({'option': 'direct', 'amount': 99999, 'approval': 'guaranteed', 'url': 'https://unverified.example'})

        knowledge = load_knowledge_base()
        config = settings(tmp_path)
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            provider = WorkersAI(config, client)
            graph = ConversationGraph(knowledge, SchemeRetriever(knowledge, config, WorkersEmbeddings(provider)), provider, config)
            key = 'A' * 32
            context, _ = await graph.turn(ChatRequest(conversation_id=key, message='IGNOAPS eligibility'), new_context())
            context, result = await graph.turn(ChatRequest(conversation_id=key, message='What does it pay each time?'), context)
            assert len(calls) == 2
            assert result.status == 'degraded' and result.intent == 'benefit_information'
            assert '1500 rupees' in result.speech_text and '99999' not in result.model_dump_json()
            assert 'unverified.example' not in result.model_dump_json() and 'guaranteed' not in result.speech_text
            assert {b.monthly_inr for b in result.benefits} == {200, 500, 1000, 1300, 1500, 2500}

    asyncio.run(run())


@pytest.mark.parametrize('approve', [True, False])
def test_composition_uses_current_turn_and_keeps_deterministic_evidence(tmp_path, approve):
    async def run():
        calls = []
        wording = {'display_text': 'Take the prescribed form to the Talathi office.',
                   'speech_text': 'Ask at the Talathi office for the form.'}

        def handle(request):
            data = json.loads(json.loads(request.content)['messages'][1]['content'])
            calls.append(data)
            if 'proposed_reply' in data:
                assert data['proposed_reply'] == wording and 'recent_history' not in data
                return completion({'approved': approve})
            assert data['current_question_or_answer'] == 'Where do I submit it?'
            assert data['confirmed_applicant_facts'] == {'age': 69}
            assert data['recent_history'][-1]['user'] == 'My age is [number]'
            assert 'submit it at a Tehsil, Talathi or Gram Panchayat office' in data['grounding']['reviewed_guidance'][0]
            assert not data['grounding']['verified_scheme_information']
            assert data['grounding']['deterministic_assessments'][0]['status'] == 'insufficient_information'
            return completion(wording)

        knowledge = load_knowledge_base()
        config = settings(tmp_path, finale_actions=True)
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            provider = WorkersAI(config, client)
            graph = ConversationGraph(knowledge, SchemeRetriever(knowledge, config, WorkersEmbeddings(provider)), provider, config)

            async def turn(message, context):
                return await graph.turn(ChatRequest(conversation_id='A' * 32, message=message), context)

            enabled_url = provider.base_url
            provider.base_url = None
            context, _ = await turn('Am I eligible for IGNOAPS?', new_context())
            context, _ = await turn('My age is 69', context)
            _, fallback = await turn('Where do I submit it?', context)
            provider.base_url = enabled_url
            _, result = await turn('Where do I submit it?', context)
            assert len(calls) == 2
            for field in ('intent', 'active_scheme_id', 'application_steps', 'sources', 'ui_actions'):
                assert getattr(result, field) == getattr(fallback, field)
            assert result.display_text == (wording['display_text'] if approve else fallback.display_text)
            assert result.speech_text == (wording['speech_text'] if approve else fallback.speech_text)
            assert result.status == ('ok' if approve else 'degraded')
            assert result.provider_failed is (None if approve else True)

    asyncio.run(run())


@pytest.mark.parametrize('proposed', [
    'You will get 99,999 rupees per month.', 'Visit https://example.invalid.',
    'What is your age?', 'आपको 1500 रुपये मिलेंगे।',
])
def test_composition_rejects_unsupported_numbers_links_questions_and_wrong_language(proposed):
    from chat.models import Composition
    from chat.wording import valid_composition

    reply = Composition(display_text=proposed, speech_text=proposed)
    assert not valid_composition(reply, 'en', 'The standard combined payment is 1500 rupees per month.')


def test_form_submission_rejects_contact_only_office():
    from chat.models import Composition
    from chat.wording import valid_composition

    proposed = 'Submit the form at the Collector’s Special Assistance branch.'
    reply = Composition(display_text=proposed, speech_text=proposed)
    assert not valid_composition(reply, 'en', 'Submit the form at a Tehsil, Talathi or Gram Panchayat office.',
                                 submission_only=True)


def test_workers_ai_timeout_does_not_repeat_a_paid_request(tmp_path):
    async def run():
        calls = 0

        async def handle(_):
            nonlocal calls
            calls += 1
            await asyncio.sleep(1)
            pytest.fail('Provider timeout was not enforced')

        config = settings(tmp_path, chat_provider_timeout_seconds=.02)
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            with pytest.raises(ProviderError):
                await WorkersAI(config, client).embed(['Public scheme guidance'])
        assert calls == 1

    asyncio.run(run())


def test_continuous_chat_attempts_workers_ai_once(tmp_path):
    from fastapi.testclient import TestClient

    from main import app

    calls = []

    def fail(request):
        calls.append(request.url.path.rsplit('/', 1)[-1])
        return httpx.Response(503)

    with TestClient(app) as client:
        provider = app.state.chat_graph.provider
        original = provider.client
        provider.client = httpx.AsyncClient(transport=httpx.MockTransport(fail))
        provider.base_url = 'https://workers.test'
        try:
            key = client.post('/api/conversations').json()['conversation_id']
            response = client.post('/api/chat?continuous=true', json={
                'conversation_id': key, 'message': 'Please help me understand my options',
            })
            assert response.status_code == 200
            assert response.json()['provider_failed'] is True
            assert calls == ['completions']
        finally:
            client.portal.call(provider.client.aclose)
            provider.client = original
