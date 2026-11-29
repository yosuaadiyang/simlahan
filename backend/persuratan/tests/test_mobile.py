"""Persuratan di aplikasi iOS/Android: katalog, halaman kerja, keputusan, PDF."""

from rest_framework.test import APIClient

from persuratan import enums
from users.mobile_api import tokens

from .conftest import send

BASE = "/v1/mobile/"


def native(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION="Bearer " + tokens(user)["access"])
    return client


def test_letter_module_reaches_native_apps_only_for_its_users(people, make_person):
    catalog = native(people["creator"]).get(BASE + "catalog/").json()
    paths = {w["path"] for w in catalog["workspaces"]}
    assert {
        "/admin/persuratan/surat-saya/",
        "/admin/persuratan/persetujuan/",
        "/admin/persuratan/tulis/",
    } <= paths
    assert "persuratan.letter" in {r["key"] for r in catalog["resources"]}

    outsider = make_person("luar", group=None)
    catalog = native(outsider).get(BASE + "catalog/").json()
    assert not any("/persuratan/" in w["path"] for w in catalog["workspaces"])
    page = native(outsider).get(
        BASE + "workflow/", {"path": "/admin/persuratan/surat-saya/"}
    )
    assert page.status_code == 403


def test_reviewer_decides_and_opens_pdf_natively(make_letter, people):
    letter = send(make_letter(), people["creator"])
    reviewer = native(people["reviewer1"])
    target = f"/admin/persuratan/surat/{letter.number}/"

    page = reviewer.get(BASE + "workflow/", {"path": target})
    assert page.status_code == 200
    decision = next(
        form
        for form in page.json()["forms"]
        if any(f["name"] == "decision" for f in form["fields"])
    )
    action = decision["path"]
    assert action.endswith("/keputusan/")
    result = reviewer.post(
        BASE + "workflow/?path=" + action,
        {"decision": enums.Decision.APPROVE, "note": "Sesuai."},
        format="json",
    )
    assert result.status_code == 200
    assert result.json()["redirect"] == target
    step = letter.steps.get(order=1)
    assert step.status == enums.StepStatus.APPROVED

    preview = reviewer.get(BASE + "workflow/", {"path": target + "pratinjau/"})
    assert preview.status_code == 200
    assert preview.json()["download"].startswith("downloads/")

    # Pemeriksa berikutnya belum gilirannya: formulir keputusan tidak muncul.
    later = native(people["signer"]).get(BASE + "workflow/", {"path": target})
    assert later.status_code == 200
    assert not any(
        f["name"] == "decision"
        for form in later.json()["forms"]
        for f in form["fields"]
    )
