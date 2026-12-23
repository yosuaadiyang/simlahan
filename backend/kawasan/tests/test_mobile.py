"""Kerja Sama Kawasan di aplikasi iOS/Android: katalog, halaman kerja, tugas tim."""

from urllib.parse import urlencode

from rest_framework.test import APIClient

from alokasi.models import InvestmentRequest
from kawasan.models import KawasanTask, Lot
from kawasan.tests.test_services import open_for_loi
from users.mobile_api import tokens

BASE = "/v1/mobile/"
PAGES = {
    "/admin/kawasan/peta/",
    "/admin/kawasan/papan/",
    "/admin/kawasan/tugas-tim/",
    "/admin/kawasan/rekap/",
}


def native(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION="Bearer " + tokens(user)["access"])
    return client


def test_area_module_reaches_native_apps_only_for_its_users(lot, officer, user_factory):
    catalog = native(officer).get(BASE + "catalog/").json()
    assert PAGES <= {w["path"] for w in catalog["workspaces"]}
    assert "kawasan.lot" in {r["key"] for r in catalog["resources"]}
    for path in PAGES | {f"/admin/kawasan/lot/{lot.pk}/change/"}:
        page = native(officer).get(BASE + "workflow/", {"path": path})
        assert page.status_code == 200, path
        assert page.json()["title"], path

    outsider = user_factory(is_staff=True, is_superuser=False)
    catalog = native(outsider).get(BASE + "catalog/").json()
    assert not any("/admin/kawasan/" in w["path"] for w in catalog["workspaces"])
    page = native(outsider).get(BASE + "workflow/", {"path": "/admin/kawasan/papan/"})
    assert page.status_code == 403


def test_team_task_is_added_and_finished_natively(lot, officer, verifier):
    client = native(officer)
    page = client.get(BASE + "workflow/", {"path": "/admin/kawasan/tugas-tim/"})
    form = next(
        f
        for f in page.json()["forms"]
        if any(field["name"] == "assignee" for field in f["fields"])
    )
    result = client.post(
        BASE + "workflow/?path=" + form["path"],
        {
            "title": "Survei batas lot",
            "lot": lot.pk,
            "assignee": verifier.pk,
            "due_date": "2030-01-01",
        },
        format="json",
    )
    assert result.status_code == 200
    task = KawasanTask.objects.get(title="Survei batas lot")

    mine = native(verifier)
    page = mine.get(BASE + "workflow/", {"path": "/admin/kawasan/tugas-tim/"})
    assert "Survei batas lot" in str(page.json()["tables"])
    status = next(
        f for f in page.json()["forms"] if f["path"].endswith(f"/{task.pk}/status/")
    )
    done = mine.post(
        BASE + "workflow/?path=" + status["path"], {"status": "selesai"}, format="json"
    )
    assert done.status_code == 200
    task.refresh_from_db()
    assert task.status == "selesai"


# --------------------------------------------------------------------------
# Peta kawasan dan LoI di aplikasi. Aplikasi selalu mengirim Accept JSON.
# --------------------------------------------------------------------------

PUBLIC_MAP, STAFF_MAP = "/portal/kawasan/peta/", "/admin/kawasan/peta/"


def app(user=None):
    client = APIClient(HTTP_ACCEPT="application/json")
    if user:
        client.credentials(HTTP_AUTHORIZATION="Bearer " + tokens(user)["access"])
    return client


def open_page(client, path):
    result = client.get(BASE + "workflow/", {"path": path})
    assert result.status_code == 200, (path, result.content)
    return result.json()


def send(client, form, values):
    """Kirim formulir seperti aplikasi, lalu buka halaman pengalihannya."""
    data = {f["name"]: f["value"] for f in form["fields"] if f["type"] != "file"}
    data = {k: v for k, v in {**data, **values}.items() if v is not None}
    if form["method"] == "GET":
        return open_page(client, form["path"].split("?")[0] + "?" + urlencode(data))
    result = client.post(
        BASE + "workflow/?" + urlencode({"path": form["path"]}), data, format="json"
    )
    assert result.status_code == 200, result.content
    page = result.json()
    return open_page(client, page["redirect"]) if "redirect" in page else page


def form_named(page, start):
    return next(f for f in page["forms"] if f["title"].startswith(start))


def test_public_map_reaches_every_app_version(make_lot, zone):
    first, second = make_lot(zone=zone), make_lot("LOT-B2", use="Pariwisata")
    open_for_loi([first.plot])
    guest = app()
    page = open_page(guest, PUBLIC_MAP)
    assert "2 lot" in page["paragraphs"][0]
    assert any("bukan aplikasi resmi" in text for text in page["paragraphs"])
    assert any(link["path"].endswith("?lot=LOT-B2") for link in page["links"])

    # Peta berlapis untuk aplikasi yang sudah terpasang.
    config = page["map"]
    assert config["basemaps"] and len(config["center"]) == 2
    layers = {}
    for layer in config["layers"]:
        layers[layer["name"]] = open_page(guest, layer["url"])["data"]["features"]
    assert len(layers["Tersedia, hijau (1)"]) == 1
    points = layers["Titik lot, ketuk untuk ringkasan"]
    assert {f["geometry"]["type"] for f in points} == {"Point"}
    assert points[0]["properties"]["rows"][0] == ["Status", "Tersedia"]

    # Isi layar peta khusus (1.0.7).
    screen = page["screen"]
    assert screen["name"] == "kawasan-map"
    data = open_page(guest, screen["data"])["data"]
    lots = {item["code"]: item for item in data["lots"]}
    assert set(lots) == {first.code, second.code}
    assert lots[first.code]["links"]["request"].endswith("?lahan=" + first.code)
    assert lots[first.code]["capacity"][0]["percent"]
    assert not any(item["links"]["manage"] for item in data["lots"])
    assert data["multi"]["max"] == 10
    counts = {m["key"]: sum(i["count"] for i in m["items"]) for m in data["modes"]}
    assert counts == {"status": 2, "use": 2}


def test_public_map_filters_and_opens_one_lot(make_lot):
    make_lot()
    make_lot("LOT-B2", use="Pariwisata")
    guest = app()
    page = send(guest, form_named(open_page(guest, PUBLIC_MAP), "Cari"), {"q": "b2"})
    assert page["paragraphs"][0].startswith("1 lot")
    points = next(x for x in page["map"]["layers"] if x["name"].startswith("Titik"))
    assert len(open_page(guest, points["url"])["data"]["features"]) == 1

    page = open_page(guest, PUBLIC_MAP + "?lot=LOT-B2")
    assert page["title"] == page["screen"]["focus"] == "LOT-B2"
    assert ["Peruntukan", "Pariwisata"] in page["tables"][0]
    missing = {"path": PUBLIC_MAP + "?isi=lapisan&lapis=tidak-ada"}
    assert guest.get(BASE + "workflow/", missing).status_code == 404


def test_public_map_offers_only_what_the_account_may_do(
    lot, officer, applicant, django_user_model
):
    open_for_loi([lot.plot])

    def offers(user):
        data = open_page(app(user), PUBLIC_MAP + "?isi=layar")["data"]
        links = data["lots"][0]["links"]
        return bool(links["request"]), bool(data["multi"]["request"]), links["manage"]

    assert offers(None) == offers(applicant.user) == (True, True, "")
    # Akun petugas tidak bisa mengirim LoI; yang berhak langsung ke pengelolaan lot.
    other = django_user_model.objects.create_user(username="petugas-lain")
    assert offers(other) == (False, False, "")
    can_request, can_request_many, manage = offers(officer)
    assert not can_request and not can_request_many
    assert open_page(app(officer), manage)["title"] == lot.code


def test_public_payload_has_no_internal_data(lot):
    Lot.objects.filter(pk=lot.pk).update(
        investor_name="PT Rahasia", internal_note="Catatan rahasia"
    )
    guest = app()
    for path in (PUBLIC_MAP, PUBLIC_MAP + "?isi=layar", f"{PUBLIC_MAP}?lot={lot.code}"):
        assert "ahasia" not in str(open_page(guest, path))
    for path in (STAFF_MAP, STAFF_MAP + "?isi=layar"):
        result = guest.get(BASE + "workflow/", {"path": path})
        assert result.status_code == 401


def test_staff_manages_a_lot_natively(lot, officer, verifier):
    client = app(officer)
    page = open_page(client, STAFF_MAP)
    data = open_page(client, page["screen"]["data"])["data"]
    assert [m["key"] for m in data["modes"]] == ["stage", "status", "use"]
    manage = data["lots"][0]["links"]["manage"]

    page = open_page(client, manage)
    assert page["screen"] is None
    page = send(client, form_named(page, "Ubah tahap"), {"tahap": "0"})
    assert page["path"] == manage and "Lot diperbarui." in page["paragraphs"]
    page = send(client, form_named(page, "Ubah HPL"), {"langkah": "1"})
    page = send(client, form_named(page, "Ubah data"), {"investor_name": "PT Uji"})
    lot.refresh_from_db()
    assert (lot.stage.order, lot.hpl_step, lot.investor_name) == (0, 1, "PT Uji")

    # Isian salah: halaman lot yang sama dengan pesan pada isiannya.
    page = send(client, form_named(page, "Ubah data"), {"investment_value": "-5"})
    fields = {f["name"]: f for f in form_named(page, "Ubah data")["fields"]}
    assert fields["investment_value"]["errors"]
    page = send(client, form_named(page, "Catat surat"), {"subject": ""})
    fields = {f["name"]: f for f in form_named(page, "Catat surat")["fields"]}
    assert fields["subject"]["errors"]
    assert not lot.letters.exists()


def test_browser_keeps_the_interactive_map(client, lot, officer):
    assert b"native-screen" not in client.get(PUBLIC_MAP).content
    client.force_login(officer)
    assert b"native-screen" not in client.get(STAFF_MAP).content


def test_task_status_from_the_app_returns_to_the_list(lot, officer):
    task = KawasanTask.objects.create(title="Cek batas", lot=lot, assignee=officer)
    client = app(officer)
    page = open_page(client, "/admin/kawasan/tugas-tim/")
    form = next(f for f in page["forms"] if f["path"].endswith(f"/{task.pk}/status/"))
    page = send(client, form, {"status": "selesai"})
    assert page["title"] and page["tables"]
    task.refresh_from_db()
    assert task.status == "selesai"


def test_loi_form_has_steps_names_and_downloads(lot):
    open_for_loi([lot.plot])
    guest = app()
    page = open_page(guest, "/portal/investasi/ajukan/?lahan=" + lot.code)
    form = page["forms"][0]
    assert not form["extra"] and not form["has_errors"]
    assert [s["title"] for s in form["steps"]] == [
        "Lokasi",
        "Rencana usaha",
        "Perusahaan",
        "Surat minat",
        "Periksa dan kirim",
    ]
    fields = {f["name"]: f for f in form["fields"]}
    assert {name for s in form["steps"] for name in s["fields"]} <= set(fields)
    assert fields["plots"]["choices"][0]["label"].startswith(lot.code)
    assert fields["plots"]["value"] == [str(lot.plot_id)]

    # Usulan lokasi digambar di penyunting peta aplikasi.
    assert fields["requested_area_geojson"]["type"] == "geometry"
    assert fields["requested_area_geojson"]["geometry_type"] == "POLYGON"
    assert "requested_area_geojson" in form["steps"][0]["fields"]

    # "Unduh surat LoI" dan "Buka peta area" menghasilkan PDF, bukan pengajuan.
    assert [x["step"] for x in form["extras"]] == [3, 3]
    assert [x["attach"] for x in form["extras"]] == ["", "area_map"]
    old_app = [f for f in page["forms"] if f["extra"]]
    assert [f["path"] for f in old_app] == [x["path"] for x in form["extras"]]
    values = {f["name"]: f["value"] for f in form["fields"] if f["value"]}
    for extra in form["extras"]:
        result = guest.post(
            BASE + "workflow/?path=" + extra["path"], values, format="json"
        )
        file = guest.get(BASE + result.json()["download"])
        assert file["Content-Type"] == "application/pdf"
        assert file.getvalue().startswith(b"%PDF")
    assert not InvestmentRequest.objects.exists()

    # Isian yang kurang ditandai pada isiannya, langkahnya tetap ada.
    form = send(guest, form, {"project_name": ""})["forms"][0]
    errors = {f["name"] for f in form["fields"] if f["errors"]}
    assert form["has_errors"] and {"project_name", "activity"} <= errors
    assert len(form["steps"]) == 5
    assert form["messages"][0].startswith("Belum terkirim.")
