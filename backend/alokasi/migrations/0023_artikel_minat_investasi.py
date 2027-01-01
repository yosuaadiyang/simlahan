"""Peta investasi lama sudah digabung ke Peta Kawasan dan Daftar Lahan, dan
minat investasi kini boleh diajukan tanpa akun; sesuaikan artikel bawaannya.
Artikel yang sudah diubah petugas tidak tersentuh."""

from django.db import migrations

SLUG = "siapa-yang-dapat-mengajukan-minat-investasi"
OLD = {
    "summary": "Badan usaha, perorangan, dan instansi pemerintah yang memiliki akun pemohon.",
    "body": (
        "Daftar akun pemohon di portal, aktifkan lewat surel, lalu ajukan minat dari "
        "peta investasi atau halaman lahan. Badan usaha melampirkan NIB pada profil."
    ),
}
NEW = {
    "summary": "Badan usaha, perorangan, dan instansi pemerintah; tidak harus punya akun lebih dulu.",
    "body": (
        "Klik Ajukan Letter of Intent di beranda portal atau Ajukan minat investasi di "
        "halaman lahan. Bila belum punya akun, akun dibuat dari formulir itu dan aktif "
        "lewat tautan di surel; minat Anda tetap diproses sejak terkirim. Badan usaha "
        "mengisi NIB di data perusahaan."
    ),
}


def _replace(apps, schema_editor, old, new):
    InfoPage = apps.get_model("alokasi", "InfoPage")
    alias = schema_editor.connection.alias
    InfoPage.objects.using(alias).filter(slug=SLUG, **old).update(**new)


def forwards(apps, schema_editor):
    _replace(apps, schema_editor, OLD, NEW)


def backwards(apps, schema_editor):
    _replace(apps, schema_editor, NEW, OLD)


class Migration(migrations.Migration):
    dependencies = [
        ("alokasi", "0022_application_alokasi_app_number_upper_idx_and_more")
    ]

    operations = [migrations.RunPython(forwards, backwards)]
