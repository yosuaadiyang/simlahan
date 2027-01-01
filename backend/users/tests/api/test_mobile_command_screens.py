"""Command center answers as native blocks, and the menu that leads to them."""

import io
import json
import os
from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.urls import reverse
from rest_framework.test import APIClient

from users import mobile_results
from users.mobile_api import tokens

BASE = "/v1/mobile/"
BLOCKS = {
    "actions",
    "bars",
    "bullets",
    "chart",
    "disclosure",
    "facts",
    "image",
    "links",
    "list",
    "map",
    "notice",
    "section",
    "stats",
    "steps",
    "text",
}

pytestmark = pytest.mark.django_db


@pytest.fixture
def sample(db):
    call_command("operasi_contoh_rempang", stdout=io.StringIO())


def client_for(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION="Bearer " + tokens(user)["access"])
    return client


def read(client, path, **params):
    return client.get(BASE + "rpc/", {"path": path, "blok": "1", **params})


def every(blocks):
    for block in blocks:
        yield block
        yield from every(block.get("blocks", []))


def entries(blocks):
    return [row for b in every(blocks) if b["type"] == "list" for row in b["items"]]


def test_every_read_has_its_own_layout(admin_user, user_factory, sample, monkeypatch):
    from operasi.models import DailyReport

    DailyReport.objects.create(
        author=user_factory(), recipient=admin_user, content="Patroli selesai."
    )

    def unplanned(data, depth=0):
        raise AssertionError(f"Tanpa tata letak: {sorted(data)}")

    monkeypatch.setattr(mobile_results, "generic", unplanned)
    client = client_for(admin_user)
    config = client.get(BASE + "command/").json()
    opened = set()
    for entry in config["reads"]:
        if "Excel" in entry["key"] or entry["key"] == "badges":
            continue
        answer = read(client, entry["path"])
        assert answer.status_code == 200, entry["label"]
        assert set(answer.json()) == {"blocks"}, entry["label"]
        blocks = answer.json()["blocks"]
        assert blocks, entry["label"]
        assert {block["type"] for block in every(blocks)} <= BLOCKS
        for row in entries(blocks):
            assert row["title"], entry["label"]
            route = row.get("read", "").rstrip("0123456789/")
            if route and route not in opened:
                opened.add(route)
                page = read(client, row["read"]).json()["blocks"]
                assert {"facts", "stats"} & {block["type"] for block in page}
                # The screen's title is the row's title, so the page never repeats it.
                assert row["title"] not in [entry["title"] for entry in entries(page)]
    assert len(opened) >= 5  # Task, resident, Korwil, test point, daily report.


def test_older_apps_keep_the_plain_answer(admin_user, sample):
    client = client_for(admin_user)
    answer = client.get(BASE + "rpc/", {"path": reverse("operasi-tasks")}).json()
    assert "blocks" not in answer
    assert answer["results"][0]["number"]


def test_menu_offers_every_form_and_read_once(admin_user):
    config = client_for(admin_user).get(BASE + "command/").json()
    menu = config["menu"]
    items = [item for group in menu["groups"] for item in group["items"]]
    forms = [item["form"] for item in items if "form" in item]
    forms += [title for item in items for title in item.get("add", [])]
    reads = [item["read"] for item in items if "read" in item]
    reads += [more["read"] for item in items for more in item.get("more", [])]
    assert len(forms) == len(set(forms))
    assert len(reads) == len(set(reads))
    assert {f["title"] for f in config["forms"]} - set(forms) == {"Kirim SOS"}
    # Counts are badges, and leave is part of the approvals.
    missing = {r["key"] for r in config["reads"]} - set(reads)
    assert missing == {"badges", "leaveRequests"}
    assert menu["today"] == {"text": "Belum absen hari ini", "form": "Absen masuk"}
    assert menu["map"]["layers"][0]["visible"] is True
    assert {row["label"] for row in config["maps"]} >= {"SOS", "Foto 360°"}


def test_overlap_asks_for_both_layers(admin_user, sample):
    client = client_for(admin_user)
    config = client.get(BASE + "command/").json()
    entry = next(r for r in config["reads"] if r["key"] == "overlap")
    from asetlahan.models import MapOverlay

    if not MapOverlay.objects.filter(show_in_command=True).exists():
        assert "form" not in entry
        return
    first, second = entry["form"]["fields"]
    assert (first["name"], second["name"]) == ("a", "b")
    answer = read(client, entry["path"], a=first["value"], b=second["value"])
    assert answer.json()["blocks"][0]["type"] == "stats"


def test_saved_forms_answer_with_one_sentence(admin_user):
    client = client_for(admin_user)
    path = BASE + "rpc/?blok=1&path="
    ticket = client.post(
        path + reverse("operasi-tickets"),
        {"judul": "Tombol macet", "deskripsi": "Tidak bisa.", "kategori": "bug"},
        format="json",
    )
    assert ticket.status_code == 201, ticket.content
    assert ticket.json() == {"detail": "Tiket terkirim."}
    page = read(client, reverse("operasi-tickets")).json()["blocks"]
    row = next(r for r in entries(page) if r["title"] == "Tombol macet")
    action = row["actions"][0]
    assert action["label"] == "Tanggapi tiket"
    done = client.post(
        path + action["command"]["path"],
        {"status": "selesai", "catatan": "Sudah diperbaiki."},
        format="json",
    )
    assert done.json() == {"detail": "Perubahan tersimpan."}
    wrong = client.post(
        path + action["command"]["path"], {"status": "x"}, format="json"
    )
    assert wrong.status_code == 400
    assert "errors" in wrong.json()


def test_task_page_offers_the_next_step_and_progress(admin_user):
    from asetlahan.models import Task

    task = Task.objects.create(
        title="Cek patok", assignee=admin_user, created_by=admin_user
    )
    client = client_for(admin_user)
    path = reverse("operasi-task", args=[task.pk])
    blocks = read(client, path).json()["blocks"]
    actions = next(b for b in blocks if b["type"] == "actions")["items"]
    labels = [action["label"] for action in actions]
    assert labels[0] == "Mulai kerjakan" and actions[0]["style"] == "primary"
    assert "Perbarui progres" in labels
    assert actions[-1]["open"]["key"] == "asetlahan.task"
    progress = next(a for a in actions if a["label"] == "Perbarui progres")
    client.post(
        BASE + "rpc/?blok=1&path=" + progress["command"]["path"],
        {"progress": "60"},
        format="json",
    )
    task.refresh_from_db()
    assert task.progress == 60


def test_verification_is_offered_only_to_who_may(admin_user, user_factory):
    from django.contrib.auth.models import Permission

    from operasi.models import Activity

    activity = Activity.objects.create(title="Patroli", reported_by=admin_user)
    client = client_for(admin_user)
    path = reverse("operasi-activities")
    row = next(
        r
        for r in entries(read(client, path).json()["blocks"])
        if r["title"] == "Patroli"
    )
    verify = next(a for a in row["actions"] if a["label"] == "Verifikasi kegiatan")
    form = verify["command"]
    values = {field["name"]: field["value"] for field in form["fields"]}
    client.post(BASE + "rpc/?blok=1&path=" + form["path"], values, format="json")
    activity.refresh_from_db()
    assert activity.verified and activity.verified_by == admin_user
    officer = user_factory(username="lapangan-blok", is_staff=True)
    officer.user_permissions.set(
        Permission.objects.filter(
            codename__in=["view_korwil", "view_activity", "change_activity"]
        )
    )
    Activity.objects.create(title="Kunjungan", reported_by=officer)
    rows = entries(read(client_for(officer), path).json()["blocks"])
    assert [row["title"] for row in rows] == ["Kunjungan"]
    assert "actions" not in rows[0]


def test_test_point_import_can_be_applied(admin_user):
    from operasi.models import GeotechPoint

    sheet = "Kode,Latitude,Longitude,Progres\nGI-UJI-1,0.87,104.15,40\n"

    def upload():
        return SimpleUploadedFile("titik.csv", sheet.encode(), content_type="text/csv")

    client = client_for(admin_user)
    path = BASE + "rpc/?blok=1&path=" + reverse("operasi-geotech-import")
    preview = client.post(
        path, {"berkas": upload(), "mode": "lengkap"}, format="multipart"
    )
    assert preview.status_code == 200, preview.content
    blocks = preview.json()["blocks"]
    action = next(b for b in blocks if b["type"] == "actions")["items"][0]
    form = action["command"]
    assert form["reuse_files"] is True
    choice = next(f for f in form["fields"] if f["name"] == "pilih")
    values = {f["name"]: f["value"] for f in form["fields"] if f["type"] == "hidden"}
    values["pilih"] = choice["choices"][0]["value"]
    applied = client.post(path, {**values, "berkas": upload()}, format="multipart")
    assert applied.status_code == 200, applied.content
    assert applied.json()["detail"].startswith("Impor selesai:")
    assert GeotechPoint.objects.filter(code="GI-UJI-1").exists()


@pytest.mark.parametrize(
    "value, text",
    [
        (None, ""),
        (True, "Ya"),
        (1234.5, "1.234,5"),
        (157.96, "158"),
        (3, "3"),
        ("2026-12-29", "29-12-2026"),
        ("2026-12-24T20:51:27.414555+07:00", "24-12-2026 20:51"),
        ("Korwil A", "Korwil A"),
    ],
)
def test_values_are_written_for_readers(value, text, settings):
    settings.TIME_ZONE = "Asia/Jakarta"
    assert mobile_results.written(value) == text


def test_unknown_answers_stay_readable():
    blocks = mobile_results.present(
        "operasi-data-audit",
        {"id": 3, "total": 2, "can_add": True, "groups": [{"label": "A", "count": 1}]},
    )
    assert blocks[0]["items"] == [{"label": "Total", "value": "2"}]
    assert blocks[1]["blocks"][0]["items"][0]["title"] == "A"


CONTRACT = Path(__file__).parents[4] / "mobile/contracts/command-blocks.json"
TASK = {
    "id": 5,
    "number": "TGS-2026-0005",
    "title": "Lengkapi pendataan warga",
    "description": "Datangi rumah yang belum terdata.",
    "stage": "dikerjakan",
    "stage_label": "Sedang dikerjakan",
    "priority_label": "Tinggi",
    "due_date": "2026-12-29",
    "progress": 40,
    "overdue": True,
    "korwil": "B",
    "mine": True,
    "native_details": [{"path": "/komando/api/tugas/5/", "label": "Buka"}],
}
ALERT = {
    "id": 1,
    "number": "SOS-2026-0001",
    "status": "aktif",
    "status_label": "Aktif",
    "by": "Contoh Petugas",
    "message": "Perahu mogok",
    "korwil": "A",
    "at": "2026-12-24T20:51:27+07:00",
    "lat": 0.9,
    "lng": 104.13,
    "native_actions": [
        {
            "title": "Tangani SOS",
            "path": "/komando/api/sos/1/tangani/",
            "method": "POST",
            "fields": [
                {
                    "name": "catatan",
                    "label": "Catatan penanganan",
                    "type": "multiline",
                    "value": "",
                    "required": False,
                    "choices": [],
                    "help": "",
                    "errors": [],
                    "disabled": False,
                }
            ],
        }
    ],
}
PHOTO = {
    "title": "Panorama pantai",
    "captured_on": "2026-12-20",
    "korwil": "E",
    "uploaded_by": "Contoh Petugas",
    "url": "/komando/berkas/foto-360/2/?lihat=1",
}


def test_contract_of_command_blocks():
    """Both apps decode this file in their own tests."""
    trend = [
        {"date": day, "pro_pct": pro, "neutral_pct": 30, "contra_pct": 70 - pro}
        for day, pro in (("2026-12-18", 40), ("2026-12-25", 52))
    ]
    blocks = [
        *mobile_results.present("operasi-tasks", {"results": [TASK]}),
        *mobile_results.present("operasi-sos", {"results": [ALERT]}),
        *mobile_results.present("operasi-site-photos", {"photos": [PHOTO]}),
        mobile_results._support_trend(trend),
    ]
    text = json.dumps({"blocks": blocks}, ensure_ascii=False, indent=2) + "\n"
    if os.environ.get("UPDATE_CONTRACTS"):
        CONTRACT.write_text(text)
    assert CONTRACT.read_text() == text
