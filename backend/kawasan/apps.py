from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class KawasanConfig(AppConfig):
    default_auto_field = "django.db.models.AutoField"
    name = "kawasan"
    verbose_name = _("Kerja Sama Kawasan")

    def ready(self):
        from kawasan import signals  # noqa: F401
