from django import forms
from django.utils.translation import gettext_lazy as _

from pretalx.common.forms.widgets import EnhancedSelect
from pretalx.submission.enums import QuestionTarget, QuestionVariant

from .models import OpassSettings

TEXT_VARIANTS = (QuestionVariant.STRING, QuestionVariant.TEXT)
LINK_VARIANTS = (*TEXT_VARIANTS, QuestionVariant.URL)
LIST_VARIANTS = (*TEXT_VARIANTS, QuestionVariant.CHOICES, QuestionVariant.MULTIPLE)

QUESTION_FIELDS = {
    "en_title_question": (QuestionTarget.SUBMISSION, TEXT_VARIANTS),
    "en_description_question": (QuestionTarget.SUBMISSION, TEXT_VARIANTS),
    "en_speaker_name_question": (QuestionTarget.SPEAKER, TEXT_VARIANTS),
    "en_speaker_bio_question": (QuestionTarget.SPEAKER, TEXT_VARIANTS),
    "co_write_question": (QuestionTarget.SUBMISSION, LINK_VARIANTS),
    "slide_question": (QuestionTarget.SUBMISSION, LINK_VARIANTS),
    "record_question": (QuestionTarget.SUBMISSION, LINK_VARIANTS),
    "qa_question": (QuestionTarget.SUBMISSION, LINK_VARIANTS),
    "live_question": (QuestionTarget.SUBMISSION, LINK_VARIANTS),
    "broadcast_question": (QuestionTarget.SUBMISSION, LIST_VARIANTS),
}


def unscoped_formfield(db_field, **kwargs):
    if db_field.is_relation:
        # Scoped managers raise outside an event scope, and Django evaluates
        # the default queryset when the form class is created.
        kwargs["queryset"] = db_field.related_model.objects.none()
    return db_field.formfield(**kwargs)


class OpassSettingsForm(forms.ModelForm):
    def __init__(self, *args, event, **kwargs):
        super().__init__(*args, **kwargs)
        for name, (target, variants) in QUESTION_FIELDS.items():
            self.fields[name].queryset = event.questions.filter(
                target=target, variant__in=variants
            )

    class Meta:
        model = OpassSettings
        fields = (*QUESTION_FIELDS, "include_breaks")
        formfield_callback = unscoped_formfield
        widgets = dict.fromkeys(QUESTION_FIELDS, EnhancedSelect)
        help_texts = dict.fromkeys(
            QUESTION_FIELDS,
            _(
                "Answers to the selected question are published in the public "
                "OPass export, even if the question itself is not public."
            ),
        )
