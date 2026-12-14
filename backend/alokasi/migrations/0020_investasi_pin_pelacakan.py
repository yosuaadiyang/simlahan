"""PIN pelacakan publik untuk permintaan investasi (audit keamanan F-003).

Pelacakan tanpa login sebelumnya cukup nomor berurutan + surel investor.
Permintaan yang sudah ada diberi PIN acak 64-bit.
"""

import secrets

from django.db import migrations, models


def fill_pins(apps, schema_editor):
    InvestmentRequest = apps.get_model("alokasi", "InvestmentRequest")
    for pk in InvestmentRequest.objects.filter(tracking_pin="").values_list(
        "pk", flat=True
    ):
        InvestmentRequest.objects.filter(pk=pk).update(
            tracking_pin=secrets.token_hex(8).upper()
        )


class Migration(migrations.Migration):

    dependencies = [
        ("alokasi", "0019_investasi_loi_lengkap"),
    ]

    operations = [
        migrations.AddField(
            model_name="investmentrequest",
            name="tracking_pin",
            field=models.CharField(
                blank=True,
                default="",
                editable=False,
                help_text="Nomor + PIN ini dapat dipakai melacak status tanpa login.",
                max_length=20,
                verbose_name="PIN pelacakan",
            ),
        ),
        migrations.RunPython(fill_pins, migrations.RunPython.noop),
    ]
