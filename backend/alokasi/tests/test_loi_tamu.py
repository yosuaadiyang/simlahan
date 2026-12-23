"""Mengirim LoI tanpa akun: akun dan permintaan dibuat bersama."""

import re
from unittest import mock
from urllib.parse import urlparse

import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.urls import reverse

from alokasi.models import Applicant, InvestmentRequest

from .conftest import PASSWORD
from .test_akun_investor import (  # noqa: F401 - fikstur bersama
    clear_cache,
    industry,
    plots,
    tourism,
)
from .test_investasi import _form_data
from .test_portal import login

URL = "portal:investment_request_create"


def guest_data(plot, **overrides):
    account = {
        "applicant_type": "badan_usaha",
        "name": "PT Tamu Baru",
        "nib": "9120000000777",
        "address": "Jl. Tamu No. 1",
        "city": "Tanjungpinang",
        "pic_name": "Rina",
        "pic_position": "Direktur",
        "phone": "0812000111",
        "email": "tamu@contoh.id",
        "password1": PASSWORD,
        "password2": PASSWORD,
    }
    account.update(overrides.pop("account", {}))
    return {
        **_form_data(plots=[plot.pk], **overrides),
        **{f"akun-{key}": value for key, value in account.items()},
    }


@pytest.fixture
def plot(plots):  # noqa: F811
    return plots["ind1"]


def test_guest_form_is_public(client, plot):
    response = client.get(reverse(URL), {"lahan": plot.code})
    body = response.content.decode()
    assert response.status_code == 200
    assert 'name="akun-email"' in body and "/masuk/" in body
    assert any(o["selected"] for o in response.context["plot_options"])


def test_guest_loi_creates_account_and_request(
    client, plot, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        response = client.post(reverse(URL), guest_data(plot))
    assert response.status_code == 200, response.context["form"].errors
    investment = InvestmentRequest.objects.get()
    body = response.content.decode()
    assert investment.number in body and investment.tracking_pin in body
    applicant = investment.applicant
    assert applicant.name == "PT Tamu Baru" and not applicant.user.is_active
    assert list(investment.plots.all()) == [plot]
    # Belum masuk: akun baru aktif setelah surelnya dikonfirmasi.
    assert "_auth_user_id" not in client.session

    links = [
        found.group(0)
        for message in mail.outbox
        if message.to == ["tamu@contoh.id"]
        for found in [re.search(r"https?://\S+/portal/aktivasi/\S+/", message.body)]
        if found
    ]
    assert len(links) == 1
    client.post(urlparse(links[0]).path)
    applicant.user.refresh_from_db()
    assert applicant.user.is_active
    login(client, applicant)
    page = client.get(reverse("portal:investment_requests"))
    assert investment.number in page.content.decode()


def test_guest_errors_show_together_and_save_nothing(client, plot):
    data = guest_data(plot, project_name="", account={"password2": "beda"})
    response = client.post(reverse(URL), data)
    assert response.status_code == 200
    assert "project_name" in response.context["form"].errors
    assert "password2" in response.context["account"].errors
    assert not InvestmentRequest.objects.exists() and not Applicant.objects.exists()


def test_guest_with_registered_email_is_asked_to_sign_in(client, plot, applicant):
    data = guest_data(plot, account={"email": applicant.user.email.upper()})
    response = client.post(reverse(URL), data)
    assert "sudah terdaftar" in str(response.context["account"].errors["email"])
    assert not InvestmentRequest.objects.exists()


def test_failed_request_leaves_no_account(client, plot):
    client.raise_request_exception = False
    with mock.patch(
        "alokasi.investment_services.submit_request", side_effect=RuntimeError
    ):
        assert client.post(reverse(URL), guest_data(plot)).status_code == 500
    users = get_user_model().objects.filter(email="tamu@contoh.id")
    assert not users.exists() and not mail.outbox


def test_guest_loi_is_throttled(client, plot):
    data = guest_data(plot, account={"password2": "beda"})
    codes = [client.post(reverse(URL), data).status_code for _ in range(6)]
    assert codes == [200] * 5 + [429]


def test_staff_cannot_send_loi(client, officer):
    client.force_login(officer)
    assert client.get(reverse(URL)).status_code == 403


def test_investor_dashboard_marks_own_lots(client, applicant, plot):
    from .test_akun_investor import _submit

    applicant.is_investor = True
    applicant.save()
    investment = _submit(applicant, [plot])
    login(client, applicant)
    response = client.get(reverse("portal:dashboard"))
    assert response.status_code == 200
    assert investment.number in response.content.decode()
    assert response.context["running_requests"][0].number == investment.number
