from django.apps import AppConfig
from django.utils.translation import gettext_lazy

from . import __version__


class PluginApp(AppConfig):
    name = "pretalx_opass"
    verbose_name = "pretalx OPass plugin"

    class PretalxPluginMeta:
        name = gettext_lazy("pretalx OPass plugin")
        author = "COSCUP"
        description = gettext_lazy("pretalx plugin for OPass")
        visible = True
        version = __version__
        category = "FEATURE"
        settings_links = [
            (gettext_lazy("Settings"), "plugins:pretalx_opass:settings", {})
        ]

    def ready(self):
        from . import signals  # noqa: PLC0415, F401 -- imported for receiver registration side effects
