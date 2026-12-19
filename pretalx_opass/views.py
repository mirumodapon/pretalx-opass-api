from django.contrib import messages
from django.utils.translation import gettext_lazy as _
from django.views.generic import UpdateView

from pretalx.common.views.mixins import EventPermissionRequired

from .forms import OpassSettingsForm
from .models import OpassSettings

SETTINGS_UPDATE_ACTION = "pretalx_opass.settings.update"


class OpassSettingsView(EventPermissionRequired, UpdateView):
    permission_required = "event.update_event"
    write_permission_required = "event.update_event"
    form_class = OpassSettingsForm
    template_name = "pretalx_opass/settings.html"

    def get_object(self, queryset=None):
        event = self.request.event
        return OpassSettings.objects.filter(event=event).first() or OpassSettings(
            event=event
        )

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "event": self.request.event}

    def get_success_url(self):
        return self.request.path

    def form_valid(self, form):
        response = super().form_valid(form)
        self.request.event.log_action(
            SETTINGS_UPDATE_ACTION, person=self.request.user, orga=True
        )
        messages.success(self.request, _("The OPass settings have been saved."))
        return response
