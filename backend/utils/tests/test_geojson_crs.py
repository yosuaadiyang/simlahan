"""Audit F-005: anggota ``crs`` GeoJSON tidak pernah diteruskan ke GDAL
(definisi CRS eksternal = SSRF), di semua titik baca GeoJSON."""

import json
from unittest import mock

import pytest
from django import forms

from utils import geometry

SQUARE = {
    "type": "Polygon",
    "coordinates": [
        [[104.1, 0.8], [104.101, 0.8], [104.101, 0.801], [104.1, 0.801], [104.1, 0.8]]
    ],
}
LINK_CRS = {"type": "link", "properties": {"href": "http://169.254.169.254/crs"}}
URL_NAME_CRS = {"type": "name", "properties": {"name": "http://contoh.invalid/x"}}


def _spy():
    """Catat setiap masukan GEOSGeometry (jalur GDAL untuk teks GeoJSON)."""
    from django.contrib.gis.geos import GEOSGeometry

    real = GEOSGeometry.__init__
    seen = []

    def record(self, geo_input, *args, **kwargs):
        seen.append(geo_input)
        return real(self, geo_input, *args, **kwargs)

    return seen, mock.patch.object(GEOSGeometry, "__init__", record)


@pytest.mark.parametrize(
    "name, srid",
    [
        ("EPSG:32648", 32648),
        ("urn:ogc:def:crs:EPSG::4326", 4326),
        ("urn:ogc:def:crs:OGC:1.3:CRS84", 4326),
    ],
)
def test_named_epsg_crs_is_read_without_gdal(name, srid):
    data = dict(SQUARE, crs={"type": "name", "properties": {"name": name}})
    seen, patch = _spy()
    with patch:
        geom = geometry.geos_from_geojson(json.dumps(data))
    assert geom.srid == srid
    assert all("crs" not in str(value) for value in seen)


@pytest.mark.parametrize("crs", [LINK_CRS, URL_NAME_CRS, "EPSG:4326"])
def test_other_crs_forms_are_rejected(crs):
    with pytest.raises(ValueError):
        geometry.geos_from_geojson(dict(SQUARE, crs=crs))


def test_nested_collection_crs_is_dropped():
    data = {
        "type": "GeometryCollection",
        "geometries": [dict(SQUARE, crs=LINK_CRS)],
    }
    seen, patch = _spy()
    with patch:
        geom = geometry.geos_from_geojson(data)
    assert geom.srid == 4326
    assert all("crs" not in str(value) for value in seen)


def test_parse_geometry_accepts_wkt_and_geojson():
    assert geometry.parse_geometry("POINT (104 1)", srid=4326).srid == 4326
    assert geometry.parse_geometry(json.dumps(SQUARE), srid=4326).area > 0
    with pytest.raises(ValueError):
        geometry.parse_geometry(json.dumps(dict(SQUARE, crs=LINK_CRS)))


@pytest.mark.django_db
def test_public_investment_drawing_drops_crs():
    from alokasi.investment_forms import _load_geojson

    seen, patch = _spy()
    with patch:
        geom = _load_geojson(json.dumps(dict(SQUARE, crs=LINK_CRS)))
    assert geom.srid == 4326 and geom.geom_type == "MultiPolygon"
    assert all("crs" not in str(value) for value in seen)
    with pytest.raises(forms.ValidationError):
        _load_geojson("bukan json")


def test_asset_geojson_import_ignores_feature_crs():
    from asetlahan.importers import _geojson_features

    data = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {},
                "geometry": dict(SQUARE, crs=LINK_CRS),
            }
        ],
    }
    from asetlahan.importers import AssetImportError

    with pytest.raises(AssetImportError):
        list(_geojson_features(json.dumps(data).encode()))
    data["features"][0]["geometry"] = SQUARE
    assert len(list(_geojson_features(json.dumps(data).encode()))) == 1


def test_django_blocks_external_crs_in_geosgeometry():
    """Django 5.2.20+: GEOSGeometry menolak crs eksternal (jalur formulir & API)."""
    from django.contrib.gis.geos import GEOSGeometry
    from django.core.exceptions import SuspiciousOperation

    with pytest.raises(SuspiciousOperation):
        GEOSGeometry(json.dumps(dict(SQUARE, crs=LINK_CRS)))
