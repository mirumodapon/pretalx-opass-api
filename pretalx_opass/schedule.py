import re

from django.db.models import Prefetch, Q
from django.utils import translation

from pretalx.schedule.enums import SlotType
from pretalx.submission.domain.queries.submission import sorted_speakers_prefetch
from pretalx.submission.enums import QuestionVariant
from pretalx.submission.models import Answer, Tag

from .models import OpassSettings

LINK_FIELDS = ("co_write", "slide", "record", "qa", "live")
SESSION_QUESTION_FIELDS = (
    "en_title_question",
    "en_description_question",
    *(f"{field}_question" for field in LINK_FIELDS),
    "broadcast_question",
)
SPEAKER_QUESTION_FIELDS = ("en_speaker_name_question", "en_speaker_bio_question")
CHOICE_VARIANTS = (QuestionVariant.CHOICES, QuestionVariant.MULTIPLE)
LIST_SEPARATOR = re.compile(r"[,\n]")


def localize(value, locales):
    if not value:
        return ""
    data = getattr(value, "data", value)
    if not isinstance(data, dict):
        return str(data)
    return next(
        (data[locale] for locale in locales if data.get(locale)),
        next((text for text in data.values() if text), ""),
    )


def build_opass_schedule(schedule):
    return OpassScheduleBuilder(schedule).build()


class OpassScheduleBuilder:
    def __init__(self, schedule):
        self.schedule = schedule
        self.event = schedule.event
        self.settings = OpassSettings.objects.select_related(
            *SESSION_QUESTION_FIELDS, *SPEAKER_QUESTION_FIELDS
        ).filter(event=self.event).first() or OpassSettings(event=self.event)
        self.zh_locales = ("zh-hant", "zh-tw", self.event.locale)
        self.en_locales = ("en", self.event.locale)

    def build(self):
        slots = list(self.get_slots())
        submissions = [slot.submission for slot in slots if slot.submission]
        speakers = list(
            {
                speaker.pk: speaker
                for submission in submissions
                for speaker in submission.sorted_speakers
            }.values()
        )
        self.session_answers = self.get_answers(
            SESSION_QUESTION_FIELDS, submission__in=submissions
        )
        self.speaker_answers = self.get_answers(
            SPEAKER_QUESTION_FIELDS, speaker__in=speakers
        )
        rooms = {slot.room.pk: slot.room for slot in slots}.values()
        session_types = {
            submission.submission_type.pk: submission.submission_type
            for submission in submissions
        }.values()
        tags = {
            tag.pk: tag
            for submission in submissions
            for tag in submission.opass_public_tags
        }.values()
        return {
            "sessions": [self.build_session(slot) for slot in slots],
            "speakers": [self.build_speaker(speaker) for speaker in speakers],
            "session_types": [
                self.build_named_entity(session_type.pk, session_type.name)
                for session_type in session_types
            ],
            "rooms": [
                self.build_named_entity(room.pk, room.name, room.description)
                for room in sorted(
                    rooms, key=lambda room: (room.position or 0, room.pk)
                )
            ],
            "tags": [
                self.build_named_entity(tag.pk, tag.tag, tag.description)
                for tag in tags
            ],
        }

    def get_slots(self):
        exported = Q(submission__isnull=False)
        if self.settings.include_breaks:
            exported |= Q(submission__isnull=True, slot_type=SlotType.BREAK)
        return (
            self.schedule.talks.filter(
                exported, is_visible=True, start__isnull=False, room__isnull=False
            )
            .select_related("room", "submission__submission_type", "submission__event")
            .prefetch_related(
                sorted_speakers_prefetch("submission__"),
                Prefetch(
                    "submission__tags",
                    queryset=Tag.objects.filter(is_public=True),
                    to_attr="opass_public_tags",
                ),
            )
            .order_by("start", "room__position", "room__pk")
        )

    def get_answers(self, question_fields, **target_filter):
        question_ids = [
            question_id
            for field in question_fields
            if (question_id := getattr(self.settings, f"{field}_id"))
        ]
        if not question_ids:
            return {}
        answers = Answer.objects.filter(
            question_id__in=question_ids, **target_filter
        ).prefetch_related("options")
        return {
            (answer.question_id, answer.submission_id or answer.speaker_id): answer
            for answer in answers
        }

    def answer_text(self, answers, question_field, target):
        question = getattr(self.settings, question_field)
        answer = question and answers.get((question.pk, target.pk))
        if not answer:
            return ""
        return (answer.answer or "").strip()

    def option_texts(self, answer):
        return [
            localize(option.answer, (self.event.locale,))
            for option in answer.options.all()
        ]

    def broadcast_rooms(self, submission):
        question = self.settings.broadcast_question
        answer = question and self.session_answers.get((question.pk, submission.pk))
        if not answer:
            return []
        if question.variant in CHOICE_VARIANTS:
            return self.option_texts(answer)
        return [
            item.strip()
            for item in LIST_SEPARATOR.split(answer.answer or "")
            if item.strip()
        ]

    def build_session(self, slot):
        if not slot.submission:
            return self.build_break(slot)
        submission = slot.submission
        title = submission.title
        description = submission.abstract or ""
        session = {
            "id": submission.code,
            "type": str(submission.submission_type.pk),
            "room": str(slot.room.pk),
            "start": slot.local_start.isoformat(),
            "end": slot.local_end.isoformat(),
            "language": submission.content_locale,
            "zh": {"title": title, "description": description},
            "en": {
                "title": self.answer_text(
                    self.session_answers, "en_title_question", submission
                )
                or title,
                "description": self.answer_text(
                    self.session_answers, "en_description_question", submission
                )
                or description,
            },
            "speakers": [speaker.code for speaker in submission.sorted_speakers],
            "tags": [str(tag.pk) for tag in submission.opass_public_tags],
            "uri": submission.urls.public.full(),
        }
        for field in LINK_FIELDS:
            if value := self.answer_text(
                self.session_answers, f"{field}_question", submission
            ):
                session[field] = value
        if broadcast := self.broadcast_rooms(submission):
            session["broadcast"] = broadcast
        return session

    def build_break(self, slot):
        return {
            "id": f"break-{slot.pk}",
            "room": str(slot.room.pk),
            "start": slot.local_start.isoformat(),
            "end": slot.local_end.isoformat(),
            "zh": {"title": self.break_title(slot, self.zh_locales), "description": ""},
            "en": {"title": self.break_title(slot, self.en_locales), "description": ""},
            "speakers": [],
            "tags": [],
        }

    def break_title(self, slot, locales):
        if title := localize(slot.description, locales):
            return title
        with translation.override(locales[0]):
            return str(SlotType.BREAK.label)

    def build_speaker(self, speaker):
        name = speaker.get_display_name()
        bio = speaker.biography or ""
        avatar = (
            speaker.get_avatar_url(event=self.event)
            if self.event.cfp.request_avatar
            else ""
        )
        return {
            "id": speaker.code,
            "avatar": avatar or "",
            "zh": {"name": name, "bio": bio},
            "en": {
                "name": self.answer_text(
                    self.speaker_answers, "en_speaker_name_question", speaker
                )
                or name,
                "bio": self.answer_text(
                    self.speaker_answers, "en_speaker_bio_question", speaker
                )
                or bio,
            },
        }

    def build_named_entity(self, pk, name, description=None):
        entity = {
            "id": str(pk),
            "zh": {"name": localize(name, self.zh_locales)},
            "en": {"name": localize(name, self.en_locales)},
        }
        for language, locales in (("zh", self.zh_locales), ("en", self.en_locales)):
            if text := localize(description, locales):
                entity[language]["description"] = text
        return entity
