"""Pernyataan status tidak resmi dan sumber informasi pemerintah yang asli.

Satu sumber untuk portal web, halaman "Sumber informasi resmi", dan payload
aplikasi mobile. Kebijakan toko aplikasi (Google Play "Klaim Menyesatkan",
App Store 5.1.1) mewajibkan aplikasi yang menampilkan informasi pemerintah
menyatakan dengan jelas bahwa ia bukan aplikasi pemerintah dan menautkan ke
sumber resminya. Perbarui daftar ini bila menambah rujukan peraturan baru.
"""

from django.conf import settings

SOURCES_PATH = "/portal/sumber-informasi/"

# (judul kelompok, [(judul, URL resmi), ...])
OFFICIAL_SOURCES = (
    (
        "Peraturan perundang-undangan (JDIH BPK RI)",
        (
            (
                "Undang-Undang Nomor 5 Tahun 1960 tentang Peraturan Dasar "
                "Pokok-Pokok Agraria",
                "https://peraturan.bpk.go.id/Details/51310/uu-no-5-tahun-1960",
            ),
            (
                "Undang-Undang Nomor 2 Tahun 2012 tentang Pengadaan Tanah bagi "
                "Pembangunan untuk Kepentingan Umum",
                "https://peraturan.bpk.go.id/Details/39012/uu-no-2-tahun-2012",
            ),
            (
                "Peraturan Pemerintah Nomor 18 Tahun 2021 tentang Hak Pengelolaan, "
                "Hak Atas Tanah, Satuan Rumah Susun, dan Pendaftaran Tanah",
                "https://peraturan.bpk.go.id/Details/161848/pp-no-18-tahun-2021",
            ),
            (
                "Peraturan Pemerintah Nomor 41 Tahun 2021 tentang Penyelenggaraan "
                "Kawasan Perdagangan Bebas dan Pelabuhan Bebas",
                "https://peraturan.bpk.go.id/Details/161958/pp-no-41-tahun-2021",
            ),
            (
                "Peraturan Pemerintah Nomor 25 Tahun 2025 (perubahan atas PP 41/2021)",
                "https://peraturan.bpk.go.id/Details/319772/pp-no-25-tahun-2025",
            ),
            (
                "Peraturan Pemerintah Nomor 23 Tahun 2026 (perubahan kedua atas "
                "PP 41/2021)",
                "https://peraturan.bpk.go.id/Details/351378/pp-no-23-tahun-2026",
            ),
            (
                "Pencarian seluruh peraturan di JDIH BPK RI",
                "https://peraturan.bpk.go.id/",
            ),
        ),
    ),
    (
        "Pertanahan dan tata ruang",
        (
            (
                "Kementerian Agraria dan Tata Ruang/Badan Pertanahan Nasional",
                "https://www.atrbpn.go.id/",
            ),
            (
                "GISTARU, peta rencana tata ruang (Kementerian ATR/BPN)",
                "https://gistaru.atrbpn.go.id/",
            ),
            (
                "BHUMI, peta informasi pertanahan (Kementerian ATR/BPN)",
                "https://bhumi.atrbpn.go.id/",
            ),
        ),
    ),
    (
        "Pemerintah daerah",
        (("Pemerintah Kota Batam", "https://batam.go.id/"),),
    ),
)


def disclaimer_text() -> str:
    app = settings.APP_NAME
    return (
        f"{app} dikelola oleh pihak swasta dan bukan aplikasi resmi pemerintah. "
        f"{app} tidak mewakili, tidak berafiliasi dengan, dan tidak disahkan oleh "
        "instansi pemerintah mana pun. Informasi peraturan dan tata ruang di sini "
        "hanya rujukan; selalu periksa sumber resminya."
    )


def official_sources():
    return [
        {
            "title": title,
            "links": [{"label": label, "url": url} for label, url in links],
        }
        for title, links in OFFICIAL_SOURCES
    ]


def context(request):
    return {
        "official_disclaimer": disclaimer_text(),
        "official_sources_path": SOURCES_PATH,
    }
