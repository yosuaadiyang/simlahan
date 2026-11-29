"""Kerja Sama Kawasan di aplikasi iOS/Android: katalog, halaman kerja, tugas tim."""

from rest_framework.test import APIClient

from kawasan.models import KawasanTask
from users.mobile_api import tokens

BASE = "/v1/mobile/"
PAGES = {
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
    assert not any("/kawasan/" in w["path"] for w in catalog["workspaces"])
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
