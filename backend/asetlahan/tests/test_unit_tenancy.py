"""Laporan audit IDOR 2026-12-14, FINDING-001: data yang dibuat petugas dengan
beberapa unit layanan tersimpan tanpa unit, sehingga terlihat oleh petugas
semua unit. Data petugas unit kini selalu memakai unit layanan."""

import json

import pytest
from django.contrib.admin.sites import site
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory
from django.urls import reverse

from asetlahan import enums
from asetlahan.admin import AssetImportForm
from asetlahan.models import Document, LandAsset, MapShare, Stakeholder
from asetlahan.tests.conftest import make_user, square
from utils.group_permissions import UserGroup


@pytest.fixture
def multi_officer(seeded, units):
    """Petugas aset di dua unit: dulu tidak punya unit bawaan."""
    return make_user("dua-unit", UserGroup.PETUGAS_ASET, units=list(units))


def _form(model, user, obj=None, data=None):
    request = RequestFactory().get("/")
    request.user = user
    model_admin = site._registry[model]
    form_class = model_admin.get_form(request, obj)
    return form_class(data=data or {}, instance=obj)


def _geojson(code):
    return json.dumps(
        {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"kode": code, "nama": "Impor"},
                    "geometry": json.loads(square(121.0).geojson),
                }
            ],
        }
    ).encode()


def test_multi_unit_officer_must_choose_unit(multi_officer, units):
    form = _form(Stakeholder, multi_officer, data={"name": "Pemangku"})
    assert not form.is_valid()
    assert "terlihat oleh petugas semua unit" in str(form.errors["service_unit"])

    form = _form(
        Stakeholder,
        multi_officer,
        data={"name": "Pemangku", "service_unit": units[1].pk},
    )
    form.is_valid()
    assert "service_unit" not in form.errors
    assert form.cleaned_data["service_unit"] == units[1]


def test_multi_unit_officer_cannot_pick_foreign_unit(multi_officer, units):
    from leasing.models import ServiceUnit

    other = ServiceUnit.objects.create(name="Unit Lain")
    form = _form(
        Stakeholder, multi_officer, data={"name": "Pemangku", "service_unit": other.pk}
    )
    assert not form.is_valid()
    assert "service_unit" in form.errors


def test_single_unit_officer_gets_own_unit(officer, units):
    form = _form(Stakeholder, officer, data={"name": "Pemangku"})
    form.is_valid()
    assert "service_unit" not in form.errors
    assert form.cleaned_data["service_unit"] == units[0]


def test_unit_follows_linked_asset(multi_officer, make_asset, units):
    asset = make_asset(service_unit=units[1])
    form = _form(Document, multi_officer, data={"title": "Surat", "asset": asset.pk})
    form.is_valid()
    assert "service_unit" not in form.errors
    assert form.cleaned_data["service_unit"] == units[1]


def test_officer_cannot_turn_unit_data_into_shared_data(multi_officer, units):
    holder = Stakeholder.objects.create(name="Pemangku", service_unit=units[0])
    form = _form(
        Stakeholder,
        multi_officer,
        obj=holder,
        data={"name": "Pemangku", "service_unit": ""},
    )
    assert not form.is_valid()
    assert "service_unit" in form.errors


def test_legacy_shared_record_stays_editable(multi_officer):
    holder = Stakeholder.objects.create(name="Pemangku lama")
    form = _form(Stakeholder, multi_officer, obj=holder, data={"name": "Pemangku"})
    form.is_valid()
    assert "service_unit" not in form.errors


def test_administrator_may_still_create_shared_data(admin):
    form = _form(Stakeholder, admin, data={"name": "Pemangku bersama"})
    form.is_valid()
    assert "service_unit" not in form.errors
    assert form.cleaned_data.get("service_unit") is None


def test_map_share_keeps_creator_only_semantics(multi_officer):
    form = _form(MapShare, multi_officer, data={"title": "Bagikan"})
    form.is_valid()
    assert "service_unit" not in form.errors


def test_admin_add_view_rejects_unitless_asset(client, multi_officer, units):
    client.force_login(multi_officer)
    response = client.post(
        reverse("admin:asetlahan_stakeholder_add"), {"name": "Tanpa unit"}
    )
    assert response.status_code == 200
    assert "terlihat oleh petugas semua unit" in response.content.decode()
    assert not Stakeholder.objects.filter(name="Tanpa unit").exists()


def test_import_requires_unit_for_multi_unit_officer(multi_officer, units):
    upload = {"file": SimpleUploadedFile("a.geojson", _geojson("AST-X1"))}
    data = {"status": enums.AssetStatus.CONTROLLED}
    form = AssetImportForm(data, upload, user=multi_officer)
    assert not form.is_valid()
    assert "service_unit" in form.errors

    upload = {"file": SimpleUploadedFile("a.geojson", _geojson("AST-X1"))}
    form = AssetImportForm(
        {**data, "service_unit": units[1].pk}, upload, user=multi_officer
    )
    assert form.is_valid(), form.errors
    assert form.cleaned_data["service_unit"] == units[1]


def test_import_view_saves_chosen_unit(client, multi_officer, units):
    client.force_login(multi_officer)
    client.post(
        reverse("admin:asetlahan_landasset_import"),
        {
            "file": SimpleUploadedFile("a.geojson", _geojson("AST-X2")),
            "status": enums.AssetStatus.CONTROLLED,
            "service_unit": units[1].pk,
        },
    )
    assert LandAsset.objects.get(code="AST-X2").service_unit == units[1]


def test_import_single_unit_officer_defaults_to_own_unit(officer, units):
    upload = {"file": SimpleUploadedFile("a.geojson", _geojson("AST-X3"))}
    form = AssetImportForm(
        {"status": enums.AssetStatus.CONTROLLED}, upload, user=officer
    )
    assert form.is_valid(), form.errors
    assert form.cleaned_data["service_unit"] == units[0]
