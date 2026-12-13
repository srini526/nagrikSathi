import pytest

from chat.models import Classification, Intent
from chat.providers import ProviderError
from main import app
from test_chat_api import client, create, send
from test_voice import speak, wav

QUESTIONS = [
    ('mr', 'इंदिरा गांधी योजनेसाठी कागदपत्रे कोणती लागतील?', 'कागदपत्रे'),
    ('hi', 'इंदिरा गांधी योजना के लिए कौन से दस्तावेज चाहिए?', 'कागज़ात'),
    ('en', 'What documents do I need for IGNOAPS?', 'documents'),
]


@pytest.mark.parametrize('dashboard', ['mr', 'hi', 'en'])
@pytest.mark.parametrize('language,message,word', QUESTIONS)
@pytest.mark.parametrize('entry', ['text', 'manual', 'continuous'])
def test_reply_and_audio_language_matrix(client, monkeypatch, dashboard, language, message, word, entry):
    key = create(client)
    query = {} if entry == 'text' else {'speech_language_code': language + '-IN', 'speech_language_probability': .96}
    if entry == 'continuous':
        query['continuous'] = 'true'
    response = client.post('/api/chat', params=query, json={
        'conversation_id': key, 'message': message, 'language': dashboard,
    })
    assert response.status_code == 200
    reply = response.json()
    assert reply['language'] == reply['input_language'] == language
    assert reply['conversation_id'] == key and reply['checklist']['scheme_id'] == 'ignoaps'
    assert word in reply['display_text'] == reply['speech_text']

    if entry != 'text':
        calls = []

        async def synthesize(text, voice_language):
            calls.append((text, voice_language))
            return wav()

        monkeypatch.setattr(app.state.voice.provider, 'synthesize', synthesize)
        audio = speak(client, key, response.headers['x-voice-response-id'])
        assert audio.status_code == 200 and audio.headers['content-type'] == 'audio/wav'
        assert calls == [(reply['speech_text'], language)]


@pytest.mark.parametrize('message,language,mixed,term,intent', [
    ('Mujhe pension ke liye apply karna hai', 'hi', True, 'form', Intent.APPLICATION),
    ('मला documents दाखवा', 'mr', True, 'documents', Intent.DOCUMENTS),
    ('Mala kagadpatre konti lagtil?', 'mr', False, 'कागदपत्रे', Intent.DOCUMENTS),
    ('Mujhe kaunse kagaz chahiye?', 'hi', False, 'कागज़ात', Intent.DOCUMENTS),
])
def test_code_mixing_and_romanized_input(client, message, language, mixed, term, intent):
    key = create(client)
    send(client, key, 'What is IGNOAPS?')
    reply = send(client, key, message, language='en')
    assert reply.language == reply.input_language == language
    assert reply.intent == intent and reply.code_mixed == mixed
    assert term in reply.display_text == reply.speech_text
    assert reply.sources


@pytest.mark.parametrize('message', ['Yes.', 'हो.', 'हाँ.', '68.', 'Okay.'])
def test_short_answers_prefer_conversation_over_recognition_and_dashboard(client, message):
    key = create(client)
    send(client, key, 'मला सरकारी योजनांची माहिती पाहिजे.', language='en')
    response = client.post('/api/chat', params={'speech_language_code': 'hi-IN', 'speech_language_probability': .99},
                           json={'conversation_id': key, 'message': message, 'language': 'en'}).json()
    assert response['language'] == 'mr'
    assert 'input_language' not in response
    if message == '68.':
        assert app.state.chat_sessions.require(key).context['applicant'].age == 68


def test_voice_metadata_fills_language_gap_but_yields_to_clear_transcript(client):
    key = create(client)

    def voice(message, code, probability):
        return client.post('/api/chat', params={'speech_language_code': code, 'speech_language_probability': probability},
                           json={'conversation_id': key, 'message': message, 'language': 'en'}).json()

    assert voice('योजना', 'mr-IN', .40)['language'] == 'en'
    assert voice('योजना', 'mr-IN', .94)['language'] == 'mr'
    assert voice('What documents do I need?', 'hi-IN', .98)['language'] == 'en'
    assert voice('इसके लिए आवेदन कहाँ करना है?', 'mr-IN', .98)['language'] == 'hi'


def test_switching_preserves_pending_screening_assessment_and_report(client):
    for flag in ('finale_actions', 'finale_explanations', 'finale_report'):
        setattr(app.state.settings, flag, True)
    key = create(client)
    first = send(client, key, 'मी इंदिरा गांधी योजनेसाठी पात्र आहे का?', language='en')
    assert first.language == 'mr' and first.needs_clarification and first.active_scheme_id == 'ignoaps'
    session = app.state.chat_sessions.require(key)
    before = session.context

    explicit = send(client, key, 'Answer in Hindi', language='en')
    assert explicit.language == 'hi' and explicit.input_language == 'en' and not explicit.ui_actions
    assert session.context == before | {'language': 'hi'}

    assert send(client, key, 'I live in Maharashtra', language='mr').language == 'en'
    assert send(client, key, 'मैं बीपीएल सूची में हूँ।', language='mr').language == 'hi'
    assert send(client, key, '68', language='mr').language == 'hi'
    assessment = send(client, key, 'No.', language='mr')
    assert assessment.language == 'hi' and assessment.eligibility.status == 'potentially_eligible'
    documents = send(client, key, 'What documents do I need?', language='mr')
    assert documents.language == 'en' and documents.ui_actions[0].type == 'open_checklist'
    application = send(client, key, 'इसके लिए आवेदन कहाँ करना है?', language='mr')
    assert application.language == 'hi' and application.ui_actions[0].type == 'open_application_guidance'
    assert session.context['last_assessment'] == assessment.eligibility
    assert session.context['last_checklist'] == documents.checklist

    command = send(client, key, 'Prepare my report in Marathi', language='en')
    assert command.language == 'mr' and command.ui_actions[0].type == 'open_report'
    report = client.get(f'/api/conversations/{key}/report', params={'language': command.language}).json()
    assert report['language'] == 'mr' and report['age'] == 68 and report['is_bpl']
    assert report['assessment'] == assessment.eligibility.model_dump(mode='json')
    assert report['checklist'] == documents.checklist.model_dump(mode='json')
    assert session.context['history'] and session.context['applicant'].state == 'Maharashtra'


@pytest.mark.parametrize('message,code,input_language', [
    ('எனக்கு ஓய்வூதியத் திட்டம் வேண்டும்', None, 'unsupported'),
    ('Bonjour, je voudrais une pension', None, 'unsupported'),
    ('Reply in Spanish', None, 'en'),
    ('vishraam puraskar', 'gu-IN', 'unsupported'),
])
def test_unsupported_language_explains_limit_and_leaves_pending_intact(client, message, code, input_language):
    key = create(client)
    send(client, key, 'Am I eligible for IGNOAPS?')
    session = app.state.chat_sessions.require(key)
    before = session.context
    response = client.post('/api/chat', params={'speech_language_code': code} if code else {}, json={
        'conversation_id': key, 'message': message, 'language': 'mr',
    }).json()
    assert response['input_language'] == input_language
    assert response['language'] == 'en' and response['status'] == 'unsupported'
    assert 'Marathi, Hindi, or English' in response['display_text']
    assert session.context == before


def test_provider_fallback_preserves_confirmed_voice_language(client, monkeypatch):
    provider = app.state.chat_graph.provider

    async def unavailable(*_args, **_kwargs):
        raise ProviderError('fixture')

    monkeypatch.setattr(provider, 'base_url', 'https://fixture.invalid')
    monkeypatch.setattr(provider, 'structured', unavailable)
    key = create(client)
    response = client.post('/api/chat', params={'speech_language_code': 'mr-IN', 'speech_language_probability': .98},
                           json={'conversation_id': key, 'message': 'योजना', 'language': 'en'}).json()
    assert response['language'] == 'mr' and response['provider_failed']
    assert response['status'] == 'degraded' and len(response['scheme_cards']) == 3


def test_classifier_language_is_only_used_when_local_evidence_is_unclear(client, monkeypatch):
    provider = app.state.chat_graph.provider

    async def structured(*_args, **_kwargs):
        if _args[2] is not Classification:
            raise ProviderError('Composition unavailable in this classification fixture')
        return Classification(intent=Intent.DISCOVERY, detected_language='mr', reply_language='hi')

    monkeypatch.setattr(provider, 'base_url', 'https://fixture.invalid')
    monkeypatch.setattr(provider, 'structured', structured)
    key = create(client)
    assert send(client, key, 'योजना', language='hi').language == 'mr'
    assert send(client, key, 'Which pension can I get?', language='hi').language == 'en'


def test_replay_in_another_language_reissues_audio_with_same_evidence(client):
    app.state.settings.finale_actions = True
    key = create(client)
    first = client.post('/api/chat', json={'conversation_id': key, 'message': 'Show my documents for IGNOAPS'})
    next_reply = client.post('/api/chat', json={'conversation_id': key, 'message': 'Repeat in Hindi'})
    assert next_reply.status_code == 200 and next_reply.json()['language'] == 'hi'
    assert next_reply.json()['checklist'] == first.json()['checklist']
    assert first.headers['x-voice-response-id'] != next_reply.headers['x-voice-response-id']
    assert speak(client, key, first.headers['x-voice-response-id']).status_code == 404
