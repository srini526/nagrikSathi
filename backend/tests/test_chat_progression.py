import pytest

from chat.interpret import safe_voice_question
from main import app

from test_chat_api import client, create, send


MARATHI_JOURNEY = (
    'मला pension-ची गरज आहे. माझी eligibility criteria काय असेल?',
    'श्रवण बाळ सेवा State Pension Scheme-ची Eligibility Criteria काय आहे?',
    'मला महाराष्ट्रात श्रवणबाळसेवा राज्य निरुद्योग योजनेवरची माहिती पाहिजे.',
    'मी पेन्शन योजनेसाठी पात्र आहे का?',
)


def test_reported_marathi_journey(client):
    key = create(client)
    first, criteria, information, personal = [send(client, key, message, language='mr') for message in MARATHI_JOURNEY]
    assert all(reply.language == 'mr' for reply in (first, criteria, information, personal))
    assert 'वय' in first.suggested_next_question
    assert criteria.scheme_ids == information.scheme_ids == personal.scheme_ids == ('shravan_bal',)
    assert criteria.eligibility is None and criteria.suggested_next_question is None
    assert '65' in criteria.speech_text and '21,000' in criteria.speech_text
    assert '1500' in information.speech_text and 'तलाठी' in information.speech_text
    assert '21,000' not in information.speech_text
    assert information.suggested_next_question is None
    assert personal.eligibility.status == 'insufficient_information'
    assert 'राज्यात' in personal.suggested_next_question


@pytest.mark.parametrize('name', (
    'Shravan Bal', 'Shrawan Bal', 'Shravanbal', 'श्रावणबाळ', 'श्रावण बाळ',
    'श्रवण बाळ', 'श्रवणबाळ', 'श्रवणबाळसेवा', 'श्रवण बाळ सेवा State Pension Scheme',
))
def test_verified_aliases(name, client):
    reply = send(client, create(client), f'{name} eligibility criteria', language='en')
    assert reply.active_scheme_id == 'shravan_bal'
    assert reply.intent == 'eligibility_criteria' and reply.eligibility is None
    assert reply.suggested_next_question is None


def test_fuzzy_scheme_requires_confirmation_and_can_change_scheme(client):
    key = create(client)
    uncertain = send(client, key, 'Shravan Bahl eligibility criteria', language='en')
    assert uncertain.scheme_ids == ('shravan_bal',) and uncertain.active_scheme_id is None
    assert 'scheme you mean' in uncertain.suggested_next_question
    confirmed = send(client, key, 'Yes', language='en')
    assert confirmed.active_scheme_id == 'shravan_bal' and '21,000' in confirmed.speech_text
    switched = send(client, key, 'Sanjay Gandhi documents', language='en')
    assert switched.active_scheme_id == 'sanjay_gandhi' and switched.checklist.scheme_id == 'sanjay_gandhi'
    assert send(client, key, 'How do I apply?').application_steps


def test_repeated_unclear_scheme_advances_to_screening(client):
    key = create(client)
    assert 'scheme you mean' in send(client, key, 'Shravan Bahl pension').suggested_next_question
    guided = send(client, key, 'Shravan Bahl pension')
    assert 'age' in guided.suggested_next_question and guided.candidate_assessments
    next_question = send(client, key, 'I don’t know').suggested_next_question
    assert 'BPL' in next_question
    assert 'age' not in next_question


def test_comparison_keeps_the_active_scheme_and_shows_distinct_criteria(client):
    key = create(client)
    send(client, key, 'Shravan Bal eligibility criteria')
    comparison = send(client, key, 'Compare IGNOAPS and Sanjay Gandhi')
    assert comparison.intent == 'scheme_comparison'
    assert set(comparison.scheme_ids) == {'ignoaps', 'sanjay_gandhi'}
    assert 'National guidance starts at age 60' in comparison.speech_text and 'under 65' in comparison.speech_text
    assert send(client, key, 'What documents do I need?').checklist.scheme_id == 'shravan_bal'


def test_context_limits_and_subject_privacy(client):
    key = create(client)
    history = app.state.chat_sessions._sessions[key]
    send(client, key, 'Am I eligible for Shravan Bal?')
    send(client, key, 'My age is 70')
    send(client, key, 'My annual income is 20000 rupees')
    assert '20000' not in str(history.context['history'])
    assert history.context['applicant'].annual_income_inr == 20000
    send(client, key, 'My mother is 75')
    assert history.context['subject'] == 'mother' and history.context['applicant'].age == 75
    assert history.context['applicant'].annual_income_inr is None
    assert len(history.context['history']) == 1
    for _ in range(4):
        send(client, key, 'What are the eligibility criteria? Tell me in detail.')
    assert len(history.context['history']) <= 5
    assert sum(len(item['user']) + len(item['assistant']) for item in history.context['history']) <= 2400


@pytest.mark.parametrize('dashboard', ('en', 'hi', 'mr'))
def test_code_mixed_input_wins_over_dashboard_language(client, dashboard):
    reply = send(client, create(client), 'श्रवण बाळ eligibility criteria बताइए', language=dashboard)
    assert reply.language == reply.input_language == 'hi' and reply.code_mixed
    assert 'परिवार' in reply.display_text and 'परिवार' in reply.speech_text
    assert reply.scheme_cards[0].name == app.state.chat_graph.knowledge.get_scheme('shravan_bal').localization.names.hi


def test_spoken_language_switch_overrides_request_language_and_reset_can_wait(client):
    key = create(client)
    send(client, key, 'Am I eligible for IGNOAPS?', language='en')
    send(client, key, 'My age is 68', language='en')
    switch = send(client, key, 'पुन्हा सांगा हिंदीमध्ये', language='en')
    assert switch.intent == 'repeat_previous_response' and switch.language == 'hi'
    confirm = send(client, key, 'नई बातचीत शुरू करें', language='hi', confirm_reset=False)
    assert confirm.intent == 'confirm_reset_conversation'
    assert app.state.chat_sessions._sessions[key].context['applicant'].age == 68
    reset = send(client, key, 'नई बातचीत शुरू करें', language='hi', confirm_reset=True)
    assert reset.intent == 'reset_conversation'
    assert app.state.chat_sessions._sessions[key].context['applicant'].age is None


def test_only_allowlisted_voice_questions_are_eligible_for_faster_review():
    assert safe_voice_question('What documents do I need?')
    assert safe_voice_question('अर्ज कसा करायचा?')
    assert safe_voice_question('आवेदन कैसे करें?')
    for message in ('My age is 68', 'Which Shravan Bahl documents?', 'My OTP is 123456', 'New conversation', 'Maharashtra'):
        assert not safe_voice_question(message)


def test_model_gets_context_without_authority_over_facts_or_language(client, monkeypatch):
    from chat.models import Classification

    key = create(client)
    send(client, key, 'Am I eligible for IGNOAPS?', language='en')
    send(client, key, 'My age is 69', language='en')
    graph = app.state.chat_graph
    graph.provider.base_url = 'mocked'
    calls = []

    async def interpret(instructions, data, schema, **kwargs):
        if schema is not Classification:
            from chat.providers import ProviderError

            raise ProviderError('Composition unavailable in this classification fixture')
        calls.append(data)
        assert schema is Classification
        assert data['active_scheme'] == 'ignoaps' and data['previous_goal'] == 'eligibility_assessment'
        assert data['confirmed_applicant_facts'] == {'age': 69}
        assert data['pending_question'] == 'state' and data['reply_language'] == 'en'
        assert data['history'][-1]['user'] == 'My age is [number]'
        return Classification(intent='eligibility_assessment', scheme_id='sanjay_gandhi', continuity='continue',
                              reply_language='hi', fact_candidates={'age': 65, 'is_bpl': True}, ambiguity='age')

    monkeypatch.setattr(graph.provider, 'structured', interpret)
    answer = send(client, key, 'Could this work for me?', language='en')
    assert len(calls) == 1 and answer.active_scheme_id == 'ignoaps' and answer.language == 'en'
    assert 'is_bpl' in answer.eligibility.missing_information
    assert app.state.chat_sessions._sessions[key].context['applicant'].age == 69
