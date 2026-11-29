import io

import pytest
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.http import HttpResponse, HttpResponseNotFound
from django.test import override_settings
from django.urls import path

from utils.management.commands import cek_halaman


def _boom(request):
    raise ValueError("rusak")


def _missing(request):
    return HttpResponseNotFound("tidak ada")


def _page(request):
    return HttpResponse(
        '<a href="/admin/rusak/">x</a><a href="/admin/keluar/">keluar</a>'
        '<a href="/admin/tidak-ada/">y</a>'
    )


urlpatterns = [
    path("admin/awal/", _page),
    path("admin/rusak/", _boom),
    path("admin/keluar/", _boom),
    path("admin/tidak-ada/", _missing),
]


@pytest.fixture
def superuser(db):
    return get_user_model().objects.create_superuser(
        "cek-halaman", "cek@contoh.simlahan.invalid", "Sandi-Uji-12345"
    )


@pytest.mark.django_db
def test_crawl_of_real_pages_has_no_errors(superuser):
    out = io.StringIO()
    call_command("cek_halaman", "--batas", "40", stdout=out)
    text = out.getvalue()
    assert "== cek-halaman:" in text
    assert "== (anonim):" in text
    assert "Semua halaman terbuka tanpa error." in text


@pytest.mark.django_db
@override_settings(ROOT_URLCONF=__name__)
def test_errors_and_broken_links_are_reported_and_logout_is_skipped(
    superuser, monkeypatch
):
    monkeypatch.setattr(cek_halaman, "SEEDS", ["/admin/awal/"])
    out = io.StringIO()
    with pytest.raises(CommandError, match="1 halaman error"):
        call_command("cek_halaman", "--tanpa-anonim", stdout=out)
    text = out.getvalue()
    assert "ERROR /admin/rusak/  <- /admin/awal/" in text
    assert "ValueError: rusak" in text
    assert "404   /admin/tidak-ada/  <- /admin/awal/" in text
    # Tautan keluar tidak pernah dibuka (bila dibuka, error kedua muncul).
    assert "/admin/keluar/" not in text


def test_unknown_user_is_rejected(db):
    with pytest.raises(CommandError, match="tidak ditemukan"):
        call_command("cek_halaman", "--pengguna", "tidak-ada")
