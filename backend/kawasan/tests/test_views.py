"""Halaman petugas (/admin/kawasan/…) dan portal (/portal/kawasan/…)."""

import json
from unittest import mock

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from alokasi import enums as alokasi_enums
from alokasi.models import InvestmentRequest
from kawasan import enums, services
from kawasan.models import (
    CompanyRegister,
    KawasanTask,
    LiveLayer,
    LotLetter,
    RequestRoute,
    RouteStep,
    Stage,
)
from utils.group_permissions import UserGroup

from .conftest import PASSWORD
from .test_services import _files, _form_data, open_for_loi, submit

PDF = b"%PDF-1.4\n%uji\n"


def staff(client, user):
    client.force_login(user)
    return client


@pytest.fixture
def investment(lot, applicant):
    return submit(applicant, [lot.plot])


# --------------------------------------------------------------------------
# Akses
# --------------------------------------------------------------------------


def test_tool_pages_for_officer_and_verifier(
    client, lot, investment, officer, verifier
):
    services.ensure_route(investment)
    pages = [
        reverse("admin:app_list", args=["kawasan"]),
        reverse("kawasan-map"),
        reverse("kawasan-board"),
        reverse("kawasan-tasks"),
        reverse("kawasan-tasks") + "?lingkup=semua&status=terlambat",
        reverse("kawasan-registers"),
        reverse("kawasan-registers-print"),
        reverse("kawasan-recap"),
        reverse("kawasan-recap-print"),
        reverse("admin:kawasan_lot_changelist"),
        reverse("admin:kawasan_lot_change", args=[lot.pk]),
        reverse("admin:alokasi_investmentrequest_change", args=[investment.pk]),
    ]
    for user in (officer, verifier):
        staff(client, user)
        for url in pages:
            assert client.get(url).status_code == 200, (user, url)
    body = client.get(
        reverse("admin:alokasi_investmentrequest_change", args=[investment.pk])
    ).content.decode()
    assert "Alur internal & kerja sama kawasan" in body


def test_other_staff_and_anonymous_blocked(client, lot, make_officer):
    asset = make_officer("aset", UserGroup.PETUGAS_ASET)
    url = reverse("kawasan-map-data")
    assert client.get(url).status_code == 302
    staff(client, asset)
    assert client.get(url).status_code == 403
    assert client.get(reverse("kawasan-board")).status_code == 403


def test_map_data_and_lot_detail(client, lot, officer, investment):
    staff(client, officer)
    data = client.get(reverse("kawasan-map-data")).json()
    feature = data["lots"]["features"][0]
    assert feature["properties"]["code"] == lot.code
    # Lot tersedia dengan satu LoI yang belum diputuskan.
    assert feature["properties"]["status"] == enums.PublicStatus.VERIFYING
    assert len(data["stages"]) == 13 and data["tracks"]["hpl"]
    detail = client.get(reverse("kawasan-lot", args=[lot.pk])).json()
    assert detail["can_stage"] and detail["envelope"]["floors"] >= 1
    assert len(detail["timeline"]) == 13


def test_lot_actions_respect_permissions(client, lot, officer, verifier):
    url = reverse("kawasan-lot-action", args=[lot.pk])
    staff(client, verifier)
    assert client.post(url, {"aksi": "tahap", "tahap": "3"}).status_code == 403
    assert client.post(url, {"aksi": "buka"}).status_code == 403
    staff(client, officer)
    body = client.post(url, {"aksi": "tahap", "tahap": "3", "catatan": "ok"}).json()
    assert body["stage_order"] == 3
    body = client.post(url, {"aksi": "cc", "langkah": "2", "catatan": "survei"}).json()
    assert body["cc"] == 2 and body["cc_note"] == "survei"
    assert client.post(url, {"aksi": "hpl", "langkah": "99"}).status_code == 400
    assert client.post(url, {"aksi": "tahap", "tahap": "x"}).status_code == 400
    assert client.post(url, {"aksi": "asal"}).status_code == 404
    assert client.post(url, {"aksi": "hitung"}).status_code == 200


def test_letter_upload_and_download(client, lot, officer, verifier):
    url = reverse("kawasan-lot-action", args=[lot.pk])
    staff(client, verifier)  # tim verifikasi boleh mencatat surat
    body = client.post(
        url,
        {
            "aksi": "surat",
            "date": "2026-10-01",
            "direction": "keluar",
            "subject": "Surat ke otoritas",
            "stage": "9",
            "file": SimpleUploadedFile("surat.pdf", PDF, "application/pdf"),
        },
    ).json()
    letter = LotLetter.objects.get()
    assert letter.stage.order == 9 and letter.created_by == verifier
    assert body["letters"][0]["file"]
    # Tanggal tahap diambil dari surat paling awal untuk tahap itu.
    stage = Stage.objects.get(order=9)
    assert services.stage_dates(lot)[stage.pk].isoformat() == "2026-10-01"
    response = client.get(reverse("kawasan-letter-file", args=[letter.pk]))
    assert response.status_code == 200
    assert b"".join(response.streaming_content) == PDF
    bad = client.post(
        url, {"aksi": "surat", "date": "2026-10-01", "direction": "masuk"}
    )
    assert bad.status_code == 400


def test_forward_without_rights_leaves_no_route(client, investment, verifier):
    """Audit OBS-03: pengguna tanpa hak teruskan tidak boleh membuat alur,
    tugas, atau notifikasi sebagai efek samping."""
    assert not RequestRoute.objects.filter(request=investment).exists()
    steps = list(RouteStep.objects.order_by("order"))
    staff(client, verifier)
    response = client.post(
        reverse("kawasan-forward", args=[investment.number]),
        {"langkah": steps[1].pk},
    )
    assert response.status_code == 403
    assert not RequestRoute.objects.filter(request=investment).exists()
    assert not KawasanTask.objects.filter(request=investment).exists()


def test_board_forward_and_accept_loi_views(client, lot, investment, officer, verifier):
    services.ensure_route(investment)
    steps = list(RouteStep.objects.order_by("order"))
    staff(client, verifier)
    response = client.post(
        reverse("kawasan-forward", args=[investment.number]),
        {"langkah": steps[1].pk, "kembali": "https://jahat.contoh/"},
    )
    assert response.status_code == 403
    staff(client, officer)
    response = client.post(
        reverse("kawasan-forward", args=[investment.number]),
        {
            "langkah": steps[1].pk,
            "catatan": "cek tata ruang",
            "kembali": "https://jahat.contoh/",
        },
    )
    assert response.status_code == 302
    assert response["Location"] == reverse("kawasan-board")  # tidak ke situs luar
    investment.route.refresh_from_db()
    assert investment.route.step == steps[1]
    url = reverse("kawasan-accept-loi", args=[investment.number])
    assert lot.code in client.get(url).content.decode()
    staff(client, verifier)
    assert client.get(url).status_code == 403
    staff(client, officer)
    assert client.post(url, {"catatan": "Selamat"}).status_code == 302
    lot.refresh_from_db()
    assert lot.investment_request == investment and lot.stage.order == 1


def test_task_add_and_status(client, lot, officer, verifier):
    staff(client, officer)
    response = client.post(
        reverse("kawasan-tasks"),
        {
            "title": "Survei batas",
            "lot": lot.pk,
            "assignee": verifier.pk,
            "due_date": "2026-01-01",
        },
    )
    assert response.status_code == 302
    task = KawasanTask.objects.get(title="Survei batas")
    assert task.is_overdue
    staff(client, verifier)
    assert "Survei batas" in client.get(reverse("kawasan-tasks")).content.decode()
    client.post(reverse("kawasan-task-status", args=[task.pk]), {"status": "selesai"})
    task.refresh_from_db()
    assert task.status == "selesai" and task.done_at is not None


def test_register_inline_update(client, lot, officer, verifier):
    register = CompanyRegister.objects.create(name="PT Uji", status="booking")
    register.lots.add(lot)
    staff(client, verifier)
    data = {"id": register.pk, "status": "loi", "catatan": "LoI masuk"}
    assert client.post(reverse("kawasan-registers"), data).status_code == 403
    staff(client, officer)
    assert client.post(reverse("kawasan-registers"), data).status_code == 302
    register.refresh_from_db()
    assert register.status == "loi" and register.note == "LoI masuk"
    assert "PT Uji" in client.get(reverse("kawasan-registers-print")).content.decode()


def test_new_requests_poll(client, lot, applicant, officer):
    staff(client, officer)
    first = client.get(reverse("kawasan-new-requests")).json()
    assert first["count"] == 0
    submit(applicant, [lot.plot])
    body = client.get(
        reverse("kawasan-new-requests"), {"sejak": "2000-01-01T00:00:00+00:00"}
    ).json()
    assert body["count"] == 1 and body["submitted"] == 1


def test_live_layer_proxy(client, officer, kawasan):
    layer = LiveLayer.objects.create(
        name="Batas", url="https://contoh.arcgis.invalid/arcgis/rest/services/x/0"
    )
    url = reverse("kawasan-live", args=[layer.pk])
    staff(client, officer)
    assert client.get(url, {"bbox": "a,b"}).status_code == 400
    assert client.get(url, {"bbox": "105,1,104,0"}).status_code == 400
    payload = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"NAMA": "Blok A", "<b>": "x"},
                "geometry": {"type": "Point", "coordinates": [104.1, 0.8]},
            }
        ],
    }
    fake = mock.Mock(status_code=200)
    fake.iter_content.return_value = [json.dumps(payload).encode()]
    with mock.patch("kawasan.views._public_host", return_value=True), mock.patch(
        "utils.safe_http.public_get", return_value=fake
    ) as get:
        layer.label_field = "NAMA"
        layer.save()
        body = client.get(url, {"bbox": "104,0.7,104.3,0.9"}).json()
        assert body["features"][0]["properties"]["title"] == "Blok A"
        assert get.call_args.kwargs["stream"] is True
        client.get(url, {"bbox": "104,0.7,104.3,0.9"})
        assert get.call_count == 1  # tersimpan di cache
    with mock.patch("kawasan.views._public_host", return_value=False):
        response = client.get(url, {"bbox": "104,0.7,104.3,0.8"})
        assert response.status_code == 502


# --------------------------------------------------------------------------
# Portal
# --------------------------------------------------------------------------


def test_public_kml_downloads(client, make_lot, zone, kawasan):
    # Tanpa "tampilkan semua lot", lot yang belum terbit tidak bisa diunduh.
    kawasan.public_show_all = False
    kawasan.save()
    shown = make_lot(zone=zone, region=zone.region)
    hidden = make_lot()
    hidden.plot.is_published = False
    hidden.plot.save()
    response = client.get(reverse("kawasan-lot-kml", args=[shown.code]))
    assert response.status_code == 200
    assert response["Content-Type"].startswith("application/vnd.google-earth.kml+xml")
    body = response.content.decode()
    assert "<Polygon>" in body and shown.code in body
    assert client.get(reverse("kawasan-lot-kml", args=[hidden.code])).status_code == 404
    response = client.get(
        reverse("kawasan-lots-kml"), {"lahan": f"{shown.code},{hidden.code}"}
    )
    assert shown.code in response.content.decode()
    assert hidden.code not in response.content.decode()
    zones = client.get(reverse("kawasan-zones-kml")).content.decode()
    assert "Zona Uji" in zones


def test_map_attachment_and_loi_draft(client, lot, applicant):
    response = client.get(reverse("kawasan-map-attachment"), {"lahan": lot.code})
    assert response.status_code == 200
    assert lot.code in response.content.decode()
    client.login(username=applicant.user.username, password=PASSWORD)
    response = client.post(
        reverse("kawasan-loi-draft"),
        {
            "perusahaan": applicant.name,
            "project_name": "Pabrik <script>",
            "plots": [lot.plot.pk],
            "signer_name": "Rina",
            "signer_position": "Direktur",
            "investment_value": "1000000",
        },
    )
    assert response.status_code == 200
    assert response["Content-Type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")
    assert client.get(reverse("kawasan-loi-draft")).status_code == 405


def test_track_request_without_account(client, lot, investment, applicant, officer):
    """Audit F-003: pelacakan tanpa login memakai PIN acak, bukan email."""
    services.accept_loi(investment, officer)
    investment.refresh_from_db()
    assert len(investment.tracking_pin) == 16
    url = reverse("kawasan-track")
    wrong = client.post(url, {"number": investment.number, "pin": "0" * 16})
    assert "tidak cocok" in wrong.content.decode()
    # Email pemohon (mudah ditebak/diketahui) tidak lagi membuka status.
    by_email = client.post(
        url, {"number": investment.number, "email": applicant.user.email}
    )
    assert investment.project_name not in by_email.content.decode()
    right = client.post(
        url,
        {"number": investment.number.lower(), "pin": investment.tracking_pin.lower()},
    )
    body = right.content.decode()
    assert investment.project_name in body and "LoI" in body


def test_track_guessing_is_throttled(client, investment):
    """Laporan pentest temuan 5: tebakan PIN dibatasi per alamat IP."""
    url = reverse("kawasan-track")
    for attempt in range(10):
        client.post(url, {"number": investment.number, "pin": f"{attempt:016X}"})
    blocked = client.post(
        url, {"number": investment.number, "pin": investment.tracking_pin}
    )
    assert blocked.status_code == 429
    assert investment.project_name not in blocked.content.decode()


def test_track_pin_shown_to_applicant(client, investment, applicant):
    client.login(username=applicant.user.username, password=PASSWORD)
    response = client.get(
        reverse("portal:investment_request", args=[investment.number])
    )
    body = response.content.decode()
    assert investment.tracking_pin and investment.tracking_pin in body
    assert reverse("kawasan-track") in body


def test_plot_page_shows_kawasan_info(client, lot):
    services.set_stage(lot, None, Stage.objects.get(order=0))
    body = client.get(reverse("portal:plot_detail", args=[lot.code])).content.decode()
    assert "Kerja sama kawasan" in body
    assert reverse("kawasan-lot-kml", args=[lot.code]) in body
    assert "google.com/maps/dir" in body


def test_portal_submission_with_loi_files(client, lot, applicant, kawasan):
    client.login(username=applicant.user.username, password=PASSWORD)
    open_for_loi([lot.plot])
    data = _form_data([lot.plot])
    data.update(_files())
    response = client.post(reverse("portal:investment_request_create"), data)
    assert response.status_code == 302, response.content.decode()[:2000]
    investment = InvestmentRequest.objects.get(applicant=applicant)
    assert investment.signed_loi and investment.signed_loi_name == "loi.pdf"
    assert investment.signer_name == "Rina"
    page = client.get(reverse("portal:investment_request", args=[investment.number]))
    assert "Progres kerja sama" in page.content.decode()
    listing = client.get(reverse("portal:investment_requests")).content.decode()
    assert investment.number in listing


def test_investment_map_json_has_kawasan_status(client, lot):
    services.set_stage(lot, None, Stage.objects.get(order=0))
    data = client.get(reverse("portal:investment_data")).json()
    props = [
        f["properties"]
        for f in data["plots"]["features"]
        if f["properties"]["code"] == lot.code
    ]
    assert props and props[0]["kawasan_status"] == enums.PublicStatus.AVAILABLE
    assert alokasi_enums.PlotStatus.AVAILABLE
