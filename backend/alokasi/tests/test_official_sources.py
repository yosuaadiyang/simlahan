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
