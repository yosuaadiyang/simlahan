"""Native map controls exchange WGS84 GeoJSON, independent of web widgets."""

import copy
import json
from types import MethodType

from django.contrib.gis.forms import GeometryField
from django.contrib.gis.geos import GEOSGeometry

INVALID = (
    "Batas atau lokasi tidak sah. Pastikan garis tidak bersilangan, "
    "lubang berada di dalam bidang, dan koordinat berada di wilayah peta."
)


def _clean_geometry(form):
    data = form._native_geometry_clean()
    if data is None:
        data = form.cleaned_data
    for name, value in list(data.items()):
        if name not in form._native_geometry_fields or name not in form.changed_data:
            continue
        if not isinstance(value, GEOSGeometry) or value.empty:
            continue
        geographic = value.clone()
        if geographic.srid and geographic.srid != 4326:
            geographic.transform(4326)
        west, south, east, north = geographic.extent
        if not value.valid or not (
            -180 <= west <= east <= 180 and -90 <= south <= north <= 90
        ):
            form.add_error(name, INVALID)
            data.pop(name, None)
    return data


def geometry_json(value):
    if isinstance(value, GEOSGeometry):
        value = value.clone()
        if value.srid and value.srid != 4326:
            value.transform(4326)
    return json.loads(value.geojson)


def prepare_form(form):
    if hasattr(form, "_native_geometry_fields"):
        return form
    names = [
        name for name, field in form.fields.items() if isinstance(field, GeometryField)
    ]
    if not names:
        return form
    for name in names:
        # Django's OSM widgets otherwise treat submitted GeoJSON as EPSG:3857.
        # Copy only this form's widget; browser forms retain their own map CRS.
        widget = copy.copy(form.fields[name].widget)
        widget.map_srid = 4326
        form.fields[name].widget = widget
    form._native_geometry_fields = names
    form._native_geometry_clean = form.clean
    form.clean = MethodType(_clean_geometry, form)
    return form


def prepare_formsets(formsets):
    for formset in formsets:
        for form in formset.forms:
            prepare_form(form)
