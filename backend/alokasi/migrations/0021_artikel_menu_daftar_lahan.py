"""Menu portal "Peta Lahan" sekarang bernama "Daftar Lahan"; sesuaikan artikel
bawaan yang menyebutnya. Kalimat yang sudah diubah petugas tidak tersentuh."""

from django.db import migrations

SLUG = "tahapan-permohonan-alokasi-tanah"
OLD = "di menu Peta Lahan, lalu klik Ajukan permohonan alokasi."
NEW = "di menu Daftar Lahan, lalu klik Ajukan permohonan alokasi."


def _replace(apps, old, new):
    InfoPage = apps.get_model("alokasi", "InfoPage")
    for page in InfoPage.objects.filter(slug=SLUG, body__contains=old):
        page.body = page.body.replace(old, new)
        page.save(update_fields=["body"])


def forwards(apps, schema_editor):
    _replace(apps, OLD, NEW)


def backwards(apps, schema_editor):
    _replace(apps, NEW, OLD)


class Migration(migrations.Migration):
    dependencies = [("alokasi", "0020_investasi_pin_pelacakan")]

    operations = [migrations.RunPython(forwards, backwards)]
