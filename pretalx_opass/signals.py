from django.dispatch import receiver
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from pretalx.common.signals import activitylog_display, register_data_exporters
from pretalx.orga.signals import nav_event_settings

from .exporter import OpassExporter
from .views import SETTINGS_UPDATE_ACTION

SETTINGS_VIEW_NAME = "plugins:pretalx_opass:settings"


@receiver(nav_event_settings, dispatch_uid="pretalx_opass_nav_event_settings")
def pretalx_opass_nav_event_settings(sender, request, **kwargs):
    if not request.user.has_perm("event.update_event", request.event):
        return []
    return [
        {
            "label": _("OPass"),
            "url": reverse(SETTINGS_VIEW_NAME, kwargs={"event": request.event.slug}),
            "active": request.resolver_match.view_name == SETTINGS_VIEW_NAME,
        }
    ]


@receiver(activitylog_display, dispatch_uid="pretalx_opass_activitylog_display")
def pretalx_opass_activitylog_display(sender, activitylog, **kwargs):
    if activitylog.action_type == SETTINGS_UPDATE_ACTION:
        return _("The OPass settings have been modified.")
    return None


@receiver(register_data_exporters, dispatch_uid="pretalx_opass_register_exporter")
def pretalx_opass_register_exporter(sender, **kwargs):
    return OpassExporter
