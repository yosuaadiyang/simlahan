"""Tautan langsung ke sumber resmi pada artikel bawaan "Dasar hukum".

Kebijakan Google Play "Klaim Menyesatkan" meminta setiap informasi pemerintah
disertai tautan ke sumber aslinya. Artikel bawaan hanya menyebut nama
peraturan, jadi isinya diganti dengan daftar yang menautkan ke JDIH BPK RI.
Artikel yang sudah diubah petugas tidak disentuh.
"""

from django.db import migrations

SLUG = "dasar-hukum-pengelolaan-lahan"

OLD_BODY = (
    "- Undang-Undang Nomor 5 Tahun 1960 tentang Peraturan Dasar Pokok-Pokok Agraria.\n"
    "- Peraturan Pemerintah Nomor 18 Tahun 2021 tentang Hak Pengelolaan, Hak Atas Tanah, "
    "Satuan Rumah Susun, dan Pendaftaran Tanah.\n"
    "- Peraturan Pemerintah Nomor 41 Tahun 2021 tentang Penyelenggaraan Kawasan Perdagangan "
    "Bebas dan Pelabuhan Bebas.\n"
    "- Peraturan instansi pengelola lahan tentang penyelenggaraan pengelolaan lahan yang berlaku.\n\n"
    "Petugas dapat memperbarui daftar ini dan melampirkan salinan peraturan."
)

NEW_BODY = (
    "Teks resmi setiap peraturan dapat dibaca di situs pemerintah berikut:\n\n"
    "- Undang-Undang Nomor 5 Tahun 1960 tentang Peraturan Dasar Pokok-Pokok Agraria: "
    "https://peraturan.bpk.go.id/Details/51310/uu-no-5-tahun-1960\n"
    "- Peraturan Pemerintah Nomor 18 Tahun 2021 tentang Hak Pengelolaan, Hak Atas Tanah, "
    "Satuan Rumah Susun, dan Pendaftaran Tanah: "
    "https://peraturan.bpk.go.id/Details/161848/pp-no-18-tahun-2021\n"
    "- Peraturan Pemerintah Nomor 41 Tahun 2021 tentang Penyelenggaraan Kawasan Perdagangan "
    "Bebas dan Pelabuhan Bebas: "
    "https://peraturan.bpk.go.id/Details/161958/pp-no-41-tahun-2021\n"
    "- Perubahannya, Peraturan Pemerintah Nomor 25 Tahun 2025: "
    "https://peraturan.bpk.go.id/Details/319772/pp-no-25-tahun-2025\n"
    "- Perubahan kedua, Peraturan Pemerintah Nomor 23 Tahun 2026: "
    "https://peraturan.bpk.go.id/Details/351378/pp-no-23-tahun-2026\n"
    "- Peraturan Pemerintah Nomor 20 Tahun 2021 tentang Penertiban Kawasan dan Tanah "
    "Telantar: https://peraturan.bpk.go.id/Details/161850/pp-no-20-tahun-2021\n\n"
    "Ringkasan di aplikasi ini hanya rujukan. Bila ada perbedaan, yang berlaku adalah teks "
    "peraturan di situs pemerintah di atas."
)


def forwards(apps, schema_editor):
    InfoPage = apps.get_model("alokasi", "InfoPage")
    alias = schema_editor.connection.alias
    InfoPage.objects.using(alias).filter(slug=SLUG, body=OLD_BODY).update(body=NEW_BODY)


def backwards(apps, schema_editor):
    InfoPage = apps.get_model("alokasi", "InfoPage")
    alias = schema_editor.connection.alias
    InfoPage.objects.using(alias).filter(slug=SLUG, body=NEW_BODY).update(body=OLD_BODY)


class Migration(migrations.Migration):
    dependencies = [("alokasi", "0017_allocationsettings_max_open_allocations")]

    operations = [migrations.RunPython(forwards, backwards)]
