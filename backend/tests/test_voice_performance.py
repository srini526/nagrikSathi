import re

import pytest

from main import app
from test_voice import chat, client, speak, wav
from chat.sessions import VOICE_RESPONSE_HEADER


@pytest.mark.parametrize('language, eligibility, documents, full', [
    ('mr', 'इंदिरा गांधी पेन्शन योजनेसाठी मी पात्र आहे का?', 'कागदपत्रे कोणती लागतील?', 'सर्व कागदपत्रे दाखवा'),
    ('hi', 'क्या मैं इंदिरा गांधी पेंशन के लिए पात्र हूँ?', 'कौन से दस्तावेज चाहिए?', 'सभी दस्तावेज दिखाओ'),
    ('en', 'Am I eligible for IGNOAPS?', 'What documents do I need?', 'Show all documents'),
])
def test_short_spoken_route_preserves_display_and_evidence(client, language, eligibility, documents, full):
    app.state.settings.finale_explanations = True
    app.state.settings.finale_actions = True

    def journey(short):
        app.state.settings.finale_short_speech = short
        session = client.post('/api/conversations').json()['conversation_id']
        return [client.post('/api/chat', json={
            'conversation_id': session, 'message': message, 'language': language,
        }) for message in (eligibility, documents, full)]

    reference = journey(False)
    optimized = journey(True)
    for index, (original, updated) in enumerate(zip(reference, optimized, strict=True)):
        assert original.status_code == updated.status_code == 200
        assert re.search(r'retrieval;dur=\d+\.\d', updated.headers['server-timing'])
        assert 'llm' not in updated.headers['server-timing']
        initial, brief = original.json(), updated.json()
        if index < 2:
            assert 0 < len(brief['speech_text']) < len(initial['speech_text'])
        else:
            assert brief['speech_text'] == brief['display_text']
        for field in ('eligibility', 'checklist', 'application_steps', 'display_text', 'sources', 'suggested_next_question'):
            assert brief[field] == initial[field]
        if index == 0:
            assert brief['suggested_next_question'] in brief['speech_text']
        else:
            assert brief['checklist']['required_documents']


def test_cached_audio_reports_hit_and_checks_voice_settings(client, monkeypatch):
    service = app.state.voice
    calls = []

    async def synthesize(text, language):
        calls.append((language, service.provider.settings.sarvam_tts_speaker))
        return wav()

    monkeypatch.setattr(service.provider, 'synthesize', synthesize)
    session, reply = chat(client, 'How much is the Indira Gandhi pension benefit?')
    token = reply.headers[VOICE_RESPONSE_HEADER]
    assert 'tts-generation;dur=' in speak(client, session, token).headers['server-timing']
    assert 'cache-hit;dur=' in speak(client, session, token).headers['server-timing']
    original_configuration = client.get('/api/voice/status').json()['voice_configuration']
    monkeypatch.setattr(service.provider.settings, 'sarvam_tts_speaker', 'ratan')
    assert client.get('/api/voice/status').json()['voice_configuration'] != original_configuration
    assert 'tts-generation;dur=' in speak(client, session, token).headers['server-timing']
    other, same = chat(client, 'How much is the Indira Gandhi pension benefit?')
    assert speak(client, other, token).status_code == 404
    assert 'tts-generation;dur=' in speak(client, other, same.headers[VOICE_RESPONSE_HEADER]).headers['server-timing']
    assert calls == [('en', 'priya'), ('en', 'ratan'), ('en', 'ratan')]


def test_known_wording_and_semantic_follow_up_both_use_reviewed_composition(client, monkeypatch):
    provider = app.state.chat_graph.provider
    calls = []
    from chat.models import Classification, Composition, CompositionReview, Intent

    async def structured(prompt, data, schema, **kwargs):
        calls.append(schema)
        if schema is Classification:
            return Classification(intent=Intent.APPLICATION, continuity='continue')
        if schema is CompositionReview:
            return CompositionReview(approved=True)
        text = ('तलाठी कार्यालयात अर्ज मागा.' if data['reply_language'] == 'mr'
                else 'It is an old-age pension for eligible applicants.')
        return Composition(display_text=text, speech_text=text)

    monkeypatch.setattr(provider, 'base_url', 'https://fixture.invalid')
    monkeypatch.setattr(provider, 'structured', structured)
    app.state.settings.finale_short_speech = True
    session, reply = chat(client, 'What is IGNOAPS?')
    assert reply.json()['benefits'] and calls == [Composition, CompositionReview]
    assert 'composed;dur=' in reply.headers['server-timing']
    _, follow_up = chat(client, 'काही guidance द्याल?', session)
    assert follow_up.json()['application_steps']
    assert calls == [Composition, CompositionReview, Classification, Composition, CompositionReview]
    assert 'composed;dur=' in follow_up.headers['server-timing']


def test_new_applicant_invalidates_same_spoken_text(client):
    from chat.models import ChatResponse

    key, reply = chat(client, 'Where do I apply for IGNOAPS?')
    response = ChatResponse.model_validate(reply.json())
    session = app.state.chat_sessions.require(key)
    initial = session.voice_reply.id
    assert session.set_voice_reply(response) == initial
    assert session.set_voice_reply(response.model_copy(update={'applicant_changed': True})) != initial
