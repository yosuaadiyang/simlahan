"""Isi tarif IPL awal (indikatif) untuk peruntukan bawaan yang masih kosong.

Tarif yang sudah diisi petugas tidak disentuh."""

from django.db import migrations


def forwards(apps, schema_editor):
    from kawasan.builtin import IPL_RATE, LAND_USES

    names = [row[0] for row in LAND_USES if row[-1]]
    apps.get_model("kawasan", "LandUse").objects.filter(
        name__in=names, ipl_rate_per_m2_year=0
    ).update(ipl_rate_per_m2_year=IPL_RATE)


class Migration(migrations.Migration):
    dependencies = [("kawasan", "0003_peta_publik")]

    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
