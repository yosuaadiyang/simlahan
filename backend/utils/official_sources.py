"""Pernyataan status tidak resmi dan sumber informasi pemerintah yang asli.

Satu sumber untuk portal web, halaman "Sumber informasi resmi", dan payload
aplikasi mobile. Kebijakan toko aplikasi (Google Play "Klaim Menyesatkan",
App Store 5.1.1) mewajibkan aplikasi yang menampilkan informasi pemerintah
menyatakan dengan jelas bahwa ia bukan aplikasi pemerintah dan menautkan ke
sumber resminya. Perbarui daftar ini bila menambah rujukan peraturan baru.
"""

import hashlib
import re
from html import unescape

from django.conf import settings
from django.utils.html import strip_tags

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
                "Peraturan Pemerintah Nomor 20 Tahun 2021 tentang Penertiban Kawasan "
                "dan Tanah Telantar",
                "https://peraturan.bpk.go.id/Details/161850/pp-no-20-tahun-2021",
            ),
            (
                "Pencarian seluruh peraturan di JDIH BPK RI",
                "https://peraturan.bpk.go.id/",
            ),
            (
                "Database peraturan perundang-undangan (Kementerian Hukum)",
                "https://peraturan.go.id/",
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
        "Perizinan berusaha",
        (
            (
                "Sistem OSS, Nomor Induk Berusaha (NIB) dan perizinan berusaha "
                "berbasis risiko",
                "https://oss.go.id/",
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


UU_5_1960 = "https://peraturan.bpk.go.id/Details/51310/uu-no-5-tahun-1960"
UU_2_2012 = "https://peraturan.bpk.go.id/Details/39012/uu-no-2-tahun-2012"
PP_18_2021 = "https://peraturan.bpk.go.id/Details/161848/pp-no-18-tahun-2021"
PP_20_2021 = "https://peraturan.bpk.go.id/Details/161850/pp-no-20-tahun-2021"
PP_41_2021 = "https://peraturan.bpk.go.id/Details/161958/pp-no-41-tahun-2021"
PP_25_2025 = "https://peraturan.bpk.go.id/Details/319772/pp-no-25-tahun-2025"
PP_23_2026 = "https://peraturan.bpk.go.id/Details/351378/pp-no-23-tahun-2026"
ATR_BPN = "https://www.atrbpn.go.id/"
GISTARU = "https://gistaru.atrbpn.go.id/"
BHUMI = "https://bhumi.atrbpn.go.id/"
OSS = "https://oss.go.id/"

# Topik informasi pemerintah yang bisa muncul di halaman → sumber aslinya.
# Kebijakan Google Play meminta tautan sumber resmi untuk SEMUA informasi
# pemerintah yang ditampilkan, jadi setiap halaman portal menampilkan kotak
# "Sumber resmi terkait" berdasarkan topik yang disebut di halaman itu.
TOPIC_SOURCES = (
    (
        r"Undang-Undang Nomor 5 Tahun 1960|\bUU\s*(No\.?\s*)?5/1960|\bUUPA\b"
        r"|Pokok-Pokok Agraria",
        (UU_5_1960,),
    ),
    (
        r"Nomor 2 Tahun 2012|\bUU\s*(No\.?\s*)?2/2012|pengadaan tanah",
        (UU_2_2012,),
    ),
    (
        r"Nomor 18 Tahun 2021|\bPP\s*(No\.?\s*)?18/2021|hak pengelolaan|\bHPL\b"
        r"|uang wajib tahunan|\bUWT\b",
        (PP_18_2021,),
    ),
    (
        r"Nomor 41 Tahun 2021|\bPP\s*(No\.?\s*)?41/2021|perdagangan bebas",
        (PP_41_2021, PP_25_2025, PP_23_2026),
    ),
    (
        r"Nomor 20 Tahun 2021|\bPP\s*(No\.?\s*)?20/2021|tanah te(r)?lantar"
        r"|lahan tidur",
        (PP_20_2021,),
    ),
    (r"\bNIB\b|Nomor Induk Berusaha|\bOSS\b|perizinan berusaha", (OSS,)),
    (r"tata ruang|\bRTRW\b|\bRDTR\b|zonasi", (GISTARU,)),
    (
        r"serti[pf]ikat|pendaftaran tanah|hak atas tanah|\bBPN\b|pertanahan",
        (ATR_BPN, BHUMI),
    ),
)
_TOPIC_PATTERNS = tuple(
    (re.compile(pattern, re.IGNORECASE), urls) for pattern, urls in TOPIC_SOURCES
)


def _labels():
    return {url: label for _, links in OFFICIAL_SOURCES for label, url in links}


# Hasil pemindaian per isi halaman. Halaman publik yang sama dibuka banyak
# pengunjung; tanpa ini setiap request mengurai ulang seluruh HTML-nya.
_MEMO: dict = {}
_MEMO_LIMIT = 2048


def sources_for_text(text: str, exclude=()):
    """Sumber resmi (label, URL) untuk topik pemerintah yang disebut di ``text``."""
    key = (
        hashlib.blake2b((text or "").encode(), digest_size=16).digest(),
        frozenset(exclude),
    )
    found = _MEMO.get(key)
    if found is None:
        found = _scan(text, exclude)
        if len(_MEMO) >= _MEMO_LIMIT:
            _MEMO.clear()
        _MEMO[key] = found
    return list(found)


def _scan(text: str, exclude=()) -> tuple:
    labels = _labels()
    plain = unescape(strip_tags(text or ""))
    found = []
    for pattern, urls in _TOPIC_PATTERNS:
        if pattern.search(plain):
            for url in urls:
                if url not in found and url not in exclude:
                    found.append(url)
    return tuple((labels[url], url) for url in found)
