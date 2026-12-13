import pytest

from chat.providers import ProviderError
from main import app
from test_chat_api import client, create, send


@pytest.fixture
def guided(client):
    graph = app.state.chat_graph
    graph.settings.finale_recommendations = True
    graph.settings.chat_retrieval_top_k = 1
    return client


def check_catalog(client, reply):
    applicant = app.state.chat_sessions.require(reply.conversation_id).context['applicant']
    assert set(reply.scheme_ids) == {'ignoaps', 'sanjay_gandhi', 'shravan_bal'}
    assert tuple(result.scheme_id for result in reply.candidate_assessments) == reply.scheme_ids
    for result in reply.candidate_assessments:
        expected = client.post('/api/eligibility/check', json={
            'scheme_id': result.scheme_id, 'applicant': applicant.model_dump(mode='json'),
        }).json()
        assert result.model_dump(mode='json') == expected
        assert set(result.sources) <= set(reply.sources)
    assert reply.active_scheme_id is None
    return {item.scheme_id: item.status for item in reply.candidate_assessments}


@pytest.mark.parametrize('lang,question,age,state,yes,no,years,warning', [
    ('mr', 'मला कोणती पेन्शन योजना मिळू शकते?', 'माझं वय ६८ वर्षं आहे.', 'मी महाराष्ट्रात राहतो.', 'हो', 'नाही', '२०', 'वेगवेगळे पर्याय'),
    ('hi', 'मुझे कौन सी पेंशन मिल सकती है?', 'मेरी उम्र ६८ है', 'मैं महाराष्ट्र में रहता हूँ', 'हाँ', 'नहीं', '२०', 'अलग-अलग विकल्प'),
    ('en', 'Which pension can I get?', 'I am 68', 'I live in Maharashtra', 'yes', 'no', '20', 'alternatives'),
    ('hi', 'Kaunsi pension mere liye hai?', 'Meri umar 68 saal hai', 'Maharashtra', 'haan', 'nahi', '20', 'अलग-अलग विकल्प'),
])
def test_discovery_journey(guided, lang, question, age, state, yes, no, years, warning):
    key = create(guided)
    for text, pending in zip((question, age, state, yes, no, years),
                             ('age', 'state', 'is_bpl', 'has_other_monthly_government_benefit',
                              'maharashtra_residency_years', None), strict=True):
        reply = send(guided, key, text, language=lang)
        assert reply.language == lang and reply.status == 'degraded'
        statuses = check_catalog(guided, reply)
        context = app.state.chat_sessions.require(key).context
        assert context['pending'] == pending
        assert reply.speech_text.count('?') == int(bool(pending))
        if pending:
            assert getattr(context['applicant'], pending) is None
    assert statuses == {'ignoaps': 'potentially_eligible', 'shravan_bal': 'potentially_eligible',
                        'sanjay_gandhi': 'criteria_not_met'}
    assert warning in reply.speech_text and reply.scheme_ids[:2] == ('shravan_bal', 'ignoaps')
    selected = send(guided, key, 'the second one', language=lang)
    assert selected.eligibility.scheme_id == selected.active_scheme_id == 'ignoaps'
    assert send(guided, key, 'documents').checklist.scheme_id == 'ignoaps'


@pytest.mark.parametrize('age,status', [(59, 'criteria_not_met'), (60, 'requires_manual_verification'),
                                        (64, 'requires_manual_verification'), (65, 'potentially_eligible')])
def test_age_and_existing_payment(guided, age, status):
    key = create(guided)
    for text in ('Find pension schemes', str(age), 'Maharashtra', 'yes', 'I receive no monthly assistance'):
        reply = send(guided, key, text)
    assert check_catalog(guided, reply)['ignoaps'] == status
    if age >= 65:
        changed = send(guided, key, 'I receive other government benefits')
        assert check_catalog(guided, changed)['ignoaps'] == 'requires_manual_verification'


def test_alternative_income_route_and_correction(guided):
    key = create(guided)
    for text in ('Which pension?', '65', 'Maharashtra', 'no', 'My annual income is 20000',
                 'I receive no monthly assistance', 'I have lived in Maharashtra for 20 years'):
        reply = send(guided, key, text)
    assert check_catalog(guided, reply)['shravan_bal'] == 'potentially_eligible'
    assert reply.scheme_ids[0] == 'shravan_bal'
    named = send(guided, key, 'Shravan Bal')
    assert named.eligibility.status == 'potentially_eligible'
    assert send(guided, key, 'documents').checklist
    changed = send(guided, key, 'My age is 61')
    assert changed.screening_changed and changed.eligibility.status == 'criteria_not_met'
    assert app.state.chat_sessions.require(key).context['last_checklist'] is None
    assert send(guided, key, 'repeat').eligibility == changed.eligibility
    again = send(guided, key, 'Find other schemes')
    assert check_catalog(guided, again)['shravan_bal'] == 'criteria_not_met'


def test_ambiguity_and_applicant_change(guided):
    key = create(guided)
    for text in ('Which pension?', '68', 'Maharashtra', 'yes'):
        send(guided, key, text)
    for text, field in [('I am on the BPL list and not on the BPL list', 'is_bpl'),
                        ('I am not sure about BPL', 'is_bpl'), ('My age is 66 or 69', 'age'),
                        ('My income is 1800 rupees', 'annual_income_inr')]:
        reply = send(guided, key, text)
        assert reply.needs_clarification and not reply.candidate_assessments
        assert getattr(app.state.chat_sessions.require(key).context['applicant'], field) is None
    switched = send(guided, key, 'My mother is 72')
    assert switched.applicant_changed
    assert app.state.chat_sessions.require(key).context['applicant'].model_dump(exclude_none=True) == {'age': 72}
    check_catalog(guided, switched)


def test_no_match_outside_scope_and_explicit_comparison(guided):
    key = create(guided)
    send(guided, key, 'Which pension?')
    outside = send(guided, key, 'I live in Gujarat')
    assert set(check_catalog(guided, outside).values()) == {'outside_supported_scope'}
    assert not outside.needs_clarification
    comparison = send(guided, key, 'Compare IGNOAPS and Shravan Bal')
    assert set(comparison.scheme_ids) == {'ignoaps', 'shravan_bal'}
    assert 'National guidance' in comparison.speech_text
    explicit = send(guided, key, 'IGNOAPS eligibility criteria')
    assert explicit.active_scheme_id == 'ignoaps' and not explicit.eligibility


def test_provider_failure_and_top_one_do_not_remove_candidates(guided, monkeypatch):
    graph = app.state.chat_graph
    graph.provider.base_url = 'mocked'

    async def failed(*args, **kwargs):
        raise ProviderError('unavailable')

    monkeypatch.setattr(graph.provider, 'structured', failed)
    key = create(guided)
    for text in ('Find pension schemes', '68', 'yes'):
        reply = send(guided, key, text)
        check_catalog(guided, reply)
    assert send(guided, key, 'Shravan Bal eligibility criteria').status == 'degraded'
    assert send(guided, key, 'Check my eligibility for IGNOAPS').eligibility.scheme_id == 'ignoaps'


def test_no_match_and_negative_corrections(guided):
    key = create(guided)
    for text in ('Find pension schemes', '68', 'Maharashtra', 'yes', "I don't receive other government benefits",
                 "I don't have a BPL card", 'My annual income is 75000'):
        reply = send(guided, key, text)
    assert set(check_catalog(guided, reply).values()) == {'criteria_not_met'}
    assert not reply.needs_clarification
    applicant = app.state.chat_sessions.require(key).context['applicant']
    assert applicant.is_bpl is False and applicant.has_other_monthly_government_benefit is False


@pytest.mark.parametrize('prefix', ['Check eligibility', 'पात्रता तपासा', 'पात्रता जाँचें'])
def test_card_selection_keeps_current_relative(guided, prefix):
    key = create(guided)
    choices = send(guided, key, 'My mother is 68')
    card = choices.scheme_cards[0]
    chosen = send(guided, key, f'{prefix} {card.name}')
    assert chosen.eligibility.scheme_id == card.id
    assert app.state.chat_sessions.require(key).context['subject'] == 'mother'
    assert 'age' not in chosen.eligibility.missing_information
