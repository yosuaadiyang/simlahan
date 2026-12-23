"""Ruang kerja kawasan (/admin/kawasan/peta/): data panel, dialog, dan impor."""

import json

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from alokasi.models import LandPlot
from asetlahan.models import MapOverlay
from kawasan import enums, impor_lot, services
from kawasan.models import KawasanTask, Lot, Region, Stage, Zone
from utils.group_permissions import UserGroup

from .test_services import submit

JSON = {"HTTP_ACCEPT": "application/json"}


@pytest.fixture
def investment(lot, applicant):  # noqa: F811
    investment = submit(applicant, [lot.plot])
    services.ensure_route(investment)
    return investment


@pytest.fixture
def boss(client, django_user_model):
    user = django_user_model.objects.create_superuser("bos", password="x")
    client.force_login(user)
    return user


def ring(x, y=0.8, size=0.01):
    return [[x, y], [x + size, y], [x + size, y + size], [x, y + size], [x, y]]


def geojson(*features):
    body = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": props,
                "geometry": {"type": "Polygon", "coordinates": [ring(x)]},
            }
            for x, props in features
        ],
    }
    return SimpleUploadedFile("uji.geojson", json.dumps(body).encode())


def upload(client, target, file, **extra):
    return client.post(
        reverse("kawasan-import"), {"tujuan": target, "berkas": file, **extra}
    )


# --------------------------------------------------------------------------
# Akses
# --------------------------------------------------------------------------


def test_workspace_is_for_kawasan_staff_only(client, lot, investment, make_officer):
    urls = [
        reverse("kawasan-map"),
        reverse("kawasan-work"),
        reverse("kawasan-recap-data"),
        reverse("kawasan-request", args=[investment.number]),
        reverse("kawasan-lot-edit", args=[lot.pk]),
        reverse("kawasan-task-create"),
    ]
    for url in urls:
        assert client.get(url).status_code == 302, url
    client.force_login(make_officer("aset", UserGroup.PETUGAS_ASET))
    for url in urls:
        assert client.get(url).status_code == 403, url


def test_verifier_reads_but_cannot_change_lots_or_import(
    client, lot, verifier  # noqa: F811
):
    client.force_login(verifier)
    assert client.get(reverse("kawasan-work")).status_code == 200
    assert client.get(reverse("kawasan-lot-edit", args=[lot.pk])).status_code == 403
    for target in ("lot", "batas"):
        response = upload(client, target, geojson((104.2, {"Name": "KR 7.1.1"})))
        assert response.status_code == 403, target


# --------------------------------------------------------------------------
# Panel
# --------------------------------------------------------------------------


def test_work_data_lists_requests_tasks_and_steps(client, investment, lot, officer):
    client.force_login(officer)
    data = client.get(reverse("kawasan-work")).json()
    (row,) = data["requests"]
    assert row["number"] == investment.number
    assert row["lots"] == [lot.pk] and row["plots"] == [lot.code]
    assert row["can_accept"] and row["can_forward"]
    assert len(data["steps"]) == len(services.active_steps())
    assert any(task["request"] == investment.number for task in data["tasks"])
    assert {status["key"] for status in data["register_statuses"]}


def test_request_detail_hides_nothing_from_officer(client, investment, lot, officer):
    client.force_login(officer)
    url = reverse("kawasan-request", args=[investment.number])
    data = client.get(url).json()
    assert data["contact"]["email"] == investment.applicant.user.email
    assert data["contact"]["active"] is True
    assert data["plot_rows"][0]["lot_id"] == lot.pk
    assert [step["current"] for step in data["path"]].count(True) == 1
    assert client.get(
        reverse("kawasan-request", args=["INV-2000-99999"])
    ).status_code == (404)


def test_request_detail_flags_account_not_yet_activated(client, investment, officer):
    user = investment.applicant.user
    user.is_active = False
    user.save()
    client.force_login(officer)
    url = reverse("kawasan-request", args=[investment.number])
    assert client.get(url).json()["contact"]["active"] is False


def test_recap_data_filters_by_region(client, make_lot, region, officer):
    make_lot(region=region)
    make_lot()
    client.force_login(officer)
    url = reverse("kawasan-recap-data")
    assert client.get(url).json()["total"]["lots"] == 2
    data = client.get(url, {"wilayah": region.pk}).json()
    assert data["total"]["lots"] == 1
    assert data["print_url"].endswith(f"?wilayah={region.pk}")
    assert client.get(url, {"wilayah": "x"}).json()["total"]["lots"] == 2


def test_board_actions_answer_json_to_the_workspace(client, investment, lot, officer):
    client.force_login(officer)
    forward = reverse("kawasan-forward", args=[investment.number])
    step = services.active_steps()[1]
    response = client.post(forward, {"langkah": step.pk, "catatan": "Lanjut"}, **JSON)
    assert response.status_code == 200 and response.json()["message"]
    accept = reverse("kawasan-accept-loi", args=[investment.number])
    response = client.post(accept, {"catatan": ""}, **JSON)
    assert response.status_code == 200 and response.json()["message"]
    response = client.post(accept, {"catatan": ""}, **JSON)
    assert response.status_code == 400 and response.json()["error"]
    lot.refresh_from_db()
    assert lot.stage.order == 1


def test_staff_can_print_unopened_lots_but_public_cannot(client, kawasan, lot, officer):
    lot.plot.is_published = False
    lot.plot.save()
    kawasan.public_show_all = False
    kawasan.save()
    url = reverse("kawasan-map-attachment")
    assert not client.get(url, {"lahan": lot.code}).context["plots"]
    client.force_login(officer)
    assert client.get(url, {"lahan": lot.code}).context["plots"] == [lot.plot]


# --------------------------------------------------------------------------
# Dialog ubah lot & tugas
# --------------------------------------------------------------------------


def test_lot_edit_dialog(client, lot, zone, officer):
    client.force_login(officer)
    url = reverse("kawasan-lot-edit", args=[lot.pk])
    page = client.get(url).json()
    assert page["title"] == lot.code and "<" in page["html"]
    form = {
        name: value
        for name, value in _initial(url, client).items()
        if value not in (None, "")
    }
    response = client.post(
        url, {**form, "zone": zone.pk, "sublot": "12-B", "workforce": "40"}, **JSON
    )
    assert response.status_code == 200, response.content
    lot.refresh_from_db()
    assert lot.sublot == "12-B" and lot.workforce == 40
    # Wilayah ikut zona yang dipilih.
    assert lot.zone == zone and lot.region == zone.region
    response = client.post(url, {**form, "workforce": "banyak"}, **JSON)
    assert response.status_code == 400
    assert response.json()["error"] and "html" in response.json()


def _initial(url, client):
    from kawasan.forms import LotEditForm

    lot = Lot.objects.get(pk=url.rstrip("/").split("/")[-2])
    form = LotEditForm(instance=lot)
    return {name: form[name].value() for name in form.fields}


def test_task_dialog(client, lot, officer):
    client.force_login(officer)
    url = reverse("kawasan-task-create")
    assert "html" in client.get(url, {"lot": lot.pk}).json()
    assert client.post(url, {"title": ""}, **JSON).status_code == 400
    response = client.post(url, {"title": "Cek lapangan", "lot": lot.pk}, **JSON)
    assert response.status_code == 200, response.content
    task = KawasanTask.objects.get(pk=response.json()["id"])
    assert task.created_by == officer and task.lot == lot


# --------------------------------------------------------------------------
# Impor
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "value,expected",
    [
        ("KR 1.5.9", (1, 5, "9")),
        ("KR-1.05.09a", (1, 5, "09A")),
        ("2.10.3", (2, 10, "3")),
        ("Industri", None),
        ("1.5", None),
        ("", None),
    ],
)
def test_parse_code(value, expected):
    assert impor_lot.parse_code(value) == expected


def test_import_lots_preview_then_apply(client, kawasan, boss):
    features = (
        (104.20, {"Name": "KR 7.1.1", "Peruntukan": "Industri"}),
        (104.22, {"Name": "KR 7.2.1", "Peruntukan": "Komersial"}),
    )
    response = upload(client, "lot", geojson(*features), coba="1")
    assert response.status_code == 200, response.content
    preview = response.json()["preview"]
    assert preview["created"] == 2 and preview["updated"] == 0
    assert not Lot.objects.exists() and not Region.objects.exists()

    response = upload(client, "lot", geojson(*features))
    assert response.json()["result"]["created"] == 2
    lot = Lot.objects.get(plot__code="KR-7.1.1")
    assert lot.region.code == "W7" and lot.zone.code == "7.01"
    assert not lot.plot.is_published

    # Bidang sama dengan kode baru: lot lama diperbarui, bukan digandakan.
    renamed = geojson((104.20, {"Name": "KR 7.1.5", "Peruntukan": "Industri"}))
    assert upload(client, "lot", renamed).json()["result"]["updated"] == 1
    lot.plot.refresh_from_db()
    assert lot.plot.code == "KR-7.1.5" and Lot.objects.count() == 2


def test_import_areas_and_unknown_region(client, kawasan, boss):
    zone = geojson((104.2, {"Kode": "9.01", "Nama": "Zona Baru", "Wilayah": "W9"}))
    response = upload(client, "batas", zone, jenis_batas="zona")
    assert response.status_code == 400
    assert "Wilayah untuk zona Zona Baru tidak dikenali" in response.json()["error"]
    assert not Zone.objects.exists()

    region = geojson((104.2, {"Kode": "W9", "Nama": "Wilayah 9"}))
    response = upload(client, "batas", region, jenis_batas="wilayah", coba="1")
    assert response.json()["preview"]["created"] == 1
    assert not Region.objects.exists()
    region.seek(0)
    assert upload(client, "batas", region, jenis_batas="wilayah").status_code == 200
    zone.seek(0)
    assert upload(client, "batas", zone, jenis_batas="zona").status_code == 200
    assert Zone.objects.get().region == Region.objects.get(code="W9")
    zone.seek(0)
    response = upload(client, "batas", zone, jenis_batas="lain")
    assert response.status_code == 400


def test_import_layer_and_delete(client, kawasan, boss):
    response = upload(
        client, "lapisan", geojson((104.2, {"Name": "A"})), name="Hutan uji"
    )
    assert response.status_code == 200, response.content
    overlay = MapOverlay.objects.get(name="Hutan uji")
    assert overlay.features.count() == 1
    other = MapOverlay.objects.create(name="Resmi", source="KMZ Rempang: x")
    url = reverse("kawasan-layer-delete", args=[other.pk])
    assert client.post(url).status_code == 404
    url = reverse("kawasan-layer-delete", args=[overlay.pk])
    assert client.get(url).status_code == 405
    assert client.post(url).status_code == 200
    assert list(MapOverlay.objects.all()) == [other]


@pytest.mark.parametrize(
    "target,file",
    [
        ("", None),
        ("lot", None),
        ("lot", SimpleUploadedFile("x.kml", b"bukan kml")),
        ("lapisan", SimpleUploadedFile("x.txt", b"halo")),
        ("batas", SimpleUploadedFile("x.geojson", b"{}")),
    ],
)
def test_import_errors_are_explained(client, kawasan, boss, target, file):
    data = {"tujuan": target}
    if file:
        file.seek(0)
        data["berkas"] = file
    response = client.post(reverse("kawasan-import"), data)
    assert response.status_code == 400 and response.json()["error"]
    assert not LandPlot.objects.exists()


def test_stage_change_uses_defined_stages(lot, officer, kawasan):
    assert Stage.objects.count() == 13
    assert set(enums.PUBLIC_STATUS_COLORS) == set(enums.PublicStatus.values)
