import io

import pytest
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.test import override_settings

from utils import production_check
from utils.production_check import FAIL, INFO, WARN, _shared_cache, run_checks

READY = {
    "DEBUG": False,
    "ALLOWED_HOSTS": ["simlahan.example.go.id"],
    "EMAIL_BACKEND": "django.core.mail.backends.smtp.EmailBackend",
    "DEFAULT_FROM_EMAIL": "noreply@pemda.go.id",
    "OFFICER_UI_URL": "https://simlahan.pemda.go.id",
    "CSRF_TRUSTED_ORIGINS": ["https://simlahan.pemda.go.id"],
    "SESSION_COOKIE_SECURE": True,
    "CSRF_COOKIE_SECURE": True,
    "FLAG_FILE_SCAN": True,
    "OFFICER_OTP_REQUIRED": True,
}


@pytest.fixture(autouse=True)
def _shared_cache_in_tests(monkeypatch):
    # Tes memakai locmem (conftest); produksi memakai DB cache bersama.
    monkeypatch.setattr(production_check, "_shared_cache", lambda: [])


def messages(level):
    return [f.message for f in run_checks() if f.level == level]


@pytest.mark.django_db
def test_ready_configuration_passes(monkeypatch):
    monkeypatch.delenv("DJANGO_SUPERUSER_PASSWORD", raising=False)
    with override_settings(**READY):
        assert run_checks() == []
        out = io.StringIO()
        call_command("cek_produksi", stdout=out)
    assert "Siap dibuka untuk publik." in out.getvalue()


@pytest.mark.django_db
def test_unready_configuration_fails(monkeypatch):
    monkeypatch.delenv("DJANGO_SUPERUSER_PASSWORD", raising=False)
    settings = dict(
        READY,
        DEBUG=True,
        EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend",
        OFFICER_UI_URL="http://localhost:8080",
    )
    with override_settings(**settings):
        failed = messages(FAIL)
        with pytest.raises(CommandError):
            call_command("cek_produksi", stdout=io.StringIO())
    assert any("DEBUG" in m for m in failed)
    assert any("Surel" in m for m in failed)
    assert any("OFFICER_UI_URL" in m for m in failed)


@pytest.mark.django_db
def test_https_needs_secure_cookies_and_trusted_origin(monkeypatch):
    monkeypatch.delenv("DJANGO_SUPERUSER_PASSWORD", raising=False)
    settings = dict(READY, CSRF_TRUSTED_ORIGINS=[], SESSION_COOKIE_SECURE=False)
    with override_settings(**settings):
        failed = messages(FAIL)
    assert any("CSRF_TRUSTED_ORIGINS" in m for m in failed)
    assert any("COOKIE_SECURE" in m for m in failed)


@pytest.mark.django_db
def test_sample_accounts_and_initial_password_are_reported(monkeypatch):
    User = get_user_model()
    User.objects.create_user("contoh.uji", "contoh.uji@contoh.simlahan.invalid", "x")
    User.objects.create_user(
        "contoh.mati", "contoh.mati@contoh.simlahan.invalid", "x", is_active=False
    )
    User.objects.create_superuser("admin", "a@pemda.go.id", "Sandi-Awal-123")
    monkeypatch.setenv("DJANGO_SUPERUSER_USERNAME", "admin")
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", "Sandi-Awal-123")
    with override_settings(**READY):
        failed = messages(FAIL)
        warned = messages(WARN)
    assert failed == ["1 akun contoh masih aktif dan bisa dipakai masuk."]
    assert any("sandi awal" in m for m in warned)


@pytest.mark.django_db
def test_delete_all_samples_command_runs_on_empty_db():
    out = io.StringIO()
    call_command("hapus_data_contoh", stdout=out)
    for name in ("dokumen", "operasi", "asetlahan", "sewa", "pengadaan", "alokasi"):
        assert f"{name}_contoh_rempang --hapus" in out.getvalue()
    assert "pengguna_contoh --hapus" in out.getvalue()


@pytest.mark.django_db
def test_initial_admin_with_placeholder_password_fails(monkeypatch):
    User = get_user_model()
    User.objects.create_superuser("admin", "a@pemda.go.id", "ganti-kata-sandi-admin")
    monkeypatch.setenv("DJANGO_SUPERUSER_USERNAME", "admin")
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", "ganti-kata-sandi-admin")
    with override_settings(**READY):
        failed = messages(FAIL)
    assert any("sandi contoh dari .env.example" in m for m in failed)


@pytest.mark.django_db
def test_leftover_initial_password_is_reported_after_change(monkeypatch):
    User = get_user_model()
    User.objects.create_superuser("admin", "a@pemda.go.id", "Sandi-Baru-456")
    monkeypatch.setenv("DJANGO_SUPERUSER_USERNAME", "admin")
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", "Sandi-Awal-123")
    with override_settings(**READY):
        assert not [m for m in messages(WARN) if "sandi awal" in m]
        infos = messages(INFO)
    assert any("DJANGO_SUPERUSER_PASSWORD masih terisi" in m for m in infos)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "otp, networks, warned",
    [(False, [], True), (True, [], False), (False, ["203.0.113.0/24"], False)],
)
def test_open_admin_without_otp_is_warned(monkeypatch, otp, networks, warned):
    """Laporan pentest temuan 1: panel admin terbuka tanpa OTP."""
    monkeypatch.delenv("DJANGO_SUPERUSER_PASSWORD", raising=False)
    settings = dict(READY, OFFICER_OTP_REQUIRED=otp, ADMIN_ALLOWED_NETWORKS=networks)
    with override_settings(**settings):
        found = any("/admin/" in m for m in messages(WARN))
    assert found is warned


def test_process_local_cache_is_warned():
    locmem = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
    with override_settings(CACHES=locmem):
        warned = _shared_cache()
    assert [f.level for f in warned] == [WARN]
    assert "CACHE_URL" in warned[0].message
    shared = {
        "default": {
            "BACKEND": "django.core.cache.backends.db.DatabaseCache",
            "LOCATION": "simlahan_cache",
        }
    }
    with override_settings(CACHES=shared):
        noted = _shared_cache()
    # Tabel cache Postgres berfungsi, tetapi untuk beban tinggi disarankan Redis.
    assert [f.level for f in noted] == [INFO]
    assert "Redis" in noted[0].message
    redis = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": "redis://redis:6379/0",
        }
    }
    with override_settings(CACHES=redis):
        assert _shared_cache() == []
