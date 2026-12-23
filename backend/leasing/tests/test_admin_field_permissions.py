import pytest
from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError

from leasing.models import Lease, ServiceUnit
from pengadaan.models import Holiday


@pytest.mark.django_db
def test_lease_admin_change_page_for_view_only_field_permissions(
    client, django_user_model, lease_test_data
):
    # Petugas yang hanya boleh MELIHAT kolom (termasuk relasi balik "related_to")
    # sebelumnya mendapat 500: relasi balik dijadikan readonly oleh admin.
    user = django_user_model.objects.create_user(
        username="lihat_saja", password="x", is_staff=True
    )
    user.user_permissions.set(
        Permission.objects.filter(
            content_type__app_label="leasing",
            codename__startswith="view_lease",
        )
    )
    assert user.has_perm("leasing.view_lease_related_to")
    assert not user.has_perm("leasing.change_lease_related_to")
    client.force_login(user)
    lease = lease_test_data["lease"]
    response = client.get(f"/admin/leasing/lease/{lease.pk}/change/")
    assert response.status_code == 200
    readonly = response.context["adminform"].readonly_fields
    assert "related_to" not in readonly
    assert Lease._meta.get_field("related_to").is_relation


@pytest.mark.django_db
def test_invoice_can_be_added_in_admin(admin_client, lease_test_data):
    # Unit layanan mengikuti sewanya. Kolomnya tidak ada di formulir, sehingga
    # dulu tagihan sama sekali tidak dapat ditambah dari panel admin.
    lease = lease_test_data["lease"]
    response = admin_client.post(
        "/admin/leasing/invoice/add/",
        {
            "lease": lease.pk,
            "recipient": lease_test_data["tenantcontacts"][0].contact.pk,
            "state": "open",
            "type": "charge",
            "due_date": "2030-01-31",
            "type": "charge",
            "billed_amount": "100000",
            "total_amount": "100000",
            "rows-TOTAL_FORMS": "0",
            "rows-INITIAL_FORMS": "0",
            "payments-TOTAL_FORMS": "0",
            "payments-INITIAL_FORMS": "0",
        },
    )

    assert response.status_code == 302, response.context["adminform"].form.errors
    assert lease.invoices.get().service_unit == lease.service_unit


@pytest.mark.django_db
def test_lease_rules_are_form_errors(intended_use_factory, lease_test_data):
    lease = lease_test_data["lease"]
    other_unit = ServiceUnit.objects.exclude(pk=lease.service_unit_id).first()
    lease.intended_use = intended_use_factory(name="Lain", service_unit=other_unit)

    with pytest.raises(ValidationError, match="unit layanan sewa"):
        lease.full_clean()


def test_duplicate_message_says_already_exists():
    # Terjemahan bawaan kerangka kerjanya terbalik: "... ini tidak ada."
    message = Holiday().unique_error_message(Holiday, ("date", "name")).messages[0]
    assert message == "Hari libur dengan Tanggal dan Nama tersebut sudah ada."
