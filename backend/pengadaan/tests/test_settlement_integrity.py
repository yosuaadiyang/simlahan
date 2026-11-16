"""Catatan penyelesaian ganti kerugian tidak bisa dipalsukan atau dihapus.

- Konsinyasi hanya boleh "dititipkan" bila nilainya menutup sisa ganti
  kerugian yang dicakup (bukan sekadar > 0).
- Ganti kerugian yang lunas/dikonsinyasi atau sudah punya pembayaran tidak
  bisa dihapus, dan pembayarannya tidak bisa diubah/dihapus (API & admin).
"""

import datetime
import io
import itertools
from decimal import Decimal

import pytest
from django.contrib.admin.sites import site as admin_site
from django.contrib.auth.models import Group
from django.core.management import call_command
from rest_framework.test import APIClient

from pengadaan import enums
from pengadaan.models import AcquisitionParcel, Compensation, CompensationPayment
from utils.group_permissions import UserGroup

API = "/v1/pengadaan"
_counter = itertools.count()

pytestmark = pytest.mark.django_db

DEPOSIT = {
    "reason": "refused",
    "status": "deposited",
    "decree_number": "1/Pdt.P.Kons/2026/PN",
    "deposited_on": "2026-02-01",
}


@pytest.fixture
def client_in(db, django_user_model):
    for group in UserGroup:
        Group.objects.get_or_create(id=group.value, defaults={"name": group.name})
    call_command("set_group_model_permissions", stdout=io.StringIO())

    def _make(*group_ids):
        user = django_user_model.objects.create_user(
            username=f"integritas{next(_counter)}", password="RahasiaKuat123!"
        )
        for gid in group_ids:
            user.groups.add(Group.objects.get(id=gid))
        client = APIClient()
        client.force_authenticate(user)
        return client, user

    return _make


def _validated(parcel, party, amount):
    return Compensation.objects.create(
        parcel=parcel,
        party=party,
        amount=Decimal(amount),
        status=enums.CompensationStatus.VALIDATED,
        validated_on=datetime.date(2026, 1, 5),
    )


def test_underfunded_consignment_rejected(client_in, parcel, party):
    compensation = _validated(parcel, party, "1000000")
    client, _user = client_in(UserGroup.PERINTALAKIMIES)

    response = client.post(
        f"{API}/consignment/",
        {"parcel": parcel.id, "amount": "1", **DEPOSIT},
        format="json",
    )
    assert response.status_code == 400, response.content
    assert "amount" in response.json()
    compensation.refresh_from_db()
    assert compensation.status == enums.CompensationStatus.VALIDATED
    assert (
        AcquisitionParcel.all_objects.get(pk=parcel.pk).status
        != enums.ParcelStatus.CONSIGNED
    )

    # Nilai penuh diterima dan ganti kerugian menjadi dikonsinyasi.
    response = client.post(
        f"{API}/consignment/",
        {"parcel": parcel.id, "amount": "1000000", **DEPOSIT},
        format="json",
    )
    assert response.status_code == 201, response.content
    compensation.refresh_from_db()
    assert compensation.status == enums.CompensationStatus.CONSIGNED

    # Menurunkan nilai titipan setelahnya juga ditolak.
    response = client.patch(
        f"{API}/consignment/{response.json()['id']}/",
        {"amount": "10"},
        format="json",
    )
    assert response.status_code == 400, response.content


def test_paid_compensation_and_payments_are_immutable(client_in, parcel, party):
    compensation = _validated(parcel, party, "1000")
    biller, _ = client_in(UserGroup.LASKUTTAJA)
    executor, _ = client_in(UserGroup.PELAKSANA_PENGADAAN)

    response = biller.post(
        f"{API}/payment/",
        {
            "compensation": compensation.id,
            "paid_on": "2026-02-01",
            "amount": "1000",
            "method": "transfer",
        },
        format="json",
    )
    assert response.status_code == 201, response.content
    payment_id = response.json()["id"]
    compensation.refresh_from_db()
    assert compensation.status == enums.CompensationStatus.PAID

    response = biller.patch(
        f"{API}/payment/{payment_id}/", {"recipient_name": "Lain"}, format="json"
    )
    assert response.status_code == 400, response.content
    response = biller.patch(
        f"{API}/payment/{payment_id}/", {"note": "Koreksi catatan"}, format="json"
    )
    assert response.status_code == 200, response.content
    response = executor.delete(f"{API}/payment/{payment_id}/")
    assert response.status_code == 400, response.content
    response = executor.delete(f"{API}/compensation/{compensation.id}/")
    assert response.status_code == 400, response.content

    compensation.refresh_from_db()
    assert compensation.status == enums.CompensationStatus.PAID
    assert CompensationPayment.objects.filter(pk=payment_id).exists()
    assert CompensationPayment.objects.get(pk=payment_id).recipient_name == ""


def test_partial_payment_still_editable_but_blocks_compensation_delete(
    client_in, parcel, party
):
    compensation = _validated(parcel, party, "1000")
    payment = CompensationPayment.objects.create(
        compensation=compensation, paid_on=datetime.date(2026, 2, 1), amount=400
    )
    executor, _ = client_in(UserGroup.PELAKSANA_PENGADAAN)

    response = executor.patch(
        f"{API}/payment/{payment.id}/", {"recipient_name": "Budi"}, format="json"
    )
    assert response.status_code == 200, response.content
    response = executor.delete(f"{API}/compensation/{compensation.id}/")
    assert response.status_code == 400, response.content
    assert Compensation.objects.filter(pk=compensation.pk).exists()

    # Ganti kerugian tanpa pembayaran yang belum selesai tetap bisa dihapus.
    spare = _validated(parcel, party, "10")
    response = executor.delete(f"{API}/compensation/{spare.id}/")
    assert response.status_code == 204, response.content


def test_admin_hides_delete_and_change_of_settled_records(
    rf, monkeypatch, parcel, party
):
    compensation = _validated(parcel, party, "1000")
    payment = CompensationPayment.objects.create(
        compensation=compensation, paid_on=datetime.date(2026, 2, 1), amount=1000
    )
    compensation.refresh_from_db()
    assert compensation.status == enums.CompensationStatus.PAID

    request = rf.get("/")
    request.user = type(
        "Superuser",
        (),
        {"is_active": True, "is_staff": True, "has_perm": lambda *a, **k: True},
    )()
    compensation_admin = admin_site._registry[Compensation]
    payment_admin = admin_site._registry[CompensationPayment]
    assert not compensation_admin.has_delete_permission(request, compensation)
    readonly = payment_admin.get_readonly_fields(request, payment)
    assert {"amount", "paid_on", "recipient_name", "compensation"} <= set(readonly)
    assert "note" not in readonly
    assert not payment_admin.has_delete_permission(request, payment)

    # Aksi hapus massal juga melewati catatan penyelesaian.
    monkeypatch.setattr(compensation_admin, "message_user", lambda *a, **k: None)
    monkeypatch.setattr(payment_admin, "message_user", lambda *a, **k: None)
    payment_admin.delete_queryset(
        request, CompensationPayment.objects.filter(pk=payment.pk)
    )
    compensation_admin.delete_queryset(
        request, Compensation.objects.filter(pk=compensation.pk)
    )
    assert CompensationPayment.objects.filter(pk=payment.pk).exists()
    assert Compensation.objects.filter(pk=compensation.pk).exists()
