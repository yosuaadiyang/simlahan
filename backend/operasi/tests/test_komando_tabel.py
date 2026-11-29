"""Impor bidang dari tabel Excel/CSV (titik + luas) dan status "Proses penguasaan"."""

from decimal import Decimal

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from operasi import enums, spatial
from operasi.models import LandPlot
from operasi.tests.conftest import inside, login

pytestmark = pytest.mark.django_db

URL = "/komando/api/bidang/impor/"


def csv_file(korwil, rows=None, name="bidang.csv"):
    point = inside(korwil)
    lines = ["id;korwil;status;luas;pemilik;lon;lat"]
    for row in rows or [
        ("B-01", korwil.code, "Clear", "0,5", "Pak A", point.x, point.y),
        ("B-02", korwil.code, "Proses", "", "Bu B", point.x + 0.0005, point.y),
        ("B-03", "", "belum", "1", "", point.x, point.y + 0.0005),
    ]:
        lines.append(";".join(str(value) for value in row))
    return SimpleUploadedFile(name, "\n".join(lines).encode("utf-8"), "text/csv")


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Clear", enums.ControlStatus.CONTROLLED),
        ("sudah dikuasai", enums.ControlStatus.CONTROLLED),
        ("Proses", enums.ControlStatus.IN_PROGRESS),
        ("dalam proses", enums.ControlStatus.IN_PROGRESS),
        ("", enums.ControlStatus.PENDING),
        ("belum", enums.ControlStatus.PENDING),
    ],
)
def test_table_status(text, expected):
    assert spatial.table_status(text) == expected


def test_table_import_preview_then_apply_and_update(field, korwil):
    client = login(field)
    preview = client.post(URL, {"mode": "tabel", "berkas": csv_file(korwil)}).json()
    assert preview["mode"] == "tabel"
    assert [r["match"] for r in preview["rows"]] == ["new", "new", "new"]
    assert [r["status"] for r in preview["rows"]] == ["sudah", "proses", "belum"]
    result = client.post(
        URL,
        {
            "mode": "tabel",
            "tahap": "terapkan",
            "pilih": "0,1,2",
            "berkas": csv_file(korwil),
        },
    ).json()
    assert result == {"created": 3, "updated": 0, "skipped": 0}
    first = LandPlot.objects.get(name="B-01")
    assert first.korwil == korwil
    assert first.control_status == "sudah"
    assert first.owner_name == "Pak A"
    assert first.official_area_ha == Decimal("0.5000")
    # Bujur sangkar seluas kolom luas (±1%).
    assert abs(first.geometry.transform(32748, clone=True).area - 5000) < 50
    assert LandPlot.objects.get(name="B-02").control_status == "proses"
    # Luas kosong → 0,1 ha indikatif.
    assert LandPlot.objects.get(name="B-02").official_area_ha is None

    # Impor ulang: nama sama diperbarui, bukan dibuat lagi.
    point = inside(korwil)
    again = csv_file(
        korwil, rows=[("B-02", korwil.code, "Clear", "", "", point.x, point.y)]
    )
    rows = client.post(URL, {"mode": "tabel", "berkas": again}).json()["rows"]
    assert rows[0]["match"] == "update"
    again = csv_file(
        korwil, rows=[("B-02", korwil.code, "Clear", "", "", point.x, point.y)]
    )
    result = client.post(
        URL, {"mode": "tabel", "tahap": "terapkan", "pilih": "0", "berkas": again}
    ).json()
    assert result == {"created": 0, "updated": 1, "skipped": 0}
    assert LandPlot.objects.get(name="B-02").control_status == "sudah"
    assert LandPlot.objects.filter(name="B-02").count() == 1


def test_table_import_validation(field, korwil):
    client = login(field)
    bad = SimpleUploadedFile("bidang.csv", b"nama;x1;y1\nA;1;2\n", "text/csv")
    response = client.post(URL, {"mode": "tabel", "berkas": bad})
    assert response.status_code == 400
    assert "lon" in response.content.decode()
    unknown = csv_file(korwil, rows=[("A", "ZZ", "", "", "", 104.1, 0.8)])
    response = client.post(URL, {"mode": "tabel", "berkas": unknown})
    assert response.status_code == 400
    assert "ZZ" in response.content.decode()
    wrong = csv_file(korwil, rows=[("A", "", "", "", "", 400, 0.8)])
    response = client.post(URL, {"mode": "tabel", "berkas": wrong})
    assert response.status_code == 400


def test_table_template_download(field):
    response = login(field).get("/komando/api/bidang/templat-impor.xlsx")
    assert response.status_code == 200
    assert response["Content-Disposition"].endswith('templat-impor-bidang.xlsx"')
    from operasi import tabular

    _sheet, rows = tabular.read_xlsx(response.content, None)
    assert [tabular.cell_text(c) for c in rows[0]][:7] == spatial.TEMPLATE_HEADERS


def test_in_progress_counted_in_summary():
    rows = [
        {"status": "sudah", "area_ha": 2.0, "score": 0},
        {"status": "proses", "area_ha": 1.0, "score": 3},
        {"status": "belum", "area_ha": 0.5, "score": 5},
    ]
    summary = spatial.plot_summary(rows)
    assert summary["controlled"] == 1
    assert summary["in_progress"] == 1
    assert summary["pending"] == 1
    assert summary["in_progress_ha"] == 1.0
    assert summary["pending_ha"] == 0.5
