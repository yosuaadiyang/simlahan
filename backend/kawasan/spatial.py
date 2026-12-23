"""Hitungan spasial Kerja Sama Kawasan.

- luas tiap kelas kawasan hutan dan "perlu HPL" di dalam lot;
- luas penguasaan lahan (Clean & Clear terukur) di dalam lot;
- kapasitas bangunan dari KDB/KLB/KDH/lantai (amplop bangunan);
- irisan wilayah perusahaan (register) dengan lot;
- ekspor batas lot / zona ke KML.
"""

import logging
import math
from decimal import ROUND_HALF_UP, Decimal
from xml.sax.saxutils import escape

from django.contrib.gis.geos import GEOSException, MultiPolygon, Polygon
from django.utils import timezone

from asetlahan.geo import area_m2
from kawasan.models import KawasanSettings, Lot, Region, Zone

logger = logging.getLogger(__name__)

ZERO = Decimal("0")
FOREST_CLASS_KEYS = ("Kode fungsi", "F_Kws", "FUNGSI", "Fungsi kawasan")
CONTROL_CLASS_KEYS = ("Keterangan lahan", "Ket_Lahan", "Status lahan")
UNKNOWN_CLASS = "Lainnya"


def _area(geom) -> Decimal:
    return area_m2(geom) or ZERO


def _polygonal(geom):
    """Bagian bidang dari hasil irisan (titik/garis dibuang)."""
    if geom is None or geom.empty:
        return None
    if isinstance(geom, (Polygon, MultiPolygon)):
        return geom
    polygons = []
    for part in geom:
        if isinstance(part, Polygon):
            polygons.append(part)
        elif isinstance(part, MultiPolygon):
            polygons.extend(part)
    return MultiPolygon(*polygons, srid=geom.srid) if polygons else None


def _valid(geom):
    if geom is None or geom.empty:
        return None
    if geom.valid:
        return geom
    try:
        repaired = geom.buffer(0)
    except GEOSException:
        return None
    return None if repaired.empty else repaired


def intersection(a, b):
    a, b = _valid(a), _valid(b)
    if a is None or b is None:
        return None
    try:
        return _polygonal(a.intersection(b))
    except GEOSException:
        logger.warning("Irisan geometri gagal dihitung.", exc_info=True)
        return None


def _class_of(properties: dict, keys, fallback: str) -> str:
    for key in keys:
        value = str((properties or {}).get(key) or "").strip()
        if value:
            return value
    return fallback or UNKNOWN_CLASS


def _overlay_features(overlays, geometry):
    from asetlahan.models import MapOverlayFeature

    return (
        MapOverlayFeature.objects.filter(overlay__in=overlays)
        .filter(geometry__intersects=geometry)
        .only("name", "geometry", "properties")
    )


def forest_overlays(config: KawasanSettings):
    from asetlahan.enums import OverlayKind
    from asetlahan.models import MapOverlay

    chosen = config.forest_overlays.filter(is_active=True)
    if chosen.exists():
        return chosen
    return MapOverlay.objects.filter(is_active=True, kind=OverlayKind.FOREST)


def control_overlays(config: KawasanSettings):
    from asetlahan.models import MapOverlay

    chosen = config.control_overlays.filter(is_active=True)
    if chosen.exists():
        return chosen
    return MapOverlay.objects.filter(is_active=True, source__icontains="penguasaan")


# Irisan lebih kecil dari ini dianggap serpihan digitasi (batas berimpit).
MIN_PART_M2 = Decimal("1")


def _significant(values: dict) -> dict:
    return {key: value for key, value in values.items() if value >= MIN_PART_M2}


def _rounded(values: dict) -> dict:
    return {
        key: float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        for key, value in sorted(values.items(), key=lambda item: -item[1])
    }


def forest_breakdown(geometry, config=None) -> tuple[dict, Decimal]:
    """Luas (m²) per kode kelas hutan di dalam ``geometry`` dan luas yang
    perlu HPL (kode kelas yang dipilih di pengaturan)."""
    config = config or KawasanSettings.load()
    classes: dict[str, Decimal] = {}
    if geometry is None or geometry.empty:
        return {}, ZERO
    for feature in _overlay_features(forest_overlays(config), geometry):
        part = intersection(geometry, feature.geometry)
        if part is None:
            continue
        key = _class_of(feature.properties, FOREST_CLASS_KEYS, feature.name).upper()
        classes[key] = classes.get(key, ZERO) + _area(part)
    classes = _significant(classes)
    need = sum(
        (value for key, value in classes.items() if key in config.need_hpl_codes),
        ZERO,
    )
    return _rounded(classes), need.quantize(Decimal("0.01"))


def control_breakdown(geometry, config=None) -> tuple[dict, Decimal]:  # noqa: C901
    """Luas penguasaan per kategori dan luas gabungan (tanpa hitung ganda)."""
    config = config or KawasanSettings.load()
    if geometry is None or geometry.empty:
        return {}, ZERO
    classes: dict[str, Decimal] = {}
    parts = []
    for feature in _overlay_features(control_overlays(config), geometry):
        part = intersection(geometry, feature.geometry)
        if part is None:
            continue
        key = _class_of(feature.properties, CONTROL_CLASS_KEYS, "")
        classes[key] = classes.get(key, ZERO) + _area(part)
        parts.append(part)
    if config.count_command_plots:
        from operasi.enums import ControlStatus
        from operasi.models import LandPlot as CommandPlot

        label = str(ControlStatus.CONTROLLED.label)
        plots = CommandPlot.objects.filter(
            control_status=ControlStatus.CONTROLLED, geometry__intersects=geometry
        ).only("geometry")
        for plot in plots:
            part = intersection(geometry, plot.geometry)
            if part is None:
                continue
            classes[label] = classes.get(label, ZERO) + _area(part)
            parts.append(part)
    total = ZERO
    if parts:
        union = parts[0]
        try:
            for part in parts[1:]:
                union = union.union(part)
            total = _area(union)
        except GEOSException:
            total = sum((_area(p) for p in parts), ZERO)
    area = _area(geometry)
    classes = _significant(classes)
    if total < MIN_PART_M2:
        total = ZERO
    return _rounded(classes), min(total, area).quantize(Decimal("0.01"))


def compute_metrics(lot: Lot, config=None, save: bool = True) -> Lot:
    config = config or KawasanSettings.load()
    geometry = lot.plot.geometry
    lot.forest_classes, lot.forest_need_hpl_m2 = forest_breakdown(geometry, config)
    lot.control_classes, lot.control_m2 = control_breakdown(geometry, config)
    lot.metrics_at = timezone.now()
    if save:
        Lot.objects.filter(pk=lot.pk).update(
            forest_classes=lot.forest_classes,
            forest_need_hpl_m2=lot.forest_need_hpl_m2,
            control_classes=lot.control_classes,
            control_m2=lot.control_m2,
            metrics_at=lot.metrics_at,
        )
    return lot


def compute_all(queryset=None) -> int:
    config = KawasanSettings.load()
    count = 0
    for lot in (queryset or Lot.objects.all()).select_related("plot"):
        compute_metrics(lot, config)
        count += 1
    return count


# --------------------------------------------------------------------------
# Amplop bangunan (KDB / KLB / KDH / lantai)
# --------------------------------------------------------------------------


def _best_match(geometry, candidates):
    """Kandidat dengan irisan terbesar terhadap ``geometry`` (atau None)."""
    best, best_size = None, ZERO
    for item in candidates:
        part = intersection(item.geometry, geometry)
        size = _area(part) if part is not None else ZERO
        if size > best_size:
            best, best_size = item, size
    return best


def assign_areas(queryset=None, overwrite: bool = False) -> int:  # noqa: C901
    """Isi wilayah & zona lot dari irisan terbesar dengan batasnya.

    Lot yang sudah punya wilayah/zona dilewati kecuali ``overwrite``."""
    regions = list(Region.objects.exclude(geometry__isnull=True))
    zones = list(Zone.objects.exclude(geometry__isnull=True))
    if not regions and not zones:
        return 0
    count = 0
    lots = (queryset if queryset is not None else Lot.objects.all()).select_related(
        "plot", "zone"
    )
    for lot in lots:
        geometry = lot.plot.geometry
        if geometry is None or geometry.empty:
            continue
        fields = []
        if zones and (overwrite or lot.zone_id is None):
            zone = _best_match(geometry, zones)
            if zone is not None and zone.pk != lot.zone_id:
                lot.zone = zone
                fields.append("zone")
        if lot.zone_id and (overwrite or lot.region_id is None):
            if lot.region_id != lot.zone.region_id:
                lot.region_id = lot.zone.region_id
                fields.append("region")
        elif regions and (overwrite or lot.region_id is None):
            region = _best_match(geometry, regions)
            if region is not None and region.pk != lot.region_id:
                lot.region = region
                fields.append("region")
        if fields:
            Lot.objects.filter(pk=lot.pk).update(
                **{name: getattr(lot, name) for name in fields}
            )
            count += 1
    return count


def dissolve(geometries):
    """Gabungan beberapa bidang menjadi satu batas (celah digitasi tipis di
    antara lot yang berimpit ditutup); None bila tidak ada bidang."""
    from asetlahan.geo import as_multipolygon

    parts = [g for g in (_valid(item) for item in geometries) if g is not None]
    if not parts:
        return None
    flat = [p for g in parts for p in (g if isinstance(g, MultiPolygon) else [g])]
    # ±3 m: cukup menutup serpihan antar-lot tanpa menelan jalan/sungai.
    gap = 0.00003
    try:
        merged = MultiPolygon(*flat, srid=4326).buffer(gap, 2).buffer(-gap, 2)
        merged = merged.simplify(0.00001, preserve_topology=True)
    except GEOSException:
        logger.warning("Gabungan batas gagal dihitung.", exc_info=True)
        return None
    merged = _polygonal(merged)
    return as_multipolygon(merged) if merged is not None else None


def area_shapes(items, lots, key) -> list[tuple]:
    """(wilayah/zona, batas) untuk peta: batas resmi, atau gabungan lot-nya
    bila batas belum digambar. Yang tanpa keduanya dilewati."""
    groups: dict[int, list] = {}
    for lot in lots:
        value = getattr(lot, key)
        if value is not None:
            groups.setdefault(value, []).append(lot.plot.geometry)
    result = []
    for item in items:
        shape = item.geometry or dissolve(groups.get(item.pk, []))
        if shape is not None and not shape.empty:
            result.append((item, shape))
    return result


def work_boundary(config=None):
    """Lapisan batas wilayah kerja (dipilih di pengaturan atau dikenali dari
    namanya); None bila belum ada."""
    from asetlahan.models import MapOverlay

    config = config or KawasanSettings.load()
    if config.boundary_overlay_id and config.boundary_overlay.is_active:
        return config.boundary_overlay
    return MapOverlay.objects.filter(
        is_active=True, name__icontains="Batas Kawasan"
    ).first()


def envelope(area, land_use) -> dict | None:
    """Kapasitas bangunan indikatif dari ketentuan peruntukan.

    - lantai dari KLB/KDB, dibatasi maksimum lantai (minimal 1);
    - tapak = luas × KDB; GFA = luas × KLB, efektif = min(GFA, tapak × lantai);
    - tinggi = lantai × tinggi per lantai; RTH minimum = luas × KDH.
    """
    if land_use is None or not area:
        return None
    area = Decimal(area)
    kdb, klb, kdh = land_use.kdb, land_use.klb, land_use.kdh
    if kdb > 0 and klb > 0:
        floors_by_klb = math.floor(klb / (kdb / 100))
    else:
        floors_by_klb = 0
    floors = max(1, min(land_use.max_floors, floors_by_klb or 1))
    footprint = area * kdb / 100
    gfa = area * klb
    gfa_effective = min(gfa, footprint * floors)
    height = Decimal(floors) * land_use.floor_height_m
    rth = area * kdh / 100

    def q(value):
        return value.quantize(Decimal("1"), rounding=ROUND_HALF_UP)

    return {
        "kdb": float(kdb),
        "klb": float(klb),
        "kdh": float(kdh),
        "gsb": float(land_use.gsb_m),
        "max_floors": land_use.max_floors,
        "floor_height": float(land_use.floor_height_m),
        "floors_by_klb": floors_by_klb,
        "floors": floors,
        "limited_by_height": floors_by_klb > land_use.max_floors,
        "footprint_m2": float(q(footprint)),
        "gfa_m2": float(q(gfa)),
        "gfa_effective_m2": float(q(gfa_effective)),
        "height_m": float(height.quantize(Decimal("0.1"))),
        "rth_min_m2": float(q(rth)),
        "building_w": land_use.building_width_m,
        "building_d": land_use.building_depth_m,
    }


# --------------------------------------------------------------------------
# Register perusahaan
# --------------------------------------------------------------------------


def register_lot_areas(register) -> list[tuple[Lot, Decimal]]:
    """Lot yang tercakup register beserta luas irisannya (m²)."""
    if register.geometry is not None and not register.geometry.empty:
        lots = Lot.objects.filter(
            plot__geometry__intersects=register.geometry
        ).select_related("plot")
        result = []
        for lot in lots:
            part = intersection(register.geometry, lot.plot.geometry)
            size = _area(part) if part is not None else ZERO
            if size > 0:
                result.append((lot, size))
        return sorted(result, key=lambda item: item[0].code)
    return [
        (lot, lot.area_m2)
        for lot in register.lots.select_related("plot").order_by("plot__code")
    ]


def register_area(register) -> Decimal:
    if register.geometry is not None and not register.geometry.empty:
        return _area(register.geometry)
    return sum((size for _lot, size in register_lot_areas(register)), ZERO)


# --------------------------------------------------------------------------
# KML
# --------------------------------------------------------------------------


def _ring(ring) -> str:
    return " ".join(f"{x:.7f},{y:.7f},0" for x, y, *_rest in ring.coords)


def _kml_polygon(polygon: Polygon) -> str:
    inner = "".join(
        f"<innerBoundaryIs><LinearRing><coordinates>{_ring(ring)}</coordinates>"
        "</LinearRing></innerBoundaryIs>"
        for ring in list(polygon)[1:]
    )
    return (
        "<Polygon><outerBoundaryIs><LinearRing><coordinates>"
        f"{_ring(polygon.exterior_ring)}</coordinates></LinearRing>"
        f"</outerBoundaryIs>{inner}</Polygon>"
    )


def _kml_geometry(geom) -> str:
    geom = geom.transform(4326, clone=True) if geom.srid and geom.srid != 4326 else geom
    polygons = [geom] if isinstance(geom, Polygon) else list(geom)
    body = "".join(_kml_polygon(p) for p in polygons if isinstance(p, Polygon))
    return f"<MultiGeometry>{body}</MultiGeometry>" if len(polygons) > 1 else body


def _hex_to_kml(color: str, alpha: str) -> str:
    color = (color or "#8c9aa8").lstrip("#")
    if len(color) != 6:
        color = "8c9aa8"
    return f"{alpha}{color[4:6]}{color[2:4]}{color[0:2]}"


def kml_document(name: str, placemarks: list[dict]) -> str:
    """``placemarks``: dict name, geometry, color, rows (list label/nilai)."""
    styles, marks = [], []
    for index, mark in enumerate(placemarks):
        geom = mark.get("geometry")
        if geom is None or geom.empty:
            continue
        style = f"s{index}"
        styles.append(
            f'<Style id="{style}"><LineStyle><color>'
            f"{_hex_to_kml(mark.get('color'), 'ff')}</color><width>2</width></LineStyle>"
            f"<PolyStyle><color>{_hex_to_kml(mark.get('color'), '55')}</color>"
            "</PolyStyle></Style>"
        )
        rows = "".join(
            f'<Data name="{escape(str(label))}"><value>{escape(str(value))}</value></Data>'
            for label, value in mark.get("rows", [])
            if value not in (None, "")
        )
        marks.append(
            f"<Placemark><name>{escape(mark['name'])}</name>"
            f"<styleUrl>#{style}</styleUrl><ExtendedData>{rows}</ExtendedData>"
            f"{_kml_geometry(geom)}</Placemark>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>'
        f"<name>{escape(name)}</name>{''.join(styles)}{''.join(marks)}"
        "</Document></kml>"
    )
