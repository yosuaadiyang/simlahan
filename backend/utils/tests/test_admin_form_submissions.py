"""Formulir panel admin yang dikirim apa adanya tidak boleh berakhir galat 500.

Ditemukan saat audit 2026-12 dengan mengirim setiap formulir admin per peran.
"""

import pytest
from django.contrib import admin
from django.contrib.auth.models import Group, Permission
from django.forms.models import model_to_dict
from django.test import RequestFactory
from django.urls import reverse

from forms.models import Form, Section
from leasing.models import Comment, Lease, Management, Rent, Vat

pytestmark = pytest.mark.django_db


def _request(user):
    request = RequestFactory().get("/")
    request.user = user
    return request


def test_vat_add_without_start_date_is_a_form_error(admin_client):
    # Basis data tes CI bisa sudah memuat tarif PPN dari migrasi/fikstur.
    before = Vat.objects.count()
    response = admin_client.post(reverse("admin:leasing_vat_add"), {"percent": "11"})
    assert response.status_code == 200
    assert Vat.objects.count() == before
    assert response.context["adminform"].form.errors["start_date"]


@pytest.mark.parametrize(
    "url_name",
    ["admin:leasing_leaseholdtransfer_add", "admin:file_operations_filescanstatus_add"],
)
def test_import_only_models_cannot_be_added_by_hand(admin_client, url_name):
    # Semua isian hanya-baca: menyimpan formulir tambah dulu membuat galat 500.
    assert admin_client.post(reverse(url_name), {}).status_code == 403


def test_change_field_permission_implies_view_in_admin(django_user_model):
    user = django_user_model.objects.create_user(
        username="pengubah", password="RahasiaKuat123!", is_staff=True
    )
    user.user_permissions.add(
        Permission.objects.get(codename="add_comment"),
        Permission.objects.get(codename="change_comment_text"),
    )
    user = django_user_model.objects.get(pk=user.pk)
    model_admin = admin.site._registry[Comment]
    form = model_admin.get_form(_request(user), None)
    assert "text" in form.base_fields
    # Tanpa hak apa pun atas isian, isian tetap disembunyikan.
    assert "topic" not in form.base_fields


def test_models_without_field_permissions_keep_their_fields(django_user_model):
    # Tabel master tanpa izin per isian: dulu formulirnya kosong bagi
    # pengguna bukan superuser sehingga baris tanpa nama ikut tersimpan.
    user = django_user_model.objects.create_user(
        username="masterdata", password="RahasiaKuat123!", is_staff=True
    )
    user.user_permissions.add(Permission.objects.get(codename="add_management"))
    user = django_user_model.objects.get(pk=user.pk)
    form = admin.site._registry[Management].get_form(_request(user), None)
    assert "name" in form.base_fields


def test_add_without_rights_on_required_field_is_a_form_error(
    client, django_user_model
):
    user = django_user_model.objects.create_user(
        username="tanpasewa", password="RahasiaKuat123!", is_staff=True
    )
    user.user_permissions.add(
        Permission.objects.get(codename="add_comment"),
        Permission.objects.get(codename="change_comment_text"),
    )
    client.force_login(user)
    response = client.post(reverse("admin:leasing_comment_add"), {"text": "Catatan"})
    assert response.status_code == 200
    assert Comment.objects.count() == 0
    errors = response.context["adminform"].form.non_field_errors()
    assert "tidak dapat Anda isi" in errors[0]


@pytest.mark.parametrize(
    "model,field",
    [
        (Lease, "rent_info_completed_at"),
        (Lease, "invoicing_enabled_at"),
        (Lease, "application_metadata"),
        (Rent, "start_price_index_point_figure_value"),
        (Rent, "start_price_index_point_figure_year"),
    ],
)
def test_nullable_lease_fields_are_optional_in_admin(admin_user, model, field):
    form = admin.site._registry[model].get_form(_request(admin_user), None)
    assert form.base_fields[field].required is False


def test_group_with_many_permissions_can_be_saved(admin_client):
    group = Group.objects.create(name="Banyak izin")
    permissions = list(Permission.objects.values_list("pk", flat=True)[:1200])
    group.permissions.set(permissions)
    response = admin_client.post(
        reverse("admin:auth_group_change", args=[group.pk]),
        {"name": group.name, "permissions": permissions, "_save": "Simpan"},
    )
    assert response.status_code == 302
    assert group.permissions.count() == len(permissions)


def test_section_with_accented_identifier_can_be_saved(admin_user):
    form = Form.objects.create(name="Formulir uji")
    section = Section.objects.create(
        form=form, title="Keputusan", identifier="päätöksen-toimitus"
    )
    form_class = admin.site._registry[Section].get_form(_request(admin_user), section)
    data = {
        key: value
        for key, value in model_to_dict(section).items()
        if key in form_class.base_fields and value is not None
    }
    bound = form_class(data=data, instance=section)
    assert bound.is_valid(), bound.errors
