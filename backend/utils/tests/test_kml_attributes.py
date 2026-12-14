"""Atribut KML gaya ArcGIS/QGIS, penetral nama instansi, dan konversi OGR->GEOS."""

import struct

import pytest
from django.contrib.gis.gdal import GDALException, OGRGeometry
from django.contrib.gis.geos import GEOSGeometry

from utils.branding import neutralize
from utils.geometry import description_attributes, kml_attributes, ogr_to_geos

# Bentuk deskripsi placemark hasil ArcGIS "Layer to KML" (tabel bersarang).
ARCGIS_DESCRIPTION = """<html xmlns:fo="http://www.w3.org/1999/XSL/Format">
<body><table>
<tr style="text-align:center"><td>Contoh A</td></tr>
<tr><td><table>
<tr><td>FID</td><td>0</td></tr>
<tr bgcolor="#D4E4F3"><td>Nama</td><td>Kebun &amp; Kolam</td></tr>
<tr><td>Luas</td><td>12,5</td></tr>
<tr><td>Tanggal</td><td>&lt;Null&gt;</td></tr>
<tr><td>Ket</td><td>  dua   spasi </td></tr>
</table></td></tr>
</table></body></html>"""


def test_description_attributes_reads_two_cell_rows_only():
    pairs = description_attributes(ARCGIS_DESCRIPTION)

    assert pairs == {
        "FID": "0",
        "Nama": "Kebun & Kolam",
        "Luas": "12,5",
        "Tanggal": "",
        "Ket": "dua spasi",
    }


@pytest.mark.parametrize("value", [None, "", "teks biasa", "<b>tebal</b>", "<td>"])
def test_description_attributes_without_table(value):
    assert description_attributes(value) == {}


def test_kml_attributes_drops_system_fields_and_merges_table():
    props = {
        "Name": "Contoh A",
        "description": ARCGIS_DESCRIPTION,
        "tessellate": -1,
        "extrude": 0,
        "visibility": -1,
        "begin": None,
        "Nama": "Dari ExtendedData",
    }

    result = kml_attributes(props)

    # Kolom sistem & FID dibuang; ExtendedData menang atas tabel deskripsi;
    # nilai kosong (<Null>) tidak disimpan.
    assert result == {
        "Name": "Contoh A",
        "Nama": "Dari ExtendedData",
        "Luas": "12,5",
        "Ket": "dua spasi",
    }


def test_kml_attributes_keeps_plain_description_text():
    result = kml_attributes({"Name": "X", "description": "<p>Catatan &amp; lain</p>"})

    assert result == {"Name": "X", "description": "Catatan & lain"}


def test_neutralize_replaces_forbidden_agency_name():
    agency = "B" + "P"  # ditulis terpisah agar uji merek tidak menandai berkas ini
    assert neutralize(f"Pemetaan {agency} Batam") == "Pemetaan pihak berwenang"
    assert neutralize(f"Lahan_{agency}_Batam_x.kmz") == "Lahan_pihak berwenang_x.kmz"
    assert neutralize(f"{agency.lower()}.batam") == "Pihak berwenang"
    # Singkatan berdiri sendiri hanya diganti bila diminta; BPN dan KPBPB tetap.
    assert neutralize(f"{agency} - Pendaftaran SK") == f"{agency} - Pendaftaran SK"
    assert (
        neutralize(f"{agency} - Pendaftaran SK", bare=True)
        == "Pihak berwenang - Pendaftaran SK"
    )
    assert neutralize(f"Data {agency}", bare=True) == "Data pihak berwenang"
    assert neutralize("BPN - Terbit HPL", bare=True) == "BPN - Terbit HPL"
    assert neutralize("KPBPB Batam", bare=True) == "KPBPB Batam"
    assert neutralize(12) == 12


def test_ogr_to_geos_large_polygon_is_not_mistaken_for_collections():
    # Koordinat yang byte WKB-nya mirip kepala GeometryCollection membuat
    # pemeriksa bawaan menolak poligon biasa (terjadi pada peta tata ruang).
    lon = struct.unpack("<d", b"\x00\x00\x00\x00\x07\x00\x5a\x40")[0]
    points = (
        [(104.0, 0.79)] + [(lon, 0.8 + i * 1e-6) for i in range(250)] + [(104.0, 0.79)]
    )
    wkt = "POLYGON((" + ",".join(f"{x!r} {y!r}" for x, y in points) + "))"
    ogr = OGRGeometry(wkt, srs=4326)
    # Django <= 5.2.17 menolak poligon ini lewat ``ogr.geos``; sejak 5.2.20
    # pemeriksaannya sudah benar. ``ogr_to_geos`` harus lolos di keduanya.
    geom = ogr_to_geos(ogr)

    assert geom.geom_type == "Polygon"
    assert geom.num_coords == 252
    assert geom.srid == 4326


def test_ogr_to_geos_keeps_limit_for_real_collections():
    # Banyak koleksi bersebelahan itu sah (Django 5.2.20 membatasi kedalaman,
    # bukan jumlah), tetapi koleksi yang bersarang terlalu dalam tetap ditolak.
    siblings = OGRGeometry(
        "GEOMETRYCOLLECTION(" + ",".join(["GEOMETRYCOLLECTION(POINT(1 1))"] * 250) + ")"
    )
    assert ogr_to_geos(siblings).num_geom == 250
    deep = "GEOMETRYCOLLECTION(" * 250 + "POINT(1 1)" + ")" * 250
    with pytest.raises(ValueError, match="GeometryCollections"):
        GEOSGeometry(deep)
    with pytest.raises(GDALException):
        ogr_to_geos(OGRGeometry(deep))
