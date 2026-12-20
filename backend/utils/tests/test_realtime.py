"""Sinyal perubahan data real time (utils/realtime.py) dan endpoint versinya."""

import gzip

import pytest
from django.core.cache import cache
from django.db import transaction
from django.template import Context, Template
from django.test import RequestFactory
from django.urls import reverse
from rest_framework.test import APIClient

from operasi.models import ChatMessage, Korwil, OfficerTrackPoint
from utils import realtime


@pytest.fixture(autouse=True)
def _clean_cache():
    cache.clear()
    yield
    cache.clear()


def _korwil(code="A"):
    return Korwil.objects.create(code=code, name=f"Korwil {code}")


@pytest.mark.django_db
def test_version_announced_only_after_commit(django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        _korwil()
        # Belum COMMIT: layar tidak boleh memuat data yang belum terlihat.
        assert realtime.versions(["operasi.korwil"]) == {}
    assert len(callbacks) == 1
    assert "operasi.korwil" in realtime.versions(["operasi.korwil"])


@pytest.mark.django_db
def test_many_saves_in_one_transaction_write_cache_once(
    django_capture_on_commit_callbacks, monkeypatch
):
    calls = []
    monkeypatch.setattr(realtime, "bump", lambda topics: calls.append(set(topics)))
    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        for code in "ABCDE":
            _korwil(code)
        user = Korwil.objects.first()
        user.name = "Ubah"
        user.save()
    assert len(callbacks) == 1
    assert calls == [{"operasi.korwil"}]


@pytest.mark.django_db
def test_rolled_back_savepoint_does_not_lose_later_changes(
    django_capture_on_commit_callbacks,
):
    with django_capture_on_commit_callbacks(execute=True):
        try:
            with transaction.atomic():
                _korwil("A")
                raise RuntimeError
        except RuntimeError:
            pass
        # Callback dari savepoint yang dibatalkan dibuang Django; perubahan
        # berikutnya tetap harus diumumkan.
        ChatMessage.objects.create(body="Halo", sender=_user())
    versions = realtime.versions(["operasi.chatmessage", "operasi.korwil"])
    assert "operasi.chatmessage" in versions


def _user():
    from django.contrib.auth import get_user_model

    return get_user_model().objects.create_user(username="rt-user", password="x")


@pytest.mark.django_db
def test_delete_is_announced(django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        korwil = _korwil()
    cache.clear()
    with django_capture_on_commit_callbacks(execute=True):
        korwil.delete()
    assert "operasi.korwil" in realtime.versions(["operasi.korwil"])


def test_untracked_models_and_apps():
    from django.contrib.sessions.models import Session

    assert realtime.topic_for(OfficerTrackPoint) is None
    assert realtime.topic_for(Session) is None
    assert realtime.topic_for(Korwil) == "operasi.korwil"


def test_expand_selectors():
    topics = realtime.expand(
        ["operasi", "asetlahan.landasset", "tidak.ada", "sessions"]
    )
    assert "operasi.sosalert" in topics
    assert "asetlahan.landasset" in topics
    assert "operasi.officertrackpoint" not in topics
    assert not any(t.startswith("sessions.") for t in topics)
    assert len(topics) == len(set(topics))


def test_cache_failure_never_breaks_saving(monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("cache mati")

    monkeypatch.setattr(realtime.cache, "set_many", broken)
    monkeypatch.setattr(realtime.cache, "get_many", broken)
    realtime.bump({"operasi.korwil"})
    assert realtime.versions(["operasi.korwil"]) == {}


@pytest.mark.django_db
def test_endpoint_requires_login_and_returns_versions(admin_user):
    client = APIClient()
    url = reverse("v1:realtime")
    assert client.get(url, {"topik": "operasi"}).status_code in (401, 403)

    realtime.bump({"operasi.korwil"})
    client.force_authenticate(admin_user)
    response = client.get(url, {"topik": "operasi,asetlahan.landasset"})
    assert response.status_code == 200
    assert response["Cache-Control"] == "private, no-store"
    body = response.json()
    assert body["interval"] == 3
    assert body["now"] >= body["versions"]["operasi.korwil"]
    assert set(body["versions"]) == {"operasi.korwil"}


@pytest.mark.django_db
def test_session_endpoint_limits_applicants_to_portal_data(
    client, django_capture_on_commit_callbacks
):
    from alokasi.models import Applicant

    with django_capture_on_commit_callbacks(execute=True):
        _korwil()
    user = _user()
    Applicant.objects.create(user=user, name="Pemohon", pic_name="Pemohon")
    client.force_login(user)
    body = client.get(reverse("akun-realtime"), {"topik": "operasi,alokasi"}).json()
    assert "operasi.korwil" not in body["versions"]


@pytest.mark.django_db
def test_admin_changelist_gets_live_script(admin_client):
    page = admin_client.get(reverse("admin:operasi_korwil_changelist"))
    html = page.content.decode()
    assert "simlahan/live.js" in html
    assert 'data-live-topics="operasi.korwil"' in html
    # Formulir ubah/tambah tidak dimuat ulang otomatis.
    form = admin_client.get(reverse("admin:operasi_korwil_add")).content.decode()
    assert "simlahan/live.js" not in form


def test_live_script_tag_needs_topics_and_login(rf: RequestFactory):
    from django.contrib.auth.models import AnonymousUser

    template = Template("{% load simlahan_live %}{% live_script %}")
    request = rf.get("/")
    request.user = AnonymousUser()
    assert (
        template.render(Context({"request": request, "live_topics": "operasi"})) == ""
    )


@pytest.mark.django_db
def test_dynamic_responses_are_never_served_stale(admin_client):
    response = admin_client.get(reverse("akun-realtime"), {"topik": "operasi"})
    assert response["Cache-Control"] == "private, no-store"
    page = admin_client.get(reverse("operasi-summary"))
    assert "no-cache" in page["Cache-Control"] or "no-store" in page["Cache-Control"]


@pytest.mark.django_db
def test_pages_are_gzipped_when_accepted(admin_client):
    url = reverse("admin:operasi_korwil_changelist")
    plain = admin_client.get(url)
    packed = admin_client.get(url, HTTP_ACCEPT_ENCODING="gzip")
    assert packed["Content-Encoding"] == "gzip"
    assert "Accept-Encoding" in packed["Vary"]
    assert len(packed.content) < len(plain.content) / 2
    assert b"</html>" in gzip.decompress(packed.content)


def test_json_is_gzipped(rf):
    from django.http import JsonResponse

    from utils.middleware import CompressDynamicMiddleware

    middleware = CompressDynamicMiddleware(lambda request: None)
    request = rf.get("/", HTTP_ACCEPT_ENCODING="gzip, deflate, br")
    data = {"type": "FeatureCollection", "features": [{"id": i} for i in range(300)]}
    response = middleware.process_response(request, JsonResponse(data))
    assert response["Content-Encoding"] == "gzip"
    assert b'"FeatureCollection"' in gzip.decompress(response.content)


def test_compression_skips_file_downloads(rf):
    from django.http import FileResponse, HttpResponse

    from utils.middleware import CompressDynamicMiddleware

    middleware = CompressDynamicMiddleware(lambda request: None)
    request = rf.get("/", HTTP_ACCEPT_ENCODING="gzip")
    image = HttpResponse(b"x" * 5000, content_type="image/png")
    assert not middleware.process_response(request, image).has_header(
        "Content-Encoding"
    )
    import io

    stream = FileResponse(io.BytesIO(b"y" * 5000), content_type="text/plain")
    assert not middleware.process_response(request, stream).has_header(
        "Content-Encoding"
    )


@pytest.mark.django_db
def test_komando_page_carries_render_time_and_live_script(admin_client):
    before = realtime.now_ms()
    page = admin_client.get(reverse("operasi-command"))
    html = page.content.decode()
    assert "simlahan/live.js" in html
    config = page.context["komando_config"]
    assert config["realtime"]["since"] >= before


@pytest.mark.django_db
def test_service_worker_shell_includes_live_script(admin_client):
    body = admin_client.get(reverse("operasi-sw")).content.decode()
    assert "simlahan/live.js" in body
