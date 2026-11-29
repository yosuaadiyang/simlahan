"""Impor lot kawasan dari berkas KMZ/KML lot atau lapisan referensi.

Sumber: berkas lot (mis. ekspor ArcGIS "Lot Rempang.kmz") atau lapisan
referensi yang sudah dimuat ``impor_peta_rempang``. Poligon dengan peruntukan
dan nomor sub-lot yang sama digabung menjadi satu lot. Kode lahan dibuat dari
awalan + nomor sub-lot sehingga impor ulang memperbarui lot yang sama.

Lot baru dibuat tertutup dan tidak tampil di portal; petugas membukanya untuk
LoI dari peta kawasan. Lot yang sudah ada hanya diperbarui batas, luas, dan
atributnya; status, investor, dan tahap kerja sama tidak disentuh.
"""

import re
from collections import OrderedDict
from dataclasses import dataclass, field

from django.contrib.gis.geos import MultiPolygon, Polygon
from django.db import transaction
from django.utils.text import slugify

from alokasi import enums as alokasi_enums
from alokasi.models import LandPlot
from asetlahan import geo
from kawasan import spatial
from kawasan.models import LandUse, Lot

USE_KEYS = ("Peruntukan", "LOT_REMPAN", "Lot", "Name", "name")
SUB_KEYS = ("Sub-lot", "SUB_LOT", "Sublot", "Sub lot", "No. lot")
ISLAND_KEYS = ("Pulau", "NAMPUL", "Nama_Pulau")
FREE_ZONE_KEYS = ("Wilayah", "Status kawasan bebas", "KPBPB")
MAX_CODE = 32

# Peruntukan di data lot → peruntukan bawaan modul (nama huruf kecil).
USE_ALIASES = {
    "permukiman": "Permukiman",
    "industri": "Industri",
    "pariwisata": "Pariwisata",
    "komersial": "Komersial",
    "komersial & spu": "Campuran",
    "agrikultur": "Agrikultur",
    "sae (plts)": "Energi (PLTS)",
    "res (plts)": "Energi (PLTS)",
    "plts": "Energi (PLTS)",
    "pelabuhan": "Pelabuhan & Logistik",
    "kesehatan & budaya": "Fasilitas Umum",
    "taman buru": "RTH / Konservasi",
}


class LotImportError(ValueError):
    pass


@dataclass
class LotRow:
    code: str
    name: str
    use: str
    sublot: str
    island: str
    free_zone: str
    polygons: list = field(default_factory=list)

    @property
    def geometry(self) -> MultiPolygon:
        merged = self.polygons[0]
        for item in self.polygons[1:]:
            merged = merged.union(item)
        return geo.as_multipolygon(merged.buffer(0) if not merged.valid else merged)


def _get(props: dict, keys) -> str:
    lowered = {str(k).strip().lower(): v for k, v in props.items()}
    for key in keys:
        value = lowered.get(key.lower())
        if value not in (None, ""):
            return " ".join(str(value).split())
    return ""


def _polygons(geom) -> list:
    if isinstance(geom, Polygon):
        return [geom]
    if hasattr(geom, "__iter__"):
        return [g for item in geom for g in _polygons(item)]
    return []


ACRONYMS = {"SPU", "PLTS", "SAE", "RES", "KEK", "KPBPB", "RTH", "HPL"}


def _pretty(raw: str) -> str:
    """Huruf judul, singkatan tetap kapital ("KOMERSIAL & SPU" → "Komersial & SPU")."""
    words = []
    for word in raw.split():
        bare = word.strip("()")
        words.append(word.upper() if bare.upper() in ACRONYMS else word.capitalize())
    return " ".join(words)


def _use_name(raw: str) -> str:
    key = raw.strip().lower()
    if key in USE_ALIASES:
        return USE_ALIASES[key]
    if re.match(r"pelabuhan\b", key):
        return USE_ALIASES["pelabuhan"]
    return _pretty(raw.strip())


def _code(prefix: str, sublot: str, use: str, key: tuple, used: dict) -> str:
    """Kode lahan unik per (peruntukan, sub-lot); stabil antar-impor."""
    base = slugify(sublot).upper() or slugify(use).upper() or "LOT"
    code = f"{prefix}{base}"[:MAX_CODE]
    if used.get(code, key) != key:
        # Nomor sub-lot sama di peruntukan berbeda: bedakan dengan peruntukan.
        code = f"{prefix}{base}-{slugify(use).upper()}"[:MAX_CODE]
    number = 2
    candidate = code
    while used.get(candidate, key) != key:
        candidate = f"{code[: MAX_CODE - 4]}-{number}"
        number += 1
    used[candidate] = key
    return candidate


def group_features(features, prefix: str = "KR-") -> list[LotRow]:
    """Kelompokkan fitur (nama, geometri, atribut) per peruntukan + sub-lot."""
    rows: "OrderedDict[tuple, LotRow]" = OrderedDict()
    used: dict = {}
    for name, geom, props in features:
        polygons = _polygons(geom)
        if not polygons:
            continue
        use = _get(props, USE_KEYS) or name or ""
        sublot = _get(props, SUB_KEYS)
        key = (use.lower(), sublot.lower())
        row = rows.get(key)
        if row is None:
            title = f"{_pretty(use)} · lot {sublot}" if sublot else _pretty(use)
            row = LotRow(
                code=_code(prefix, sublot, use.lower(), key, used),
                name=title[:255],
                use=_use_name(use) if use else "",
                sublot=sublot[:32],
                island=_get(props, ISLAND_KEYS)[:100],
                free_zone=_get(props, FREE_ZONE_KEYS)[:100],
            )
            rows[key] = row
        for polygon in polygons:
            if polygon.srid is None:
                polygon.srid = 4326
            row.polygons.append(polygon)
    if not rows:
        raise LotImportError("Tidak ada poligon lot di dalam sumber.")
    return list(rows.values())


def read_file(data: bytes, filename: str, prefix: str = "KR-") -> list[LotRow]:
    from asetlahan.importers import AssetImportError, read_overlay_features

    try:
        features = read_overlay_features(data, filename)
    except AssetImportError as error:
        raise LotImportError(str(error))
    return group_features(features, prefix)


def read_overlay(overlay, prefix: str = "KR-") -> list[LotRow]:
    features = [
        (f.name, f.geometry, f.properties or {}) for f in overlay.features.all()
    ]
    return group_features(features, prefix)


def _land_use(name: str, cache: dict):
    if not name:
        return None
    key = name.lower()
    if key not in cache:
        use = LandUse.objects.filter(name__iexact=name).first()
        if use is None:
            use = LandUse.objects.create(name=name[:100])
        cache[key] = use
    return cache[key]


@transaction.atomic
def apply(rows: list[LotRow]) -> dict:
    created = updated = 0
    uses: dict = {}
    lots = []
    for row in rows:
        geometry = row.geometry
        if geometry is None:
            continue
        area = geo.area_m2(geometry)
        land_use = _land_use(row.use, uses)
        plot = LandPlot.objects.filter(code=row.code).first()
        if plot is None:
            plot = LandPlot(
                code=row.code,
                status=alokasi_enums.PlotStatus.CLOSED,
                is_published=False,
                offer_allocation=True,
            )
            created += 1
        else:
            updated += 1
        plot.name = row.name
        plot.geometry = geometry
        plot.area_m2 = area
        plot.zoning = (land_use.name if land_use else row.use)[:255]
        plot.save()
        lot, _ = Lot.objects.get_or_create(plot=plot)
        lot.sublot = row.sublot
        lot.island = row.island
        lot.free_zone_status = row.free_zone
        if land_use is not None:
            lot.land_use = land_use
        lot.save()
        lots.append(lot.pk)
    queryset = Lot.objects.filter(pk__in=lots)
    assigned = spatial.assign_areas(queryset)
    spatial.compute_all(queryset)
    return {"created": created, "updated": updated, "assigned": assigned}
