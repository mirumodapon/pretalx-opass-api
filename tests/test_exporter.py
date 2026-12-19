import json

import pytest
from django_scopes import scopes_disabled

from pretalx.event.domain.plugins import disable_plugin


@pytest.fixture
def export_url(event):
    return f"{event.urls.export}opass.json"


@pytest.mark.django_db
def test_released_schedule_is_publicly_exported(
    client, event, talk_slot, submission, release_schedule, export_url
):
    release_schedule()

    response = client.get(export_url)

    assert response.status_code == 200
    assert response["Content-Type"] == "application/json"
    assert response["Access-Control-Allow-Origin"] == "*"
    data = json.loads(response.content)
    assert [session["id"] for session in data["sessions"]] == [submission.code]
    assert "開幕" in response.content.decode()


@pytest.mark.django_db
def test_unreleased_schedule_is_not_exported(client, talk_slot, export_url):
    assert client.get(export_url).status_code == 404


@pytest.mark.django_db
def test_organiser_cannot_export_unreleased_schedule(
    orga_client, talk_slot, export_url
):
    assert orga_client.get(export_url).status_code == 404


@pytest.mark.django_db
def test_export_is_unavailable_when_plugin_is_disabled(
    client, event, talk_slot, release_schedule, export_url
):
    release_schedule()
    with scopes_disabled():
        disable_plugin(event, "pretalx_opass")
        event.save()

    assert client.get(export_url).status_code == 404


@pytest.mark.django_db
def test_export_of_non_public_event_is_hidden(
    client, event, talk_slot, release_schedule, export_url
):
    release_schedule()
    with scopes_disabled():
        event.is_public = False
        event.save()

    assert client.get(export_url).status_code == 404
