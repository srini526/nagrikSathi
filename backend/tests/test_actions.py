from unittest.mock import AsyncMock

import pytest
from pydantic import TypeAdapter, ValidationError

from chat.models import ChatResponse, UiAction
from chat.providers import ProviderError
from test_chat_api import client, create, send


@pytest.fixture
def enabled(client):
    from main import app

    app.state.settings.finale_actions = True
    app.state.settings.finale_recommendations = True
    app.state.settings.finale_explanations = True
    return client


def action(reply):
    assert len(reply.ui_actions) == 1
    return reply.ui_actions[0]


@pytest.mark.parametrize('language, discover, select, documents, assessment, application', [
    ('mr', 'मला कोणत्या योजना मिळू शकतात?', 'दुसरी योजना दाखवा', 'कागदपत्रे दाखवा', 'माझी पात्रता दाखवा', 'अर्ज कुठे करायचा?'),
    ('hi', 'मेरे लिए कौन सी योजनाएं हैं', 'दूसरी योजना दिखाओ', 'जरूरी दस्तावेज दिखाओ', 'मेरी पात्रता बताओ', 'आवेदन कहाँ करें'),
    ('en', 'Show my recommendations', 'Show the second scheme', 'Show my documents', 'Explain my eligibility', 'Where do I apply?'),
    ('mr', 'recommendations दाखवा', 'second scheme दाखवा', 'documents दाखवा', 'माझी eligibility explain', 'apply कुठे करायचा'),
])
def test_reviewed_commands(enabled, language, discover, select, documents, assessment, application):
    key = create(enabled)

    def ask(message):
        return send(enabled, key, message, language=language)

    recommendations = ask(discover)
    assert action(recommendations).type == 'open_recommendations'
    selected = recommendations.scheme_ids[1]
    assert action(ask(select)).scheme_id == selected
    checklist = ask(documents)
    assert action(checklist).type == 'open_checklist' and checklist.checklist.scheme_id == selected
    eligibility = ask(assessment)
    assert action(eligibility).type == 'open_assessment' and eligibility.eligibility.criteria
    guidance = ask(application)
    assert action(guidance).type == 'open_application_guidance' and guidance.application_steps


def test_named_selection_and_missing_artifacts(enabled):
    key = create(enabled)
    assert not send(enabled, key, 'Show the second scheme').ui_actions
    assert not send(enabled, key, 'Show my documents').ui_actions
    result = send(enabled, key, 'Show my recommendations')
    named = result.scheme_cards[1]
    assert action(send(enabled, key, f'Select {named.name}')).scheme_id == named.id


def test_controls_and_scope(enabled):
    from main import app

    key = create(enabled)
    assert not send(enabled, key, 'Show my information').ui_actions
    send(enabled, key, 'I am 68 years old')
    summary = send(enabled, key, 'माझी माहिती दाखवा')
    assert action(summary).confirmed_fields == ('age',)
    assert summary.ui_actions[0].model_dump() == {'type': 'open_applicant_summary', 'confirmed_fields': ('age',)}
    conversational = send(enabled, key, 'हिंदीमध्ये बोला')
    assert conversational.language == 'hi' and conversational.ui_actions == ()
    assert action(send(enabled, key, 'Switch the dashboard language to Marathi')).language == 'mr'
    assert action(send(enabled, key, 'डॅशबोर्डची भाषा इंग्रजीत बदला')).language == 'en'
    assert action(send(enabled, key, 'ऐप की भाषा हिंदी में बदलें')).language == 'hi'
    requested = send(enabled, key, 'मराठी में जवाब दें')
    assert requested.language == 'mr' and requested.ui_actions == ()
    assert action(send(enabled, key, 'Go back to the welcome screen')).type == 'navigate_home'
    assert enabled.get(f'/api/conversations/{key}').status_code == 204
    assert action(send(enabled, key, 'नवीन संवाद सुरू करा', confirm_reset=True)).type == 'request_reset_confirmation'
    assert app.state.chat_sessions.require(key).context['applicant'].age == 68
    assert not send(enabled, key, 'Do not reset the conversation').ui_actions
    assert not send(enabled, key, 'Reset the chat and go home').ui_actions
    assert not send(enabled, key, 'My Aadhaar is 123456789012').ui_actions
    assert not send(enabled, key, 'Show my documents and eligibility').ui_actions
    assert send(enabled, key, 'I am asking for my mother').needs_clarification
    assert not send(enabled, key, 'Show my information').ui_actions
    assert send(enabled, key, 'For my mother').applicant_changed
    assert not send(enabled, key, 'Show my information').ui_actions
    enabled.delete(f'/api/conversations/{key}')
    stale = enabled.post('/api/chat', json={'conversation_id': key, 'message': 'show my documents'})
    assert stale.status_code == 404


@pytest.mark.parametrize('language, initial, phrase', [
    ('en', 'Show my recommendations', 'Repeat that'),
    ('mr', 'योजना दाखवा', 'पुन्हा सांगा'),
    ('hi', 'मेरे लिए कौन सी योजनाएं हैं', 'दोबारा बोलो'),
    ('hi', 'मेरे लिए कौन सी योजनाएं हैं', 'phir se bolo'),
])
def test_replay_reuses_audio_authorization_without_a_turn(enabled, language, initial, phrase):
    from main import app

    key = create(enabled)
    assert send(enabled, key, initial).language == language
    session = app.state.chat_sessions.require(key)
    context, voice = session.context, session.voice_reply
    for _ in range(2):
        response = enabled.post('/api/chat', json={'conversation_id': key, 'message': phrase})
        assert response.headers['X-Voice-Response-Id'] == voice.id
        assert action(ChatResponse.model_validate(response.json())).type == 'replay_response'
        assert session.context is context and session.voice_reply is voice


@pytest.mark.parametrize('payload', [
    {'type': 'external_navigation', 'url': 'https://example.com'},
    {'type': 'navigate_home', 'url': 'https://example.com'},
    {'type': 'open_checklist', 'scheme_id': 'arbitrary_scheme'},
    {'type': 'change_language', 'language': 'fr'},
    {'type': 'open_applicant_summary', 'confirmed_fields': ['bank_account']},
    {'type': 'open_applicant_summary', 'confirmed_fields': [], 'age': 68},
])
def test_action_schema_rejects_unallowlisted_payloads(payload):
    with pytest.raises(ValidationError):
        TypeAdapter(UiAction).validate_python(payload)


def test_artifact_binding_and_provider_failure(enabled, monkeypatch):
    from main import app

    provider = app.state.chat_graph.provider
    monkeypatch.setattr(type(provider), 'enabled', property(lambda _: True))
    failure = AsyncMock(side_effect=ProviderError('fixture'))
    monkeypatch.setattr(provider, 'structured', failure)
    key = create(enabled)
    assert send(enabled, key, 'What is IGNOAPS?', language='en').provider_failed is True
    failure.assert_awaited()
    assert action(send(enabled, key, 'Show my documents')).type == 'open_checklist'
    selected = send(enabled, key, 'Am I eligible for IGNOAPS?', language='en')
    assert action(selected).type == 'open_assessment'
    reply = send(enabled, key, 'I am 68 years old', language='en')
    assert reply.eligibility
    with pytest.raises(ValidationError):
        ChatResponse.model_validate(reply.model_dump() | {
            'ui_actions': [{'type': 'open_checklist', 'scheme_id': 'ignoaps'}],
        })


def test_disabled_keeps_original_contract(client):
    key = create(client)
    reply = send(client, key, 'Where do I apply for IGNOAPS?')
    assert reply.application_steps
    assert 'ui_actions' not in reply.model_dump()
    assert 'provider_failed' not in reply.model_dump()
