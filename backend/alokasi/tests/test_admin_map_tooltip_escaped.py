"""Nama/kode lahan dari basis data dirender sebagai HTML oleh tooltip Leaflet,
jadi harus di-escape (nama lahan bisa diisi dari impor KML/GeoJSON)."""

import re
from pathlib import Path

from django.conf import settings

SCRIPTS = {
    "alokasi/static/alokasi/admin_investasi.js": "plot.code",
    "operasi/static/operasi/komando.js": "f.properties.code",
}


def test_tooltips_with_database_text_are_escaped():
    for path, expression in SCRIPTS.items():
        source = (Path(settings.BASE_DIR) / path).read_text()
        assert "function escapeHtml" in source, path
        for call in re.findall(r"bindTooltip\(([^,]+)", source):
            if expression in call:
                assert call.startswith("escapeHtml("), (path, call)
