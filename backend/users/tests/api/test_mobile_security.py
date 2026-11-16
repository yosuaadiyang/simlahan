"""Regression tests for the native API hardening before public release."""

import datetime

import pytest
from django.contrib.auth.models import Permission
from django.core.cache import cache
from rest_framework.test import APIClient

from users.tests.api.test_mobile import BASE, client_for

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("target", ["/komando/masuk/", "/portal/masuk/"])
def test_browser_sign_in_pages_are_not_reachable_through_workflow(user_factory, target):
    cache.clear()
    victim = user_factory(username="korban", is_staff=True)
    victim.set_password("Benar-sekali-123!")
    victim.save()
    client = APIClient()
    # Without this guard the outer /v1/mobile/ path skipped the login throttle,
    # allowing unlimited password guesses against the browser sign-in forms.
    for attempt in range(12):
        response = client.post(
            BASE + "workflow/?path=" + target,
            {"username": "korban", "password": f"salah-{attempt}"},
            format="json",
        )
        assert response.status_code == 404
    assert client.get(BASE + "workflow/", {"path": target}).status_code == 404
    correct = client.post(
        BASE + "workflow/?path=" + target,
        {"username": "korban", "password": "Benar-sekali-123!"},
        format="json",
    )
    assert correct.status_code == 404
    assert "sessionid" not in correct.cookies


def test_sign_in_forms_and_links_are_not_offered_to_native_clients():
    page = APIClient().get(BASE + "workflow/", {"path": "/portal/"}).json()
    assert not any(form["path"].startswith("/portal/masuk/") for form in page["forms"])
    assert not any(link["path"].startswith("/portal/masuk/") for link in page["links"])


def test_choice_search_cannot_probe_password_hashes(admin_user, user_factory):
    other = user_factory(username="pengguna-lain")
    other.set_password("Rahasia-sekali-123!")
    other.save()
    client = client_for(admin_user)
    endpoint = (
        BASE + "resources/pengadaan.acquisitionproject/new/choices/assigned_users/"
    )
    leaked = client.get(endpoint, {"q": other.password[:25]})
    assert leaked.status_code == 200
    assert leaked.json()["results"] == []
    found = client.get(endpoint, {"q": "pengguna-lain"})
    assert [r["value"] for r in found.json()["results"]] == [str(other.pk)]


def test_inline_fields_follow_field_permissions(user_factory):
    from leasing.models import LeaseholdTransfer
    from leasing.models.leasehold_transfer import LeaseholdTransferParty

    transfer = LeaseholdTransfer.objects.create(
        institution_identifier="NATIVE-LHT", decision_date=datetime.date(2026, 1, 1)
    )
    LeaseholdTransferParty.objects.create(
        transfer=transfer,
        type="conveyor",
        name="Budi",
        national_identification_number="3171999999990001",
    )
    user = user_factory(is_staff=False, is_superuser=False)
    for codename in [
        "view_leaseholdtransfer",
        "view_leaseholdtransferparty",
        "view_leaseholdtransferproperty",
        "view_leaseholdtransferparty_name",
        "view_leaseholdtransferparty_type",
    ]:
        user.user_permissions.add(Permission.objects.get(codename=codename))
    response = client_for(user).get(
        BASE + f"resources/leasing.leaseholdtransfer/{transfer.pk}/"
    )
    assert response.status_code == 200
    body = response.content.decode()
    # Penelusur-style roles have no field permission for the identity number.
    assert "3171999999990001" not in body
    names = {f["name"] for f in response.json()["fields"]}
    assert "parties-0-name" in names
    assert "parties-0-national_identification_number" not in names


def test_view_only_registered_fields_are_locked(admin_user, user_factory):
    from leasing.models.invoice import InvoiceNote
    from users.mobile_api import apply_field_permissions

    user = user_factory(is_staff=False, is_superuser=False)
    user.user_permissions.add(
        Permission.objects.get(codename="view_invoicenote_notes"),
    )

    class Form:
        class _meta:
            model = InvoiceNote

        def __init__(self):
            from django import forms

            self.fields = {
                "notes": forms.CharField(),
                "billing_period_start_date": forms.DateField(),
            }

    form = apply_field_permissions(Form(), user)
    assert form.fields["notes"].disabled
    assert "billing_period_start_date" not in form.fields
    assert apply_field_permissions(Form(), admin_user).fields["notes"].disabled is False


def test_native_portal_submissions_share_browser_rate_limits(user_factory, monkeypatch):
    from alokasi.models import Applicant, Application, LandPlot

    calls = []

    def limited(request, scope, limit=10, window=60):
        calls.append((scope, limit, window))
        return True

    monkeypatch.setattr("alokasi.views._throttled", limited)
    user = user_factory(is_superuser=False)
    me = Applicant.objects.create(
        user=user, name="Pemohon", pic_name="P", phone="08111", address="Alamat"
    )
    plot = LandPlot.objects.create(
        code="NATIVE-LIMIT", name="Lahan", area_m2=100, is_published=True
    )
    application = Application.objects.create(applicant=me, plot=plot)
    client = client_for(user)
    submit = client.post(
        BASE + f"resources/portal.applications/{application.pk}/actions/submit/",
        {},
        format="json",
    )
    assert submit.status_code == 429
    investment = client.post(
        BASE + "resources/portal.investments/new/", {}, format="json"
    )
    assert investment.status_code == 429
    assert ("ajukan-permohonan", 20, 3600) in calls
    assert ("investasi-ajukan", 10, 3600) in calls


def test_unknown_paths_do_not_publish_the_url_table(settings, admin_user):
    settings.DEBUG = False
    for client, endpoint, target in [
        (APIClient(), "workflow/", "/aset/tidak-ada/"),
        (client_for(admin_user), "rpc/", "/v1/pengadaan/tidak-ada/"),
        (client_for(admin_user), "rpc/", "/v1/tidak-ada/"),
    ]:
        response = client.get(BASE + endpoint, {"path": target})
        assert response.status_code == 404
        assert "tried" not in response.json()
        assert "URLPattern" not in response.content.decode()
