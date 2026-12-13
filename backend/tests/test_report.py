import pytest

from main import app
from test_chat_api import client, create, send


@pytest.fixture
def reports(client):
    for flag in ('finale_recommendations', 'finale_explanations', 'finale_actions', 'finale_report'):
        setattr(app.state.settings, flag, True)
    return client


def get_report(client, key, language='en'):
    return client.get(f'/api/conversations/{key}/report', params={'language': language})


def complete(client, key):
    for message in ('Which pension can I get?', 'I am 68', 'I live in Maharashtra',
                    'yes', 'no', '20', 'the second one'):
        reply = send(client, key, message, language='en')
    return reply


@pytest.mark.parametrize('language,command', [
    ('en', 'Prepare my assistance report'),
    ('en', 'Create a report with my document checklist'),
    ('mr', 'माझा अहवाल तयार करा.'),
    ('mr', 'माझ्या पात्रतेचा रिपोर्ट दाखवा.'),
    ('mr', 'कागदपत्रांसह रिपोर्ट तयार करा.'),
    ('hi', 'मेरी पात्रता रिपोर्ट तैयार करो.'),
    ('hi', 'दस्तावेजों के साथ रिपोर्ट दिखाओ.'),
    ('hi', 'meri eligibility report dikhao'),
])
def test_report_command_is_preview_only_and_does_not_renew(reports, language, command):
    key = create(reports)
    complete(reports, key)
    session = app.state.chat_sessions.require(key)
    context = session.context
    touched_at = session.touched_at
    response = send(reports, key, command, language=language)
    assert response.intent == 'prepare_report'
    assert response.ui_actions[0].type == 'open_report'
    assert response.language == language
    report = get_report(reports, key, language)
    assert report.status_code == 200 and report.headers['cache-control'] == 'no-store'
    assert report.json()['applicant_progress']['scheme']['name'] == response.applicant_progress.scheme.name
    assert session.context == context | {'language': language} and session.touched_at == touched_at


def test_complete_report_uses_assessment_and_checklist(reports):
    key = create(reports)
    selected = complete(reports, key)
    assert selected.active_scheme_id == 'ignoaps'
    checklist = send(reports, key, 'Show my documents').checklist
    data = get_report(reports, key).json()
    assert data['assessment'] == selected.eligibility.model_dump(mode='json')
    assert data['checklist'] == checklist.model_dump(mode='json')
    assert data['age'] == 68 and data['is_bpl'] is True
    assert data['verified_on'] and data['generated_at']
    assert data['sources'] and all(source['url'].startswith('https://') for source in data['sources'])
    assert data['checklist']['portals'] and 'conversation_id' not in data


def test_selection_required_and_missing_facts_remain_unknown(reports):
    key = create(reports)
    assert get_report(reports, key).status_code == 409
    assert len(send(reports, key, 'Show my recommendations').candidate_assessments) == 3
    assert get_report(reports, key).status_code == 409
    assert 'Select a scheme' in send(reports, key, 'Show my eligibility report', language='en').display_text
    send(reports, key, 'Am I eligible for IGNOAPS?')
    data = get_report(reports, key).json()
    assert data['age'] is None and data['is_bpl'] is None
    assert data['assessment']['status'] == 'insufficient_information'
    assert data['applicant_progress']['missing_fields']
    assert not data['applicant_progress']['confirmed_fields']


def test_correction_applicant_switch_session_isolation_and_reset(reports):
    key, other = create(reports), create(reports)
    complete(reports, key)
    assert get_report(reports, other).status_code == 409
    send(reports, key, 'My age is 61')
    corrected = get_report(reports, key).json()
    assert corrected['age'] == 61 and corrected['assessment']['status'] == 'requires_manual_verification'
    send(reports, key, 'I am asking for my mother')
    assert get_report(reports, key).status_code == 409
    send(reports, key, 'For my mother')
    switched = get_report(reports, key).json()
    assert switched['age'] is None and not switched['applicant_progress']['confirmed_fields']
    assert switched['assessment']['status'] == 'insufficient_information'
    send(reports, key, 'Am I eligible for IGNOAPS?')
    assert get_report(reports, key).json()['age'] is None
    assert reports.delete(f'/api/conversations/{key}').status_code == 204
    assert get_report(reports, key).status_code == 404


def test_expiry_and_report_disabled_or_unsupported(reports):
    key = create(reports)
    complete(reports, key)
    assert not send(reports, key, 'Print my report').ui_actions
    assert not send(reports, key, 'Do not show my eligibility report').ui_actions
    assert not send(reports, key, 'My Aadhaar is 123456789012. Show my eligibility report').ui_actions
    app.state.settings.finale_report = False
    assert get_report(reports, key).status_code == 403
    assert not send(reports, key, 'Prepare my assistance report').ui_actions
    app.state.settings.finale_report = True
    session = app.state.chat_sessions.require(key)
    session.touched_at -= app.state.chat_sessions.ttl + 1
    assert get_report(reports, key).status_code == 410
    assert reports.post('/api/chat', json={'conversation_id': key, 'message': 'Prepare my assistance report'}).status_code == 404
