from django.db import migrations


def seed(apps, schema_editor):
    """Kategori, jenis surat bawaan, dan Template Surat Umum (SOP)."""
    from persuratan import builtin

    builtin.install(
        apps.get_model("persuratan", "LetterCategory"),
        apps.get_model("persuratan", "LetterType"),
        apps.get_model("persuratan", "PersuratanSettings"),
    )


class Migration(migrations.Migration):
    dependencies = [("persuratan", "0001_initial")]

    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
