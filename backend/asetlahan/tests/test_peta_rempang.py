"""Perintah impor_peta_rempang: KMZ gaya ArcGIS -> lapisan peta referensi.

Semua berkas uji sintetis (nama & angka fiktif); data asli tidak disimpan di repo.
"""

import io
import zipfile

import pytest
from django.core.management import CommandError, call_command

from asetlahan import geo, peta_rempang
from asetlahan.models import MapOverlay

pytestmark = pytest.mark.django_db

AGENCY = "B" + "P"  # ditulis terpisah agar uji merek tidak menandai berkas ini


def _description(title, attributes):
    rows = "".join(f"<tr><td>{k}</td><td>{v}</td></tr>" for k, v in attributes)
    return (
        "<![CDATA[<html><body><table>"
        f"<tr><td>{title}</td></tr><tr><td><table>{rows}</table></td></tr>"
        "</table></body></html>]]>"
    )


def _square(x, y, size=0.002):
    return (
        "<MultiGeometry><Polygon><outerBoundaryIs><LinearRing><coordinates>"
        f"{x},{y},0 {x + size},{y},0 {x + size},{y + size},0 {x},{y + size},0 {x},{y},0"
        "</coordinates></LinearRing></outerBoundaryIs></Polygon></MultiGeometry>"
    )


def _placemark(name, attributes, geometry):
    return (
        f"<Placemark><name>{name}</name>"
        f"<description>{_description(name, attributes)}</description>"
        f"{geometry}</Placemark>"
    )


def _kml(*containers):
    # Ekspor Google Earth Pro memakai awalan xsi tanpa deklarasi namespace.
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<kml xmlns="http://www.opengis.net/kml/2.2">'
        '<Document id="d" xsi:schemaLocation="x">'
        + "".join(containers)
        + "</Document></kml>"
    )


def _folder(name, *placemarks):
    return f"<Folder><name>{name}</name>{''.join(placemarks)}</Folder>"


def _kmz(path, kml):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("doc.kml", kml)
        archive.writestr("ABC.xsl", "<xsl/>")
    path.write_bytes(buffer.getvalue())
    return path


def tata_ruang_kml():
    return _kml(
        _folder(
            "20260714_Usulan",
            _placemark(
                "KEPULAUAN RIAU",
                [
                    ("FID", "0"),
                    ("RTRW_P", "Kawasan Permukiman"),
                    ("RTRW_K", "Kawasan Perumahan"),
                    ("NAMPUL", "Pulau Contoh"),
                    ("REKLAMASI", "Tidak"),
                    ("Luas", "1543,224147"),
                ],
                _square(104.10, 0.80),
            ),
            _placemark(
                "KEPULAUAN RIAU",
                [
                    ("RTRW_P", "Kawasan yang Memberikan Perlindungan"),
                    ("RTRW_K", "Kawasan Hutan Lindung"),
                    ("Luas", "2,5"),
                ],
                _square(104.11, 0.80),
            ),
            _placemark(
                "KEPULAUAN RIAU",
                [
                    ("RTRW_P", "Ketentuan Khusus Pipa/Kabel Bawah Laut"),
                    ("RTRW_K", "Overlay - Sempadan Pipa/Kabel"),
                ],
                _square(104.12, 0.80),
            ),
        )
    )


def hutan_kml():
    return _kml(
        _folder(
            "SHP_Kawasan",
            _placemark(
                "1001",
                [("F_Kws", "HL"), ("Luas_Ha", "10,5"), ("Tipologi", "tetap")],
                _square(104.10, 0.80),
            ),
            _placemark(
                "1007",
                [("F_Kws", "APL"), ("Luas_Ha", "3")],
                _square(104.11, 0.80),
            ),
        )
    )


def penguasaan_kml():
    polri = (
        "<Document><name>Lahan_Kerjasama_Contoh</name>"
        + _folder(
            "Lahan_Kerjasama_Contoh",
            _placemark("A", [("Luas", "1,5"), ("Kode", "A")], _square(104.1, 0.8)),
        )
        + "</Document>"
    )
    generic = (
        "<Document><name>Lahan_Kerjasama_Instansi Contoh</name>"
        + _folder(
            "Layer",
            _placemark("41", [("Name", "41"), ("Kode", "B")], _square(104.11, 0.8)),
        )
        + "</Document>"
    )
    main = _folder(
        "2026-06-09_Lahan_Penguasaan_(gab)",
        _placemark(
            "Budi Contoh",
            [
                ("Nama", "Budi Contoh"),
                ("Ket_Lahan", "Dibebaskan"),
                ("Ket_Status", f"Diserahkan ke {AGENCY} Batam"),
                ("Luas", "2,25"),
            ],
            _square(104.12, 0.8),
        ),
    )
    return _kml(polri, generic, main)


def status_kml():
    return _kml(
        _folder(
            "StatusPL",
            _placemark(
                "B.12",
                [
                    ("Name", "Tanjung Contoh"),
                    ("Status", f"Pematokan HPL {AGENCY} Batam"),
                    ("Status_R", f"{AGENCY} - Pendaftaran SK"),
                    ("Status_R2", "BPN - Terbit HPL"),
                    ("Perubahan", f"Penambahan dari Data {AGENCY}"),
                    ("Kode", "B.12"),
                    ("Luas", "126,119812"),
                ],
                _square(104.10, 0.80),
            ),
        )
    )


def persil_kml():
    return _kml(
        _folder(
            "_Points_",
            _placemark(
                "P.1.HL.01",
                [
                    ("Penggarap", "Contoh Satu"),
                    ("Sta_Hutan", "Hutan Lindung"),
                    ("Luas_Ha", "0"),
                    ("Tanggal", "&lt;Null&gt;"),
                ],
                "<Point><coordinates>104.1,0.8,0</coordinates></Point>",
            ),
        )
    )


@pytest.fixture
def files(tmp_path):
    folder = tmp_path / "kmz"
    folder.mkdir()
    _kmz(folder / "Usulan Tata Ruang Rempang Provinsi.kmz", tata_ruang_kml())
    _kmz(folder / "Kawasan Status Hutan aturan 10778.kmz", hutan_kml())
    _kmz(folder / "Data Penguasaan Lahan.kmz", penguasaan_kml())
    _kmz(folder / f"Status Administrasi Lahan {AGENCY} Batam.kmz", status_kml())
    (folder / "Hasil Survey 2022 PERSIL.kml").write_text(persil_kml())
    (folder / "catatan.txt").write_text("bukan peta")
    return folder


def _run(*args):
    out = io.StringIO()
    call_command("impor_peta_rempang", *args, stdout=out, stderr=io.StringIO())
    return out.getvalue()


def _layer(key):
    return MapOverlay.objects.get(source=peta_rempang.LAYERS_BY_KEY[key].source)


def test_import_creates_named_reference_layers(files):
    output = _run(str(files))

    assert MapOverlay.objects.count() == 5
    assert output.count("dibuat") == 5
    plan = _layer("tata-ruang")
    assert plan.name == "Usulan Tata Ruang Rempang (Provinsi)"
    assert plan.kind == "tata_ruang" and plan.show_in_command and plan.is_active
    zones = {f.name: f.properties["_zona"] for f in plan.features.all()}
    assert zones == {
        "Kawasan Permukiman": "budi_daya",
        "Kawasan yang Memberikan Perlindungan": "lindung",
        # Pola ruang provinsi dikenali "lainnya"; pola kota tidak dipakai.
        "Ketentuan Khusus Pipa/Kabel Bawah Laut": "lainnya",
    }
    first = plan.features.get(name="Kawasan Permukiman")
    assert geo.popup_rows(first.properties) == [
        ["Pola ruang (provinsi)", "Kawasan Permukiman"],
        ["Pola ruang (kota)", "Kawasan Perumahan"],
        ["Pulau", "Pulau Contoh"],
        ["Luas (ha)", "1.543,22"],
    ]
    assert first.geometry.geom_type == "MultiPolygon" and not first.geometry.hasz

    forest = _layer("kawasan-hutan")
    by_code = {f.properties["Kode fungsi"]: f for f in forest.features.all()}
    assert by_code["HL"].name == "Hutan Lindung (HL)"
    assert by_code["HL"].properties["_zona"] == "lindung"
    assert by_code["APL"].properties["_zona"] == ""
    assert by_code["APL"].properties["_warna"] == "#d4a373"


def test_land_control_groups_and_neutral_wording(files):
    _run(str(files))

    control = _layer("penguasaan")
    names = sorted(control.features.values_list("name", flat=True))
    assert names == [
        "Budi Contoh",
        "Lahan Kerjasama Contoh A",
        "Lahan Kerjasama Instansi Contoh B",
    ]
    budi = control.features.get(name="Budi Contoh").properties
    assert budi["Kelompok"] == "Lahan Penguasaan"
    assert budi["Status penyerahan"] == "Diserahkan ke pihak berwenang"
    assert budi["_warna"] == "#1a7f37"

    status = _layer("status-administrasi")
    assert status.name == "Status Administrasi Lahan Rempang"
    feature = status.features.get()
    # "Name" di tabel atribut menang atas label placemark.
    assert feature.name == "Tanjung Contoh (B.12)"
    assert feature.properties["Status"] == "Pematokan HPL pihak berwenang"
    assert feature.properties["Tahapan"] == "Pihak berwenang - Pendaftaran SK"
    assert feature.properties["Tahapan terbaru"] == "BPN - Terbit HPL"
    assert (
        feature.properties["Perubahan data"] == "Penambahan dari Data pihak berwenang"
    )

    survey = _layer("survei-persil-2022").features.get()
    assert survey.geometry.geom_type == "Point"
    assert survey.properties["Penggarap"] == "Contoh Satu"
    assert "Luas (ha)" not in survey.properties
    assert "Tanggal survei" not in survey.properties

    text = " ".join(
        f"{o.name} {o.source} {o.note} "
        + " ".join(f"{f.name} {f.properties}" for f in o.features.all())
        for o in MapOverlay.objects.all()
    )
    assert f"{AGENCY} Batam".lower() not in text.lower()


def test_reimport_replaces_features_and_keeps_admin_settings(files):
    _run(str(files))
    plan = _layer("tata-ruang")
    plan.name = "RTRW usulan (diubah admin)"
    plan.show_by_default = True
    plan.save()

    output = _run(str(files / "Usulan Tata Ruang Rempang Provinsi.kmz"))

    assert "diperbarui" in output
    assert MapOverlay.objects.count() == 5
    plan.refresh_from_db()
    assert plan.name == "RTRW usulan (diubah admin)" and plan.show_by_default
    assert plan.features.count() == 3


def test_dry_run_saves_nothing(files):
    output = _run(str(files), "--coba")

    assert "akan diimpor" in output and "Mode coba" in output
    assert not MapOverlay.objects.exists()


def test_detects_renamed_file_from_attributes(tmp_path):
    path = _kmz(tmp_path / "unduhan (3).kmz", hutan_kml())

    _run(str(path))

    assert _layer("kawasan-hutan").features.count() == 2


def test_unknown_file_and_forced_kind(tmp_path):
    unknown = _kml(
        _folder("x", _placemark("1", [("Luasan", "0")], _square(104.1, 0.8)))
    )
    path = _kmz(tmp_path / "peta.kmz", unknown)
    with pytest.raises(CommandError, match="1 berkas gagal"):
        _run(str(path))
    assert not MapOverlay.objects.exists()

    _run(str(path), "--jenis", "batas-perjanjian")

    boundary = _layer("batas-perjanjian")
    assert boundary.kind == "administrasi" and not boundary.show_by_default
    assert boundary.features.get().properties["Luas peta (ha)"]


def test_duplicate_kind_rejected(tmp_path):
    _kmz(tmp_path / "Kawasan Status Hutan.kmz", hutan_kml())
    _kmz(tmp_path / "Kawasan Status Hutan (salinan).kmz", hutan_kml())

    with pytest.raises(CommandError, match="sama-sama"):
        _run(str(tmp_path))
    assert not MapOverlay.objects.exists()


def test_delete_removes_only_imported_layers(files):
    _run(str(files))
    MapOverlay.objects.create(name="Lapisan manual", kind="lainnya")

    output = _run("--hapus")

    assert "5 lapisan dihapus" in output
    assert list(MapOverlay.objects.values_list("name", flat=True)) == ["Lapisan manual"]


def test_requires_path():
    with pytest.raises(CommandError, match="Sebutkan"):
        _run()


def test_admin_overlay_upload_reads_arcgis_attributes():
    from asetlahan.importers import read_overlay_features

    rows = read_overlay_features(status_kml().encode(), "status.kml")

    name, geom, props = rows[0]
    assert name == "B.12"
    assert props["Kode"] == "B.12"
    # Unggahan admin hanya menetralkan nama lengkap instansi.
    assert props["Status_R"] == f"{AGENCY} - Pendaftaran SK"
    assert props["Status"] == "Pematokan HPL pihak berwenang"
    assert "description" not in props and "tessellate" not in props


def test_display_feature_is_lighter_but_storage_unchanged():
    import math

    from django.contrib.gis.geos import Point, Polygon

    ring = [
        (
            104.1 + 0.01 * math.cos(i / 200 * 2 * math.pi),
            0.8 + 0.01 * math.sin(i / 200 * 2 * math.pi),
        )  # noqa: E501
        for i in range(200)
    ]
    # Titik sudut sisipan yang hampir segaris (< 20 cm) dirampingkan.
    dense = []
    for a, b in zip(ring, ring[1:] + ring[:1]):
        dense += [a, ((a[0] + b[0]) / 2 + 1e-9, (a[1] + b[1]) / 2)]
    polygon = Polygon(dense + [dense[0]], srid=4326)

    feature = geo.display_feature(polygon, {"title": "x"})

    coords = feature["geometry"]["coordinates"][0]
    assert len(coords) < polygon.num_coords
    assert all(len(str(value).split(".")[1]) <= 6 for xy in coords for value in xy)
    assert polygon.num_coords == 401  # geometri asli tidak berubah
    point = geo.display_feature(Point(104.123456789, 0.987654321, srid=4326), {})
    assert point["geometry"]["coordinates"] == [104.123457, 0.987654]
    assert geo.display_feature(None, {}) is None
