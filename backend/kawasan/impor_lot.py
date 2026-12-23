"""Impor lot kawasan dari berkas KMZ/KML lot atau lapisan referensi.

Sumber: berkas lot (mis. ekspor ArcGIS "Lot Rempang.kmz") atau lapisan
referensi yang sudah dimuat ``impor_peta_rempang``. Poligon dengan peruntukan
dan nomor sub-lot yang sama digabung menjadi satu lot. Kode lahan dibuat dari
awalan + nomor sub-lot sehingga impor ulang memperbarui lot yang sama.

Kode lot berpola "KR 1.5.9" (wilayah.zona.lot) sekaligus mengisi wilayah dan
zonanya; wilayah/zona yang belum ada dibuat otomatis. Lot lama yang bidangnya
sama diperbarui walau kodenya berubah, sehingga tidak ada lot ganda.

Lot baru dibuat tertutup dan tidak tampil di portal; petugas membukanya untuk
LoI dari peta kawasan. Lot yang sudah ada hanya diperbarui batas, luas, dan
atributnya; status, investor, dan tahap kerja sama tidak disentuh.
"""

import re
from collections import OrderedDict
from dataclasses import dataclass, field

from django.contrib.gis.geos import GEOSException, MultiPolygon, Polygon
from django.db import transaction
from django.utils.text import slugify

from alokasi import enums as alokasi_enums
from alokasi.models import LandPlot
from asetlahan import geo
from kawasan import spatial
from kawasan.models import LandUse, Lot, Region, Zone

USE_KEYS = ("Peruntukan", "LOT_REMPAN", "Lot", "Name", "name")
SUB_KEYS = ("Sub-lot", "SUB_LOT", "Sublot", "Sub lot", "No. lot")
ISLAND_KEYS = ("Pulau", "NAMPUL", "Nama_Pulau")
FREE_ZONE_KEYS = ("Wilayah", "Status kawasan bebas", "KPBPB")
CODE_KEYS = (
    "Kode lot",
    "Kode_lot",
    "KODELOT",
    "Kode",
    "KODE_LOT",
    "Lot",
    "Name",
    "name",
)
# "KR 1.5.9", "KR-1.05.09A", "1.5.9" → wilayah 1, zona 5, lot 9.
CODE_PATTERN = re.compile(
    r"^\s*(?:[A-Za-z]{1,4}[\s._-]*)?(\d{1,2})\.(\d{1,3})\.([0-9A-Za-z][0-9A-Za-z-]{0,7})\s*$"
)
# Bagian luas yang harus sama agar bidang dianggap lot yang sama.
SAME_LOT_SHARE = 0.85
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
    region_no: int | None = None
    zone_no: int | None = None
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


def parse_code(*candidates) -> tuple[int, int, str] | None:
    """(wilayah, zona, nomor lot) dari kode berpola wilayah.zona.lot."""
    for value in candidates:
        match = CODE_PATTERN.match(str(value or ""))
        if match:
            region, zone, lot = match.groups()
            return int(region), int(zone), lot.upper()
    return None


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
        parsed = parse_code(
            name, *[_get(props, (code_key,)) for code_key in CODE_KEYS + SUB_KEYS]
        )
        use = _get(props, USE_KEYS)
        if not use or parse_code(use):
            use = "" if parsed else (name or "")
        sublot = parsed[2] if parsed else _get(props, SUB_KEYS)
        key = parsed or (use.lower(), sublot.lower())
        row = rows.get(key)
        if row is None:
            label = _pretty(use) or "Lot"
            title = f"{label} · lot {sublot}" if sublot else label
            number = f"{parsed[0]}.{parsed[1]}.{parsed[2]}" if parsed else ""
            row = LotRow(
                code=(
                    f"{prefix}{number}"[:MAX_CODE]
                    if parsed
                    else _code(prefix, sublot, use.lower(), key, used)
                ),
                name=title[:255],
                use=_use_name(use) if use else "",
                sublot=sublot[:32],
                island=_get(props, ISLAND_KEYS)[:100],
                free_zone=_get(props, FREE_ZONE_KEYS)[:100],
                region_no=parsed[0] if parsed else None,
                zone_no=parsed[1] if parsed else None,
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


def _share(a, b) -> float:
    """Bagian luas yang sama dari dua bidang (irisan / gabungan)."""
    try:
        common = a.intersection(b).area
        union = a.area + b.area - common
    except GEOSException:
        return 0.0
    return common / union if union else 0.0


def _find_plot(row: LotRow, geometry, taken: set):
    """Lahan untuk baris impor: kode yang sama, atau lot kawasan yang bidangnya
    nyaris sama (kode sumber berubah dari satu berkas ke berkas lain)."""
    plot = LandPlot.objects.filter(code=row.code).first()
    if plot is not None:
        return plot
    candidates = LandPlot.objects.filter(
        kawasan__isnull=False, geometry__intersects=geometry
    ).exclude(pk__in=taken)
    best, best_share = None, SAME_LOT_SHARE
    for candidate in candidates:
        share = _share(candidate.geometry, geometry)
        if share >= best_share:
            best, best_share = candidate, share
    return best


def _can_rename(plot) -> bool:
    """Kode hanya diganti selama lahannya belum pernah dipakai siapa pun."""
    return (
        plot.status == alokasi_enums.PlotStatus.CLOSED
        and not plot.is_published
        and not plot.investment_requests.exists()
        and not plot.applications.exists()
    )


def _region(number: int, cache: dict, counts: dict) -> Region:
    if number not in cache:
        cache[number], created = Region.objects.get_or_create(
            code=f"W{number}", defaults={"name": f"Wilayah {number}", "order": number}
        )
        counts["regions"] += int(created)
    return cache[number]


def _zone(region: Region, region_no: int, number: int, cache: dict, counts: dict):
    key = (region_no, number)
    if key not in cache:
        cache[key], created = Zone.objects.get_or_create(
            code=f"{region_no}.{number:02d}",
            defaults={"name": f"Zona {number}", "region": region},
        )
        counts["zones"] += int(created)
    return cache[key]


def preview(rows: list[LotRow]) -> dict:
    """Ringkasan impor tanpa menyimpan apa pun."""
    taken: set = set()
    items, created = [], 0
    for row in rows:
        geometry = row.geometry
        if geometry is None:
            continue
        plot = _find_plot(row, geometry, taken)
        if plot is None:
            created += 1
        else:
            taken.add(plot.pk)
        items.append(
            {
                "code": row.code,
                "name": row.name,
                "use": row.use,
                "area_m2": float(geo.area_m2(geometry) or 0),
                "action": "baru" if plot is None else "perbarui",
                "existing": plot.code if plot is not None else "",
                "area": (
                    f"Wilayah {row.region_no}, Zona {row.zone_no}"
                    if row.region_no is not None
                    else ""
                ),
            }
        )
    return {"items": items, "created": created, "updated": len(items) - created}


@transaction.atomic
def apply(rows: list[LotRow]) -> dict:  # noqa: C901
    counts = {"created": 0, "updated": 0, "regions": 0, "zones": 0}
    uses: dict = {}
    regions: dict = {}
    zones: dict = {}
    taken: set = set()
    lots = []
    for row in rows:
        geometry = row.geometry
        if geometry is None:
            continue
        area = geo.area_m2(geometry)
        land_use = _land_use(row.use, uses)
        plot = _find_plot(row, geometry, taken)
        if plot is None:
            plot = LandPlot(
                code=row.code,
                status=alokasi_enums.PlotStatus.CLOSED,
                is_published=False,
                offer_allocation=True,
            )
            counts["created"] += 1
        else:
            counts["updated"] += 1
            if plot.code != row.code and _can_rename(plot):
                plot.code = row.code
        plot.name = row.name
        plot.geometry = geometry
        # Luas lahan yang sudah terikat permohonan/alokasi/sewa tidak berubah.
        if plot.status not in alokasi_enums.BOUND_PLOT_STATUSES:
            plot.area_m2 = area
        if land_use is not None or row.use:
            plot.zoning = (land_use.name if land_use else row.use)[:255]
        plot.save()
        taken.add(plot.pk)
        lot, _ = Lot.objects.get_or_create(plot=plot)
        lot.sublot = row.sublot
        lot.island = row.island or lot.island
        lot.free_zone_status = row.free_zone or lot.free_zone_status
        if land_use is not None:
            lot.land_use = land_use
        if row.region_no is not None:
            lot.region = _region(row.region_no, regions, counts)
            lot.zone = _zone(lot.region, row.region_no, row.zone_no, zones, counts)
        lot.save()
        lots.append(lot.pk)
    queryset = Lot.objects.filter(pk__in=lots)
    counts["assigned"] = spatial.assign_areas(queryset)
    spatial.compute_all(queryset)
    return counts


# --------------------------------------------------------------------------
# Batas wilayah / zona
# --------------------------------------------------------------------------

AREA_CODE_KEYS = ("Kode", "Kode zona", "Kode_zona", "Kode wilayah", "Kode_wil", "No")
AREA_NAME_KEYS = ("Nama", "Nama zona", "Nama wilayah", "Zona", "Wilayah", "Name")
AREA_REGION_KEYS = ("Wilayah", "Kode wilayah", "Kode_wil", "WILAYAH")


@dataclass
class AreaRow:
    code: str
    name: str
    region: str
    polygons: list = field(default_factory=list)

    @property
    def geometry(self) -> MultiPolygon | None:
        return spatial.dissolve(self.polygons)


def read_areas(data: bytes, filename: str, target: str) -> list[AreaRow]:
    """Batas wilayah/zona dari berkas; poligon bernama sama digabung."""
    from asetlahan.importers import AssetImportError, read_overlay_features

    if target not in ("wilayah", "zona"):
        raise LotImportError("Pilih jenis batas: wilayah atau zona.")
    try:
        features = read_overlay_features(data, filename)
    except AssetImportError as error:
        raise LotImportError(str(error))
    rows: "OrderedDict[str, AreaRow]" = OrderedDict()
    for index, (name, geom, props) in enumerate(features, start=1):
        polygons = _polygons(geom)
        if not polygons:
            continue
        code = _get(props, AREA_CODE_KEYS)
        title = _get(props, AREA_NAME_KEYS) or name or code
        if not title:
            raise LotImportError(f"Bidang ke-{index} tidak punya nama atau kode.")
        key = (code or title).lower()
        row = rows.setdefault(
            key,
            AreaRow(
                code=(code or slugify(title).upper())[:16],
                name=title[:255],
                region=_get(props, AREA_REGION_KEYS) if target == "zona" else "",
            ),
        )
        row.polygons.extend(polygons)
    if not rows:
        raise LotImportError("Tidak ada poligon batas di dalam berkas.")
    return list(rows.values())


def _find_area(model, row: AreaRow):
    return (
        model.objects.filter(code__iexact=row.code).first()
        or model.objects.filter(name__iexact=row.name).first()
    )


def _area_region(row: AreaRow, geometry):
    """Wilayah sebuah zona: dari atribut berkas, atau dari letaknya."""
    if row.region:
        region = (
            Region.objects.filter(code__iexact=row.region).first()
            or Region.objects.filter(name__iexact=row.region).first()
        )
        if region is not None:
            return region
    return spatial._best_match(
        geometry, list(Region.objects.exclude(geometry__isnull=True))
    )


def preview_areas(rows: list[AreaRow], target: str) -> dict:
    model = Zone if target == "zona" else Region
    items = []
    for row in rows:
        existing = _find_area(model, row)
        items.append(
            {
                "code": row.code,
                "name": row.name,
                "use": "",
                "area_m2": float(geo.area_m2(row.geometry) or 0),
                "action": "baru" if existing is None else "perbarui",
                "existing": existing.code if existing is not None else "",
                "area": row.region,
            }
        )
    created = sum(1 for item in items if item["action"] == "baru")
    return {"items": items, "created": created, "updated": len(items) - created}


@transaction.atomic
def apply_areas(rows: list[AreaRow], target: str) -> dict:
    model = Zone if target == "zona" else Region
    created = updated = 0
    for order, row in enumerate(rows, start=1):
        geometry = row.geometry
        if geometry is None:
            continue
        item = _find_area(model, row)
        if item is None:
            item = model(code=row.code, name=row.name)
            if model is Region:
                item.order = order
            created += 1
        else:
            updated += 1
        item.geometry = geometry
        if model is Zone:
            region = _area_region(row, geometry) or (
                item.region if item.region_id else None
            )
            if region is None:
                raise LotImportError(
                    f"Wilayah untuk zona {row.name} tidak dikenali. Impor batas "
                    "wilayah dulu, atau isi kolom Wilayah di berkasnya."
                )
            item.region = region
        item.save()
    spatial.assign_areas()
    return {"created": created, "updated": updated}
