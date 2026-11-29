from django.db import migrations


def forwards(apps, schema_editor):
    from kawasan import builtin

    builtin.install(apps)


class Migration(migrations.Migration):
    dependencies = [("kawasan", "0001_initial")]

    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
