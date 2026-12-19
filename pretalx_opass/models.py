from django.db import models
from django.utils.translation import gettext_lazy as _
from django_scopes import ScopedManager


def question_field(verbose_name):
    return models.ForeignKey(
        to="submission.Question",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=verbose_name,
    )


class OpassSettings(models.Model):
    event = models.OneToOneField(
        to="event.Event",
        on_delete=models.CASCADE,
        related_name="pretalx_opass_settings",
    )
    en_title_question = question_field(_("English session title"))
    en_description_question = question_field(_("English session description"))
    en_speaker_name_question = question_field(_("English speaker name"))
    en_speaker_bio_question = question_field(_("English speaker biography"))
    co_write_question = question_field(_("Collaborative notes link (co_write)"))
    slide_question = question_field(_("Slides link (slide)"))
    record_question = question_field(_("Recording link (record)"))
    qa_question = question_field(_("Q&A link (qa)"))
    live_question = question_field(_("Live stream link (live)"))
    broadcast_question = question_field(_("Broadcast rooms (broadcast)"))
    include_breaks = models.BooleanField(
        default=False,
        verbose_name=_("Include breaks"),
        help_text=_("Export breaks from the schedule as sessions without speakers."),
    )

    objects = ScopedManager(event="event")

    def __str__(self):
        return f"OpassSettings(event={self.event})"
