"""Regresi untuk perbaikan kapasitas (Desember 2026): kueri tidak tumbuh
mengikuti jumlah baris, pengaturan dibaca sekali per request, dan cache
bersama ikut diperiksa readiness."""

import pytest
from django.contrib.auth.models import AnonymousUser
from django.db import connection
from django.http import HttpResponse
from django.test import RequestFactory
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from alokasi.models import AllocationSettings
from users.mobile_api import tokens
from utils import realtime, singletons
from utils.admin_links import current_request
from utils.official_sources import sources_for_text

BASE = "/v1/mobile/"


def _mobile(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION="Bearer " + tokens(user)["access"])
    return client


def _letter_types(count, start=0):
    from persuratan.models import LetterCategory, LetterType

    for i in range(start, start + count):
        category = LetterCategory.objects.create(code=f"K{i}", name=f"Kategori {i}")
        LetterType.objects.create(category=category, code=f"J{i}", name=f"Jenis {i}")


@pytest.mark.django_db
def test_mobile_list_queries_do_not_grow_with_rows(admin_user):
    client = _mobile(admin_user)
    endpoint = BASE + "resources/persuratan.lettertype/"
    _letter_types(2)
    client.get(endpoint)
    with CaptureQueriesContext(connection) as few:
        assert client.get(endpoint).status_code == 200
    _letter_types(12, start=2)
    with CaptureQueriesContext(connection) as many:
        response = client.get(endpoint)
    assert response.status_code == 200
    assert len(response.json()["results"]) >= 14
    # Sebelumnya satu kueri kategori per baris (N+1).
    assert len(many.captured_queries) == len(few.captured_queries)


@pytest.mark.django_db
def test_settings_are_read_once_per_request_and_refreshed_after_save():
    request = RequestFactory().get("/")
    token = current_request.set(request)
    try:
        AllocationSettings.load()
        with CaptureQueriesContext(connection) as ctx:
            first = AllocationSettings.load()
            second = AllocationSettings.load()
        assert first is second
        assert len(ctx.captured_queries) == 0
        first.authority_name = "Nama baru"
        first.save()
        with CaptureQueriesContext(connection) as ctx:
            fresh = AllocationSettings.load()
        assert len(ctx.captured_queries) == 1
        assert fresh.authority_name == "Nama baru"
    finally:
        current_request.reset(token)


@pytest.mark.django_db
def test_settings_outside_a_request_always_read_the_database():
    AllocationSettings.load()
    with CaptureQueriesContext(connection) as ctx:
        AllocationSettings.load()
        AllocationSettings.load()
    assert len(ctx.captured_queries) == 2
    assert not hasattr(RequestFactory().get("/"), singletons.ATTR)


def test_official_source_scan_is_remembered_per_content():
    html = "<p>Sertipikat hak atas tanah diterbitkan oleh pertanahan.</p>"
    first = sources_for_text(html)
    assert first
    assert sources_for_text(html) == first
    # Tautan yang sudah ada di halaman tetap dikecualikan.
    assert sources_for_text(html, exclude={first[0][1]}) != first


@pytest.mark.django_db
def test_held_plots_are_cached_until_kawasan_data_changes(monkeypatch):
    from kawasan import services

    calls = []
    original = services._compute_held_plots

    def counting(config):
        calls.append(1)
        return original(config)

    monkeypatch.setattr(services, "_compute_held_plots", counting)
    services.held_plots()
    services.held_plots()
    assert len(calls) == 1
    realtime.bump({"kawasan.lot"})
    services.held_plots()
    assert len(calls) == 2


@pytest.mark.django_db
def test_readiness_checks_the_shared_cache(client, monkeypatch):
    assert client.get("/readiness").json() == {"status": "ready"}
    from django.core.cache import cache

    def broken(*args, **kwargs):
        raise ConnectionError("cache mati")

    monkeypatch.setattr(cache, "set", broken)
    response = client.get("/readiness")
    assert response.status_code == 503
    assert "cache" in response.json()["status"]


@pytest.mark.django_db
def test_map_attachment_pdf_is_rate_limited_for_the_app(monkeypatch):
    from kawasan import public_views

    monkeypatch.setattr(public_views, "is_native", lambda request: True)
    monkeypatch.setattr(
        public_views,
        "_map_attachment_pdf",
        lambda plots, area, context: HttpResponse(b"%PDF"),
    )
    factory = RequestFactory()
    statuses = []
    for _ in range(31):
        request = factory.get("/portal/kawasan/lampiran-peta/", REMOTE_ADDR="10.9.9.9")
        request.user = AnonymousUser()
        statuses.append(public_views.map_attachment(request).status_code)
    assert statuses[:30] == [200] * 30
    assert statuses[30] == 429
