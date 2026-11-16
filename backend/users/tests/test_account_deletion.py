import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from users.mobile_api import tokens
from users.models import AccountDeletionRequest

pytestmark = pytest.mark.django_db
PASSWORD = "Sandi-yang-panjang-123!"


def _user(user_factory, **kwargs):
    user = user_factory(is_superuser=False, **kwargs)
    user.set_password(PASSWORD)
    user.save()
    return user


def test_native_request_locks_account_and_revokes_tokens(user_factory):
    cache.clear()
    user = _user(user_factory, username="hapus-saya", email="hapus@example.invalid")
    auth = tokens(user)
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION="Bearer " + auth["access"])
    wrong = client.post(
        "/v1/mobile/auth/hapus-akun/", {"password": "salah"}, format="json"
    )
    assert wrong.status_code == 400
    user.refresh_from_db()
    assert user.is_active
    done = client.post(
        "/v1/mobile/auth/hapus-akun/",
        {"password": PASSWORD, "reason": "Tidak dipakai"},
        format="json",
    )
    assert done.status_code == 200
    user.refresh_from_db()
    assert not user.is_active
    record = AccountDeletionRequest.objects.get(user=user)
    assert (record.username, record.email, record.channel, record.account_type) == (
        "hapus-saya",
        "hapus@example.invalid",
        "aplikasi",
        "petugas",
    )
    assert record.reason == "Tidak dipakai"
    # Access, refresh and a fresh login are all refused afterwards.
    assert client.get("/v1/mobile/catalog/").status_code == 401
    refresh = APIClient().post(
        "/v1/mobile/auth/refresh/", {"refresh": auth["refresh"]}, format="json"
    )
    assert refresh.status_code == 401
    login = APIClient().post(
        "/v1/mobile/auth/login/",
        {"username": "hapus-saya", "password": PASSWORD},
        format="json",
    )
    assert login.status_code == 401


def test_superuser_cannot_lock_itself(admin_user):
    admin_user.set_password(PASSWORD)
    admin_user.save()
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION="Bearer " + tokens(admin_user)["access"])
    response = client.post(
        "/v1/mobile/auth/hapus-akun/", {"password": PASSWORD}, format="json"
    )
    assert response.status_code == 400
    admin_user.refresh_from_db()
    assert admin_user.is_active
    assert not AccountDeletionRequest.objects.exists()


def test_portal_page_is_public_and_signed_in_applicant_can_request(
    client, user_factory
):
    from alokasi.models import Applicant

    cache.clear()
    page = client.get("/portal/hapus-akun/")
    assert page.status_code == 200
    assert b"Masuk portal" in page.content
    user = _user(user_factory, username="pemohon-hapus")
    Applicant.objects.create(
        user=user, name="Pemohon", pic_name="P", phone="0811", address="Alamat"
    )
    client.force_login(user)
    assert b"Kunci dan hapus akun saya" in client.get("/portal/hapus-akun/").content
    unconfirmed = client.post("/portal/hapus-akun/", {"password": PASSWORD})
    assert unconfirmed.status_code == 400
    response = client.post(
        "/portal/hapus-akun/", {"password": PASSWORD, "confirm": "on"}
    )
    assert response.status_code == 200
    assert b"Permintaan hapus akun diterima" in response.content
    user.refresh_from_db()
    assert not user.is_active
    record = AccountDeletionRequest.objects.get(user=user)
    assert (record.channel, record.account_type) == ("portal", "pemohon")
    # The browser session ended as well.
    assert b"Masuk portal" in client.get("/portal/hapus-akun/").content


def test_portal_wrong_password_is_rejected_and_budgeted(client, user_factory):
    cache.clear()
    user = _user(user_factory)
    client.force_login(user)
    for _ in range(10):
        response = client.post(
            "/portal/hapus-akun/", {"password": "salah", "confirm": "on"}
        )
        assert response.status_code == 400
    blocked = client.post(
        "/portal/hapus-akun/", {"password": PASSWORD, "confirm": "on"}
    )
    assert blocked.status_code == 429
    user.refresh_from_db()
    assert user.is_active


def test_privacy_page_is_public_and_names_the_operator(client):
    from alokasi.models import AllocationSettings

    config = AllocationSettings.load()
    config.authority_name = "Instansi Uji Privasi"
    config.save()
    response = client.get("/portal/privasi/")
    assert response.status_code == 200
    body = response.content.decode()
    assert "Instansi Uji Privasi" in body
    assert "/portal/hapus-akun/" in body
    assert "Django" not in body


def test_admin_can_mark_requests_completed(admin_client, user_factory):
    user = _user(user_factory, username="antre")
    from users.account_deletion import request_deletion

    record = request_deletion(user, channel="aplikasi")
    listing = admin_client.get("/admin/users/accountdeletionrequest/")
    assert listing.status_code == 200
    assert (
        admin_client.get(
            f"/admin/users/accountdeletionrequest/{record.pk}/change/"
        ).status_code
        == 200
    )
    admin_client.post(
        "/admin/users/accountdeletionrequest/",
        {"action": "mark_completed", "_selected_action": [record.pk]},
    )
    record.refresh_from_db()
    assert record.completed_at is not None
