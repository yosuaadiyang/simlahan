"""Ganti sandi hanya lewat /akun/sandi/ (batas salah sandi lama + cabut token).

Halaman bawaan /admin/password_change/ tidak membatasi percobaan sandi lama,
sehingga sesi yang tertinggal terbuka bisa dipakai menebak sandi tanpa batas.
"""

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

pytestmark = pytest.mark.django_db

OLD = "Sandi-Lama-12345!"
NEW = "Sandi-Baru-98765!"


@pytest.fixture
def staff(client):
    user = get_user_model().objects.create_user(
        username="staf_sandi", password=OLD, is_staff=True, is_superuser=True
    )
    client.force_login(user)
    return user


@pytest.mark.parametrize(
    "path", ["/admin/password_change/", "/admin/password_change/done/"]
)
def test_admin_password_change_redirects_to_throttled_page(client, staff, path):
    for method in (client.get, client.post):
        response = method(
            path,
            {"old_password": OLD, "new_password1": NEW, "new_password2": NEW},
        )
        assert response.status_code == 302
        assert response["Location"] == reverse("akun-sandi")
    staff.refresh_from_db()
    assert staff.check_password(OLD)


def test_admin_header_password_link_points_to_account_page(client, staff):
    assert reverse("admin:password_change") == "/admin/password_change/"
    response = client.get(reverse("admin:password_change"))
    assert response["Location"] == reverse("akun-sandi")
