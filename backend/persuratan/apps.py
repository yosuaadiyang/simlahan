from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class PersuratanConfig(AppConfig):
    default_auto_field = "django.db.models.AutoField"
    name = "persuratan"
    verbose_name = _("Persuratan")
