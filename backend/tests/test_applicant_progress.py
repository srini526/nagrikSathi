from main import app
from test_chat_api import client, create, send


def test_snapshot_exposes_only_latest_applicant_field_names(client):
    app.state.settings.finale_actions = True
    app.state.settings.finale_explanations = True
    key = create(client)
    send(client, key, 'My age is 68')
    result = send(client, key, 'Am I eligible for IGNOAPS?', language='mr')
    progress = result.applicant_progress.model_dump()
    assert progress['confirmed_fields'] == ('age',)
    assert 'age' not in progress['missing_fields']
    assert 'state' in progress['missing_fields']
    assert progress['scheme']['id'] == 'ignoaps'
    assert progress['scheme']['name'] == result.scheme_cards[0].name
    assert '68' not in str(progress)

    updated = send(client, key, 'My age is 62')
    assert updated.applicant_progress.confirmed_fields == ('age',)
    assert '68' not in updated.applicant_progress.model_dump_json()
    touched = send(client, key, 'Show my information')
    assert touched.applicant_progress.confirmed_fields == ('age',)

    ambiguous = send(client, key, 'I am asking for my mother')
    assert not ambiguous.applicant_progress.confirmed_fields
    assert not ambiguous.applicant_progress.missing_fields
    assert ambiguous.applicant_progress.scheme is None
    switched = send(client, key, 'For my mother')
    assert switched.applicant_changed and not switched.applicant_progress.confirmed_fields
    assert client.delete(f'/api/conversations/{key}').status_code == 204
    new = send(client, create(client), 'hello')
    assert not new.applicant_progress.confirmed_fields


def test_snapshot_is_additive_for_existing_clients(client):
    reply = send(client, create(client), 'Where do I apply for IGNOAPS?')
    assert 'applicant_progress' not in reply.model_dump()
