import pytest
from django.urls import reverse
from django_scopes import scope, scopes_disabled

from pretalx.common.models import ActivityLog
from pretalx.submission.enums import QuestionTarget, QuestionVariant
from pretalx.submission.models import Question

from pretalx_opass.forms import OpassSettingsForm
from pretalx_opass.models import OpassSettings
from pretalx_opass.views import SETTINGS_UPDATE_ACTION


def make_question(event, **kwargs):
    defaults = {
        "question": "English title",
        "variant": QuestionVariant.STRING,
        "target": QuestionTarget.SUBMISSION,
    }
    with scopes_disabled():
        return Question.objects.create(event=event, **(defaults | kwargs))


@pytest.fixture
def settings_url(event):
    return reverse("plugins:pretalx_opass:settings", kwargs={"event": event.slug})


@pytest.mark.django_db
def test_orga_can_view_settings_without_creating_them(orga_client, event, settings_url):
    response = orga_client.get(settings_url)

    assert response.status_code == 200
    with scopes_disabled():
        assert not OpassSettings.objects.filter(event=event).exists()


@pytest.mark.django_db
def test_orga_can_save_settings(orga_client, event, settings_url):
    question = make_question(event)

    response = orga_client.post(
        settings_url,
        {"en_title_question": question.pk, "include_breaks": "on"},
        follow=True,
    )

    assert response.status_code == 200
    with scopes_disabled():
        settings = OpassSettings.objects.get(event=event)
        assert settings.en_title_question == question
        assert settings.include_breaks
        assert ActivityLog.objects.filter(
            event=event, action_type=SETTINGS_UPDATE_ACTION
        ).exists()


@pytest.mark.django_db
def test_reviewer_cannot_access_settings(review_client, settings_url):
    assert review_client.get(settings_url).status_code == 404


@pytest.mark.django_db
def test_anonymous_user_is_redirected_to_login(client, settings_url):
    response = client.get(settings_url)

    assert response.status_code == 302
    assert "/login/" in response["Location"]


@pytest.mark.django_db
def test_form_offers_only_matching_questions(event):
    title = make_question(event, question="Title")
    speaker_text = make_question(event, target=QuestionTarget.SPEAKER)
    url = make_question(event, variant=QuestionVariant.URL)
    choices = make_question(event, variant=QuestionVariant.MULTIPLE)

    with scope(event=event):
        form = OpassSettingsForm(event=event)
        title_choices = set(form.fields["en_title_question"].queryset)
        speaker_choices = set(form.fields["en_speaker_name_question"].queryset)
        link_choices = set(form.fields["co_write_question"].queryset)
        broadcast_choices = set(form.fields["broadcast_question"].queryset)

    assert title_choices == {title}
    assert speaker_choices == {speaker_text}
    assert link_choices == {title, url}
    assert broadcast_choices == {title, choices}


@pytest.mark.django_db
def test_form_rejects_question_from_another_target(event):
    speaker_question = make_question(event, target=QuestionTarget.SPEAKER)

    with scope(event=event):
        form = OpassSettingsForm(
            data={"en_title_question": speaker_question.pk},
            event=event,
            instance=OpassSettings(event=event),
        )
        assert not form.is_valid()
    assert "en_title_question" in form.errors


@pytest.mark.django_db
def test_deleting_question_clears_setting(event):
    question = make_question(event)
    with scopes_disabled():
        settings = OpassSettings.objects.create(event=event, en_title_question=question)
        question.delete()
        settings.refresh_from_db()

    assert settings.en_title_question is None
