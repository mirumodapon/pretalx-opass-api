import json

from pretalx.common.exporter import BaseExporter

from .schedule import build_opass_schedule


class OpassExporter(BaseExporter):
    verbose_name = "OPass Schedule JSON"
    filename_identifier = "opass"
    extension = "json"
    content_type = "application/json"
    icon = "{ }"
    public = True
    show_public = False
    cors = "*"
    requires_released_schedule = True

    def get_data(self, **kwargs):
        return json.dumps(build_opass_schedule(self.schedule), ensure_ascii=False)
