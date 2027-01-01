"""Pernyataan bukan aplikasi pemerintah + tautan sumber resmi (kebijakan toko)."""

import re
from urllib.parse import urlsplit

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from utils.official_sources import OFFICIAL_SOURCES, disclaimer_text

pytestmark = pytest.mark.django_db

# Pola yang sama dengan asetlahan/tests/test_branding.py (nama instansi terlarang).
FORBIDDEN = re.compile(r"\bbp[\s._-]*batam\b", re.IGNORECASE)

ALL_URLS = [url for _, links in OFFICIAL_SOURCES for _, url in links]


def test_sources_are_https_government_domains():
    assert ALL_URLS
    for url in ALL_URLS:
        parts = urlsplit(url)
        assert parts.scheme == "https", url
        assert parts.netloc.endswith(".go.id"), url


def test_disclaimer_names_unofficial_status(settings):
    settings.APP_NAME = "SimLahan"
    text = disclaimer_text()
    assert "bukan aplikasi resmi pemerintah" in text
    assert "tidak mewakili" in text
    assert not FORBIDDEN.search(text)


@pytest.mark.parametrize(
    "path",
    ["/portal/", "/portal/lahan/", "/portal/layanan/", "/portal/informasi/"],
)
def test_every_portal_page_shows_disclaimer_and_sources_link(client, path):
    response = client.get(path)
    assert response.status_code == 200
    body = response.content.decode()
    assert "bukan aplikasi resmi pemerintah" in body
    assert 'href="/portal/sumber-informasi/"' in body


def test_sources_page_lists_every_official_link(client):
    response = client.get("/portal/sumber-informasi/")
    assert response.status_code == 200
    body = response.content.decode()
    assert "<h1>Sumber informasi resmi</h1>" in body
    for url in ALL_URLS:
        assert f'href="{url}"' in body
    assert "Django" not in body
    assert not FORBIDDEN.search(body)


def test_regulation_pages_point_to_official_sources(client):
    from alokasi.models import InfoPage

    page = InfoPage.objects.create(
        category="regulasi",
        title="Dasar hukum uji",
        body="Isi ringkasan.",
        is_published=True,
    )
    listing = client.get("/portal/informasi/kategori/regulasi/")
    assert listing.status_code == 200
    assert 'href="/portal/sumber-informasi/"' in listing.content.decode()
    detail = client.get(f"/portal/informasi/{page.slug}/")
    assert detail.status_code == 200
    assert 'href="https://peraturan.bpk.go.id/"' in detail.content.decode()


def test_privacy_page_states_unofficial_status(client):
    body = client.get("/portal/privasi/").content.decode()
    assert "bukan aplikasi resmi pemerintah" in body
    assert "Instansi pemerintah lain" not in body


def test_mobile_workflow_carries_disclaimer_and_external_links():
    cache.clear()
    response = APIClient().get(
        "/v1/mobile/workflow/", {"path": "/portal/sumber-informasi/"}
    )
    assert response.status_code == 200
    data = response.json()
    assert any("bukan aplikasi resmi pemerintah" in p for p in data["paragraphs"])
    urls = [link["url"] for link in data["external_links"]]
    assert urls == list(dict.fromkeys(ALL_URLS))


def test_mobile_workflow_home_shows_disclaimer_on_old_apps_too():
    cache.clear()
    data = APIClient().get("/v1/mobile/workflow/", {"path": "/portal/"}).json()
    assert any("bukan aplikasi resmi pemerintah" in p for p in data["paragraphs"])
    assert any(link["path"] == "/portal/sumber-informasi/" for link in data["links"])


def test_topic_sources_point_to_listed_official_links():
    from utils.official_sources import TOPIC_SOURCES

    for _, urls in TOPIC_SOURCES:
        for url in urls:
            assert url in ALL_URLS, url


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Badan usaha wajib memiliki Nomor Induk Berusaha (NIB).", "oss.go.id"),
        ("Apa itu Uang Wajib Tahunan (UWT)?", "pp-no-18-tahun-2021"),
        ("Alokasi atas lahan tidur dapat dicabut.", "pp-no-20-tahun-2021"),
        ("Petugas meninjau kesesuaian tata ruang.", "gistaru.atrbpn.go.id"),
        ("Sertipikat hak atas tanah", "www.atrbpn.go.id"),
        ("UU 2/2012 tentang pengadaan tanah", "uu-no-2-tahun-2012"),
        ("PP 41/2021 kawasan perdagangan bebas", "pp-no-23-tahun-2026"),
    ],
)
def test_sources_for_text_finds_government_topics(text, expected):
    from utils.official_sources import sources_for_text

    urls = [url for _, url in sources_for_text(text)]
    assert any(expected in url for url in urls), urls


def test_sources_for_text_ignores_plain_text_and_excluded_links():
    from utils.official_sources import OSS, sources_for_text

    assert sources_for_text("Badan usaha, perorangan, dan instansi pemerintah.") == []
    assert sources_for_text("<b>NIB</b> wajib", exclude={OSS}) == []
    assert sources_for_text("<p>NIB&nbsp;wajib</p>") == [
        (dict((u, label) for _, ls in OFFICIAL_SOURCES for label, u in ls)[OSS], OSS)
    ]


def test_portal_page_shows_related_official_sources(client):
    from alokasi.models import InfoPage

    page = InfoPage.objects.create(
        category="faq",
        title="Apa itu NIB?",
        body="Badan usaha melampirkan Nomor Induk Berusaha pada profil.",
        is_published=True,
    )
    body = client.get(f"/portal/informasi/{page.slug}/").content.decode()
    assert "<h2>Sumber resmi terkait</h2>" in body
    assert body.count('href="https://oss.go.id/"') == 1
    # Kotak berada di dalam <main>, jadi aplikasi mobile ikut menampilkannya.
    main = body.split("<main", 1)[1].split("</main>", 1)[0]
    assert 'href="https://oss.go.id/"' in main


def test_portal_page_without_government_topics_has_no_sources_box(client):
    from alokasi.models import InfoPage

    page = InfoPage.objects.create(
        category="pengumuman",
        title="Jam layanan",
        body="Loket buka Senin sampai Jumat.",
        is_published=True,
    )
    body = client.get(f"/portal/informasi/{page.slug}/").content.decode()
    assert "Sumber resmi terkait" not in body


def test_sources_page_has_no_duplicate_related_box(client):
    body = client.get("/portal/sumber-informasi/").content.decode()
    assert "Sumber resmi terkait" not in body


def test_mobile_workflow_info_page_carries_related_sources():
    from alokasi.models import InfoPage

    page = InfoPage.objects.create(
        category="faq",
        title="Apa itu UWT?",
        body="Uang Wajib Tahunan ditagihkan setelah permohonan disetujui.",
        is_published=True,
    )
    cache.clear()
    data = (
        APIClient()
        .get("/v1/mobile/workflow/", {"path": f"/portal/informasi/{page.slug}/"})
        .json()
    )
    urls = [link["url"] for link in data["external_links"]]
    assert "https://peraturan.bpk.go.id/Details/161848/pp-no-18-tahun-2021" in urls


def test_seeded_legal_basis_article_gets_direct_links():
    import importlib

    from django.apps import apps as global_apps
    from django.db import connection

    from alokasi.models import InfoPage

    migration = importlib.import_module(
        "alokasi.migrations.0018_dasar_hukum_tautan_resmi"
    )
    page = InfoPage.objects.create(
        category="regulasi",
        slug=migration.SLUG,
        title="Dasar hukum pengelolaan dan alokasi lahan",
        body=migration.OLD_BODY,
        is_published=True,
    )
    edited = InfoPage.objects.create(
        category="regulasi",
        slug="dasar-hukum-diubah",
        title="Dasar hukum diubah petugas",
        body="Isi buatan petugas.",
        is_published=True,
    )

    class Editor:
        pass

    editor = Editor()
    editor.connection = connection
    migration.forwards(global_apps, editor)
    page.refresh_from_db()
    edited.refresh_from_db()
    assert page.body == migration.NEW_BODY
    assert "instansi pengelola lahan" not in page.body
    for url in re.findall(r"https://\S+", page.body):
        assert url in ALL_URLS, url
    assert edited.body == "Isi buatan petugas."
    migration.backwards(global_apps, editor)
    page.refresh_from_db()
    assert page.body == migration.OLD_BODY


def test_seeded_investment_article_follows_merged_pages():
    """Artikel bawaan tidak lagi menyebut peta investasi; suntingan petugas tetap."""
    import importlib

    from django.apps import apps as global_apps
    from django.db import connection

    from alokasi.models import InfoPage

    seeds = importlib.import_module("alokasi.migrations.0010_seed_investasi")
    migration = importlib.import_module(
        "alokasi.migrations.0023_artikel_minat_investasi"
    )
    title, summary, body = seeds.GUIDES[0]
    page, _created = InfoPage.objects.update_or_create(
        slug=migration.SLUG,
        defaults={
            "category": "investasi",
            "title": title,
            "summary": summary,
            "body": body,
        },
    )
    schema_editor = type("Editor", (), {"connection": connection})()

    migration.forwards(global_apps, schema_editor)
    page.refresh_from_db()
    assert page.body == migration.NEW["body"]
    assert page.summary == migration.NEW["summary"]

    InfoPage.objects.filter(pk=page.pk).update(body="Isi buatan petugas.")
    migration.forwards(global_apps, schema_editor)
    page.refresh_from_db()
    assert page.body == "Isi buatan petugas."
