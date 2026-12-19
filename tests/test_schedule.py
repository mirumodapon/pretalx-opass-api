import datetime as dt

import pytest
from django_scopes import scope, scopes_disabled

from pretalx.schedule.enums import SlotType
from pretalx.schedule.models import TalkSlot
from pretalx.submission.enums import QuestionTarget, QuestionVariant
from pretalx.submission.models import Answer, AnswerOption, Question, Tag

from pretalx_opass.models import OpassSettings
from pretalx_opass.schedule import build_opass_schedule, localize


def make_question(event, **kwargs):
    defaults = {
        "question": "Question",
        "variant": QuestionVariant.STRING,
        "target": QuestionTarget.SUBMISSION,
    }
    with scopes_disabled():
        return Question.objects.create(event=event, **(defaults | kwargs))


def answer(question, text="", options=(), **target):
    with scopes_disabled():
        created = Answer.objects.create(question=question, answer=text, **target)
        for option in options:
            created.options.add(
                AnswerOption.objects.create(question=question, answer=option)
            )
    return created


def configure(event, **settings):
    with scopes_disabled():
        OpassSettings.objects.update_or_create(event=event, defaults=settings)


def build(schedule):
    with scope(event=schedule.event):
        return build_opass_schedule(schedule)


def add_slot(event, room, offset_hours, **kwargs):
    start = event.datetime_from + dt.timedelta(hours=offset_hours)
    with scopes_disabled():
        return TalkSlot.objects.create(
            schedule=event.wip_schedule,
            room=room,
            start=start,
            end=start + dt.timedelta(minutes=15),
            is_visible=True,
            **kwargs,
        )


@pytest.mark.parametrize(
    ("value", "expected"),
    (
        ({"zh-hant": "主廳", "en": "Main Hall"}, "主廳"),
        ({"zh-tw": "主廳", "en": "Main Hall"}, "主廳"),
        ({"en": "Main Hall"}, "Main Hall"),
        ("plain", "plain"),
        (None, ""),
    ),
)
def test_localize_prefers_locales_in_order(value, expected):
    assert localize(value, ("zh-hant", "zh-tw", "en")) == expected


@pytest.mark.django_db
def test_session_falls_back_to_chinese_without_english_questions(
    event, talk_slot, submission, speaker, room, public_tag, release_schedule
):
    schedule = release_schedule()

    result = build(schedule)

    assert result["sessions"] == [
        {
            "id": submission.code,
            "type": str(submission.submission_type_id),
            "room": str(room.pk),
            "start": talk_slot.start.astimezone(event.tz).isoformat(),
            "end": talk_slot.end.astimezone(event.tz).isoformat(),
            "language": "zh-hant",
            "zh": {"title": "開幕", "description": "議程摘要"},
            "en": {"title": "開幕", "description": "議程摘要"},
            "speakers": [speaker.code],
            "tags": [str(public_tag.pk)],
            "uri": submission.urls.public.full(),
        }
    ]


@pytest.mark.django_db
def test_english_text_and_links_come_from_questions(
    event, talk_slot, submission, release_schedule
):
    title = make_question(event)
    description = make_question(event, variant=QuestionVariant.TEXT)
    co_write = make_question(event, variant=QuestionVariant.URL)
    unanswered = make_question(event, variant=QuestionVariant.URL)
    answer(title, "Opening", submission=submission)
    answer(description, "Abstract", submission=submission)
    answer(co_write, " https://hackmd.io/opening ", submission=submission)
    configure(
        event,
        en_title_question=title,
        en_description_question=description,
        co_write_question=co_write,
        slide_question=unanswered,
    )

    session = build(release_schedule())["sessions"][0]

    assert session["en"] == {"title": "Opening", "description": "Abstract"}
    assert session["co_write"] == "https://hackmd.io/opening"
    assert "slide" not in session


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("variant", "text", "options"),
    (
        (QuestionVariant.TEXT, "R0, R1\nR2,", ()),
        (QuestionVariant.MULTIPLE, "", ({"en": "R0"}, {"en": "R1"}, {"en": "R2"})),
    ),
)
def test_broadcast_is_a_list_of_rooms(
    event, talk_slot, submission, release_schedule, variant, text, options
):
    question = make_question(event, variant=variant)
    answer(question, text, options, submission=submission)
    configure(event, broadcast_question=question)

    session = build(release_schedule())["sessions"][0]

    assert session["broadcast"] == ["R0", "R1", "R2"]


@pytest.mark.django_db
def test_speaker_uses_english_questions_with_fallback(
    event, talk_slot, speaker, release_schedule
):
    name = make_question(event, target=QuestionTarget.SPEAKER)
    bio = make_question(event, target=QuestionTarget.SPEAKER)
    answer(name, "Alice", speaker=speaker)
    configure(event, en_speaker_name_question=name, en_speaker_bio_question=bio)

    result = build(release_schedule())

    assert result["speakers"] == [
        {
            "id": speaker.code,
            "avatar": "",
            "zh": {"name": "愛麗絲", "bio": "自我介紹"},
            "en": {"name": "Alice", "bio": "自我介紹"},
        }
    ]


@pytest.mark.django_db
def test_referenced_entities_are_localized(
    event, talk_slot, submission, room, public_tag, release_schedule
):
    with scopes_disabled():
        submission.tags.add(Tag.objects.create(event=event, tag="internal"))
        public_tag.description = {"en": "Community track"}
        public_tag.save()

    result = build(release_schedule())

    assert result["rooms"] == [
        {"id": str(room.pk), "zh": {"name": "主廳"}, "en": {"name": "Main Hall"}}
    ]
    assert result["tags"] == [
        {
            "id": str(public_tag.pk),
            "zh": {"name": "community", "description": "Community track"},
            "en": {"name": "community", "description": "Community track"},
        }
    ]
    assert [entry["id"] for entry in result["session_types"]] == [
        str(submission.submission_type_id)
    ]
    assert result["sessions"][0]["tags"] == [str(public_tag.pk)]


@pytest.mark.django_db
def test_breaks_are_exported_only_when_enabled(
    event, talk_slot, room, release_schedule
):
    add_slot(
        event,
        room,
        12,
        slot_type=SlotType.BREAK,
        description={"en": "Lunch", "zh-hant": "午餐"},
    )
    add_slot(event, room, 13, slot_type=SlotType.BREAK)
    add_slot(event, room, 14, slot_type=SlotType.BLOCKER)
    schedule = release_schedule()

    assert [session["id"] for session in build(schedule)["sessions"]] == [
        talk_slot.submission.code
    ]

    configure(event, include_breaks=True)
    sessions = build(schedule)["sessions"]

    assert len(sessions) == 3
    lunch_session, untitled_break = sessions[1:]
    assert lunch_session["id"].startswith("break-")
    assert lunch_session["zh"]["title"] == "午餐"
    assert lunch_session["en"]["title"] == "Lunch"
    assert lunch_session["speakers"] == []
    assert lunch_session["tags"] == []
    assert "type" not in lunch_session
    assert untitled_break["en"]["title"] == "Break"
