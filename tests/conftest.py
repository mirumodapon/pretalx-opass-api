import datetime as dt

import pytest
from django.core import management
from django_scopes import scopes_disabled

from pretalx.event.domain.event import initialise_event
from pretalx.event.domain.plugins import enable_plugin
from pretalx.event.models import Event, Organiser, Team
from pretalx.person.enums import EmailVerificationState
from pretalx.person.models import SpeakerProfile, User
from pretalx.schedule.domain.release import freeze_schedule
from pretalx.schedule.models import Room, TalkSlot
from pretalx.submission.enums import SubmissionStates
from pretalx.submission.models import Submission, Tag


@pytest.fixture(scope="session", autouse=True)
def collect_static(request):
    management.call_command("collectstatic", "--noinput", "--clear")


@pytest.fixture
def organiser():
    with scopes_disabled():
        o = Organiser.objects.create(name="Super Organiser", slug="superorganiser")
        Team.objects.create(
            name="Organisers",
            organiser=o,
            can_create_events=True,
            can_change_teams=True,
            can_change_organiser_settings=True,
            can_change_event_settings=True,
            can_change_submissions=True,
        )
        Team.objects.create(name="Reviewers", organiser=o, is_reviewer=True)
    return o


@pytest.fixture
def event(organiser):
    today = dt.date.today()
    with scopes_disabled():
        event = Event.objects.create(
            name="Fancy testevent",
            is_public=True,
            slug="test",
            email="orga@orga.org",
            date_from=today,
            date_to=today + dt.timedelta(days=3),
            organiser=organiser,
        )
        initialise_event(event)
        enable_plugin(event, "pretalx_opass")
        event.save()
        for team in organiser.teams.all():
            team.limit_events.add(event)
    return event


@pytest.fixture
def orga_user(event):
    with scopes_disabled():
        user = User.objects.create_user(
            password="orgapassw0rd",
            email="orgauser@orga.org",
            name="Orga User",
            email_verification_state=EmailVerificationState.VERIFIED,
        )
        team = event.organiser.teams.filter(
            can_change_organiser_settings=True, is_reviewer=False
        ).first()
        team.members.add(user)
        team.save()
    return user


@pytest.fixture
def review_user(event):
    with scopes_disabled():
        user = User.objects.create_user(
            password="reviewpassw0rd",
            email="reviewuser@orga.org",
            name="Review User",
            email_verification_state=EmailVerificationState.VERIFIED,
        )
        team = event.organiser.teams.filter(
            can_change_organiser_settings=False, is_reviewer=True
        ).first()
        team.members.add(user)
        team.save()
    return user


@pytest.fixture
def orga_client(orga_user, client):
    client.force_login(orga_user)
    return client


@pytest.fixture
def review_client(review_user, client):
    client.force_login(review_user)
    return client


@pytest.fixture
def room(event):
    with scopes_disabled():
        return Room.objects.create(
            event=event, name={"en": "Main Hall", "zh-hant": "主廳"}, position=1
        )


@pytest.fixture
def speaker(event):
    with scopes_disabled():
        user = User.objects.create_user(
            email="alice@example.org", password="speakerpassw0rd", name="Alice"
        )
        return SpeakerProfile.objects.create(
            user=user, event=event, name="愛麗絲", biography="自我介紹"
        )


@pytest.fixture
def public_tag(event):
    with scopes_disabled():
        return Tag.objects.create(event=event, tag="community", is_public=True)


@pytest.fixture
def submission(event, speaker, public_tag):
    with scopes_disabled():
        submission = Submission.objects.create(
            event=event,
            title="開幕",
            abstract="議程摘要",
            submission_type=event.cfp.default_type,
            state=SubmissionStates.CONFIRMED,
            content_locale="zh-hant",
        )
        submission.speakers.add(speaker)
        submission.tags.add(public_tag)
    return submission


@pytest.fixture
def talk_slot(event, submission, room):
    with scopes_disabled():
        start = event.datetime_from + dt.timedelta(hours=9)
        return TalkSlot.objects.create(
            submission=submission,
            schedule=event.wip_schedule,
            room=room,
            start=start,
            end=start + dt.timedelta(minutes=30),
            is_visible=True,
        )


@pytest.fixture
def release_schedule(event):
    def release(version="v1"):
        with scopes_disabled():
            freeze_schedule(event.wip_schedule, version, notify_speakers=False)
            return Event.objects.get(pk=event.pk).current_schedule

    return release
