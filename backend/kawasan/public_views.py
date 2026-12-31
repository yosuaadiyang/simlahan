"""Halaman portal Kerja Sama Kawasan (/portal/kawasan/…)."""

import hashlib
import json
import math
import re

from django import forms
from django.conf import settings
from django.contrib.gis.geos import MultiPolygon
from django.core.cache import cache
from django.db.models import Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify
from django.utils.translation import get_language
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from alokasi import enums as alokasi_enums
from alokasi.models import InvestmentRequest, LandPlot
from asetlahan.geo import display_feature
from kawasan import enums, loi, native, services, spatial
from kawasan.models import KawasanSettings, LandUse, Lot, Region, Stage, Zone
from kawasan.templatetags.kawasan_tags import kawasan_progress
from utils.native import is_native
from utils.official_sources import disclaimer_text

MAX_KML_LOTS = 50
CODE_SPLIT = re.compile(r"[\s,;]+")


def _visible_plots(user=None):
    """Lahan yang tampil di peta publik: terbit di portal, atau lot kawasan
    yang boleh terlihat publik. Petugas kawasan melihat semua lot."""
    visible = Q(is_published=True) | Q(pk__in=services.public_lots().values("plot"))
    if user is not None and services.can_view(user):
        visible |= Q(kawasan__isnull=False)
    return (
        LandPlot.objects.filter(visible)
        .exclude(geometry__isnull=True)
        .select_related("kawasan__region", "kawasan__zone", "kawasan__land_use")
    )


def _lot_of(plot):
    try:
        return plot.kawasan
    except Lot.DoesNotExist:
        return None


def _ha(value) -> str:
    return f"{(value or 0) / 10000:.2f}".replace(".", ",")


def _plot_mark(plot) -> dict:
    lot = _lot_of(plot)
    use = lot.land_use if lot is not None and lot.land_use_id else None
    rows = [
        (_("Kode"), plot.code),
        (_("Nama"), lot.display_name if lot else plot.name),
        (_("Wilayah"), lot.region.name if lot and lot.region_id else ""),
        (_("Zona"), str(lot.zone) if lot and lot.zone_id else ""),
        (_("Peruntukan"), use.name if use else plot.zoning),
        (_("Kecamatan"), plot.district),
        (_("Kelurahan"), plot.village),
        (_("Luas (ha)"), _ha(plot.area_m2)),
    ]
    return {
        "name": f"{plot.code} {lot.display_name if lot else plot.name}".strip(),
        "geometry": plot.geometry,
        "color": use.color if use else enums.UNFILLED_COLOR,
        "rows": rows,
    }


def _kml_response(name: str, placemarks: list[dict], filename: str):
    if not placemarks:
        raise Http404
    body = spatial.kml_document(name, placemarks)
    response = HttpResponse(body, content_type="application/vnd.google-earth.kml+xml")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


# --------------------------------------------------------------------------
# Peta kawasan layar penuh
# --------------------------------------------------------------------------

# Data peta ikut berubah begitu salah satu data ini berubah (utils.realtime);
# batas waktunya menjaga perubahan massal yang tidak memicu sinyal.
PUBLIC_TOPICS = (
    "kawasan.lot",
    "kawasan.zone",
    "kawasan.region",
    "kawasan.landuse",
    "kawasan.kawasansettings",
    "alokasi.landplot",
    "alokasi.investmentrequest",
    "asetlahan.mapoverlay",
)
PUBLIC_CACHE_SECONDS = 60


def _center(geometry):
    point = geometry.point_on_surface
    return [round(point.x, 6), round(point.y, 6)]


def _plot_public_status(plot) -> str:
    """Status publik lahan terbit yang bukan lot kawasan."""
    status, P = alokasi_enums.PlotStatus, enums.PublicStatus
    if plot.status == status.AVAILABLE:
        return P.AVAILABLE
    if plot.status == status.RESERVED:
        return P.RESERVED
    if plot.status == status.CLOSED:
        return P.INFO
    return P.ACTIVE


def _public_lot(lot: Lot, pending, config) -> dict:
    plot, use = lot.plot, lot.land_use
    status = services.public_status(lot, pending, config)
    listed = plot.is_published
    return {
        "code": plot.code,
        "name": lot.display_name,
        "kind": "lot",
        "status": status,
        "use": use.name if use else plot.zoning,
        "use_id": use.pk if use else 0,
        "color": use.color if use else enums.UNFILLED_COLOR,
        "region": lot.region.name if lot.region_id else "",
        "zone": str(lot.zone) if lot.zone_id else "",
        "zone_id": lot.zone_id or 0,
        "sublot": lot.sublot,
        "island": lot.island,
        "district": plot.district,
        "village": plot.village,
        "area_m2": float(plot.area_m2 or 0),
        "rate": float(lot.effective_ipl_rate),
        "center": _center(plot.geometry),
        "envelope": spatial.envelope(lot.area_m2, use),
        "loi": listed and services.loi_open(lot, status),
        "url": reverse("portal:plot_detail", args=[plot.code]) if listed else "",
    }


def _public_plot(plot) -> dict:
    status = _plot_public_status(plot)
    offered = plot.offer_allocation or plot.offer_lease
    return {
        "code": plot.code,
        "name": plot.name,
        "kind": "lahan",
        "status": status,
        "use": plot.zoning or plot.intended_use,
        "use_id": 0,
        "color": enums.UNFILLED_COLOR,
        "region": "",
        "zone": plot.zone.name if plot.zone_id and plot.zone.is_published else "",
        "zone_id": 0,
        "sublot": "",
        "island": "",
        "district": plot.district,
        "village": plot.village,
        "area_m2": float(plot.area_m2 or 0),
        "rate": 0,
        "center": _center(plot.geometry),
        "envelope": None,
        "loi": bool(plot.is_available and offered),
        "url": reverse("portal:plot_detail", args=[plot.code]),
    }


# Toleransi ±2 m: cukup halus untuk layar, jauh lebih ringan di jaringan HP.
PUBLIC_TOLERANCE_DEG = 0.00002


def _shape(geometry, properties: dict):
    light = geometry.simplify(PUBLIC_TOLERANCE_DEG, preserve_topology=True)
    return display_feature(geometry if light.empty else light, properties)


def _collection(features) -> dict:
    return {"type": "FeatureCollection", "features": [f for f in features if f]}


def public_map_payload() -> dict:
    """Isi peta publik. Hanya data dasar: tidak ada nama investor, tahap
    internal, nilai investasi, maupun catatan petugas."""
    config = KawasanSettings.load()
    pending = services.open_request_plot_ids()
    lots = list(services.public_lots(config))
    others = (
        LandPlot.objects.filter(is_published=True, kawasan__isnull=True)
        .exclude(geometry__isnull=True)
        .select_related("zone")
        .order_by("code")
    )
    features = [
        _shape(lot.plot.geometry, _public_lot(lot, pending, config))
        for lot in lots
        if not lot.plot.geometry.empty
    ]
    features += [
        _shape(plot.geometry, _public_plot(plot))
        for plot in others
        if not plot.geometry.empty
    ]
    regions = spatial.area_shapes(Region.objects.all(), lots, "region_id")
    zones = spatial.area_shapes(Zone.objects.select_related("region"), lots, "zone_id")
    boundary = spatial.work_boundary(config)
    used = {lot.land_use_id for lot in lots}
    return {
        "lots": _collection(features),
        "regions": _collection(
            _shape(shape, {"id": item.pk, "name": item.name}) for item, shape in regions
        ),
        "zones": _collection(
            _shape(
                shape,
                {"id": item.pk, "name": str(item), "region": item.region.name},
            )
            for item, shape in zones
        ),
        "boundary": _collection(
            _shape(f.geometry, {"name": boundary.name})
            for f in (boundary.features.all()[:50] if boundary else [])
        ),
        "uses": [
            {
                "id": use.pk,
                "name": use.name,
                "color": use.color,
                "rate": float(use.ipl_rate_per_m2_year),
                "loi": use.allow_loi,
            }
            for use in LandUse.objects.all()
            if use.pk in used
        ],
        "statuses": [
            {
                "key": key,
                "label": str(enums.PublicStatus(key).label),
                "color": enums.PUBLIC_STATUS_COLORS[key],
            }
            for key in enums.PublicStatus.values
        ],
    }


def _cached_text(name: str, build) -> str:
    """Teks dari ``build()``, disimpan sampai data publiknya berubah."""
    from utils import realtime

    marker = json.dumps(realtime.versions(PUBLIC_TOPICS), sort_keys=True)
    digest = hashlib.sha1(marker.encode()).hexdigest()[:16]
    key = f"kawasan:{name}:{get_language()}:{digest}"
    body = cache.get(key)
    if body is None:
        body = build()
        cache.set(key, body, PUBLIC_CACHE_SECONDS)
    return body


def _cached_json(name: str, build) -> str:
    """Teks JSON dari ``build()``, disimpan sampai data publiknya berubah."""
    return _cached_text(
        name,
        lambda: json.dumps(build(), ensure_ascii=False, separators=(",", ":")),
    )


def public_map_json() -> str:
    return _cached_json("peta-publik", public_map_payload)


# Lembar peta kecil di beranda portal: bentuk lot disederhanakan ±30 m.
SHEET_TOLERANCE_DEG = 0.0003
SHEET_WIDTH, SHEET_HEIGHT, SHEET_PAD = 640, 560, 26


def _sheet(shapes: list, centers: list) -> dict:
    """Geometri lot → atribut ``d`` SVG dalam satu lembar (utara di atas),
    letak titik tengahnya, dan batas lembar dalam derajat."""
    if not shapes:
        return {"paths": [], "pins": [], "box": []}
    boxes = [shape.extent for shape in shapes]
    west, south = min(b[0] for b in boxes), min(b[1] for b in boxes)
    east, north = max(b[2] for b in boxes), max(b[3] for b in boxes)
    kx = math.cos(math.radians((south + north) / 2))
    width, height = max((east - west) * kx, 1e-9), max(north - south, 1e-9)
    scale = min(
        (SHEET_WIDTH - 2 * SHEET_PAD) / width, (SHEET_HEIGHT - 2 * SHEET_PAD) / height
    )
    dx = (SHEET_WIDTH - width * scale) / 2
    dy = (SHEET_HEIGHT - height * scale) / 2

    def spot(x, y, *_rest):
        return round(dx + (x - west) * kx * scale, 1), round(
            dy + (north - y) * scale, 1
        )

    def ring(points):
        return "M" + "L".join("{} {}".format(*spot(*p)) for p in points) + "Z"

    return {
        "paths": [
            "".join(ring(r) for polygon in shape.coords for r in polygon)
            for shape in shapes
        ],
        "pins": [spot(*center) for center in centers],
        "box": [
            west - dx / kx / scale,
            south - dy / scale,
            east + dx / kx / scale,
            north + dy / scale,
        ],
    }


def _degree(value: float, positive: str, negative: str) -> str:
    text = f"{abs(value):.2f}".replace(".", ",")
    return f"{text}° {positive if value >= 0 else negative}"


def _sheet_ticks(box: list[float]) -> dict:
    """Garis lintang/bujur lembar peta: posisi piksel dan labelnya."""
    if not box:
        return {"x": [], "y": []}
    west, south, east, north = box

    def ticks(low, high, size, flip, names):
        span = high - low
        step = next((s for s in (0.01, 0.02, 0.05, 0.1, 0.2, 0.5) if span / s <= 5), 1)
        rows, value = [], math.ceil(low / step) * step
        while value < high:
            position = (high - value if flip else value - low) / span * size
            if size * 0.06 < position < size * 0.94:
                rows.append({"at": round(position, 1), "label": _degree(value, *names)})
            value += step
        return rows

    return {
        "x": ticks(west, east, SHEET_WIDTH, False, ("BT", "BB")),
        "y": ticks(south, north, SHEET_HEIGHT, True, ("LU", "LS")),
    }


def home_payload() -> dict:
    """Ringkasan kawasan untuk beranda portal: lembar peta, angka, tarif IPL."""
    config = KawasanSettings.load()
    pending = services.open_request_plot_ids()
    rows, shapes, centers = [], [], []
    for lot in services.public_lots(config):
        shape = lot.plot.geometry
        light = shape.simplify(SHEET_TOLERANCE_DEG, preserve_topology=True)
        light = shape if light.empty else light
        if light.empty or light.geom_type not in ("Polygon", "MultiPolygon"):
            continue
        if light.geom_type == "Polygon":
            light = MultiPolygon(light, srid=light.srid)
        info = _public_lot(lot, pending, config)
        shapes.append(light)
        centers.append(info["center"])
        row = {
            key: info[key]
            for key in (
                "code",
                "use",
                "color",
                "status",
                "area_m2",
                "rate",
                "loi",
                "zone",
            )
        }
        # Warna lot di lembar sama dengan keterangan ketersediaan di bawahnya.
        row["fill"] = enums.PUBLIC_STATUS_COLORS[info["status"]]
        rows.append(row)
    sheet = _sheet(shapes, centers)
    counts: dict[str, int] = {}
    for row, path, pin in zip(rows, sheet["paths"], sheet["pins"]):
        row["d"], (row["x"], row["y"]) = path, pin
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    return {
        "lots": rows,
        "ticks": _sheet_ticks(sheet["box"]),
        "width": SHEET_WIDTH,
        "height": SHEET_HEIGHT,
        "area_m2": sum(row["area_m2"] for row in rows),
        "statuses": [
            {
                "key": key,
                "label": str(enums.PublicStatus(key).label),
                "color": enums.PUBLIC_STATUS_COLORS[key],
                "count": counts[key],
            }
            for key in enums.PublicStatus.values
            if key in counts
        ],
        "uses": [
            {
                "name": use.name,
                "color": use.color,
                "rate": float(use.ipl_rate_per_m2_year),
            }
            for use in LandUse.objects.all()
            if use.allow_loi and use.ipl_rate_per_m2_year > 0
        ],
        "regions": Region.objects.count(),
        "zones": Zone.objects.count(),
        "stages": Stage.objects.count(),
    }


def home_data() -> dict:
    return json.loads(_cached_json("beranda", home_payload))


def public_map_data(request):
    body = public_map_json()
    etag = f'"{hashlib.sha1(body.encode()).hexdigest()}"'
    if request.headers.get("If-None-Match") == etag:
        response = HttpResponse(status=304)
    else:
        response = HttpResponse(body, content_type="application/json")
    response["ETag"] = etag
    response["Cache-Control"] = "public, no-cache"
    return response


def public_map(request):
    """Peta kawasan layar penuh: ketersediaan lot, kapasitas, estimasi IPL,
    unduh batas, dan pengajuan LoI. Terbuka tanpa akun."""
    if is_native(request):
        return native.public_page(request)
    return render(
        request,
        "kawasan/portal/peta.html",
        {
            "map_center": [
                settings.MAP_CENTER_LAT,
                settings.MAP_CENTER_LNG,
                settings.MAP_DEFAULT_ZOOM,
            ],
            "urls": {
                "data": reverse("kawasan-public-map-data"),
                "lot_kml": reverse("kawasan-lot-kml", args=["KODE"]),
                "lots_kml": reverse("kawasan-lots-kml"),
                "attachment": reverse("kawasan-map-attachment"),
                "request": reverse("portal:investment_request_create"),
                "contact": reverse("portal:contact"),
            },
        },
    )


def lot_kml(request, code):
    plot = get_object_or_404(_visible_plots(request.user), code=code)
    return _kml_response(
        plot.code, [_plot_mark(plot)], f"lot-{slugify(plot.code) or 'kawasan'}.kml"
    )


def _codes(value: str) -> list[str]:
    return [c for c in CODE_SPLIT.split(value or "") if c][:MAX_KML_LOTS]


def lots_kml(request):
    codes = _codes(request.GET.get("lahan", ""))
    plots = list(_visible_plots(request.user).filter(code__in=codes).order_by("code"))
    return _kml_response(
        _("Lot terpilih"), [_plot_mark(plot) for plot in plots], "lot-terpilih.kml"
    )


def zones_kml(request):
    """Batas semua zona; zona tanpa gambar batas memakai gabungan lot-nya.

    Isinya sama untuk semua pengunjung dan penggabungan geometrinya berat,
    jadi disimpan di cache sampai data kawasan publik berubah."""
    body = _cached_text("zona-kml", _zones_kml_body)
    if not body:
        raise Http404
    response = HttpResponse(body, content_type="application/vnd.google-earth.kml+xml")
    response["Content-Disposition"] = 'attachment; filename="zona-kawasan.kml"'
    return response


def _zones_kml_body() -> str:
    lots = list(services.public_lots())
    counts: dict[int, int] = {}
    for lot in lots:
        if lot.zone_id:
            counts[lot.zone_id] = counts.get(lot.zone_id, 0) + 1
    marks = [
        {
            "name": str(zone),
            "geometry": geometry,
            "color": "#3a78d6",
            "rows": [
                (_("Wilayah"), zone.region.name),
                (_("Jumlah lot"), counts.get(zone.pk, 0)),
            ],
        }
        for zone, geometry in spatial.area_shapes(
            Zone.objects.select_related("region"), lots, "zone_id"
        )
    ]
    if not marks:
        marks = [_plot_mark(lot.plot) for lot in lots]
    if not marks:
        return ""
    return spatial.kml_document(_("Batas zona kawasan"), marks)


# --------------------------------------------------------------------------
# Lampiran peta LoI (siap cetak)
# --------------------------------------------------------------------------


def _area_geometry(value: str):
    if not value:
        return None
    from alokasi.investment_forms import parse_area

    try:
        return parse_area(value)
    except forms.ValidationError:
        return None


def map_attachment(request):
    """Lampiran peta LoI: peta, tabel lot, total luas. Dibuka dari formulir
    LoI (POST: lot terpilih + area yang digambar) atau tautan (?lahan=…)."""
    from alokasi.views import _throttled, _too_many

    data = request.POST if request.method == "POST" else request.GET
    # POST dan versi PDF (aplikasi HP, juga lewat GET) dibuat ulang tiap kali
    # dan berat di CPU; tanpa batas, satu klien bisa menghabiskan worker.
    if (request.method == "POST" or is_native(request)) and _throttled(
        request, "kawasan-lampiran", limit=30, window=600
    ):
        return _too_many(request)
    codes = _codes(data.get("lahan", ""))
    ids = [int(v) for v in data.getlist("plots") if str(v).isdigit()][:MAX_KML_LOTS]
    plots = list(
        _visible_plots(request.user)
        .filter(Q(code__in=codes) | Q(pk__in=ids))
        .select_related("kawasan__region", "kawasan__zone", "kawasan__land_use")
        .order_by("code")
    )
    area = _area_geometry(data.get("requested_area_geojson", ""))
    from asetlahan.geo import area_m2

    area_size = area_m2(area) if area is not None else None
    total = sum((p.area_m2 or 0 for p in plots), 0)
    context = {
        "plots": plots,
        "total": total,
        "area_size": area_size,
        "company": (data.get("perusahaan") or data.get("akun-name") or "")[:255],
        "project": (data.get("project_name") or "")[:255],
        "manager": KawasanSettings.load().display_manager,
        "printed_at": timezone.localtime(),
    }
    if is_native(request):
        return _map_attachment_pdf(plots, area, context)
    features = []
    for plot in plots:
        if plot.geometry is not None:
            features.append({"code": plot.code, "geometry": plot.geometry.geojson})
    return render(
        request,
        "kawasan/portal/map_attachment.html",
        {
            **context,
            "area": area.geojson if area is not None else "",
            "features": features,
            "map_center": [
                settings.MAP_CENTER_LAT,
                settings.MAP_CENTER_LNG,
                settings.MAP_DEFAULT_ZOOM,
            ],
        },
    )


def _map_attachment_pdf(plots, area, context):
    """Lampiran peta sebagai PDF: aplikasi tidak menjalankan peta halaman, dan
    berkas inilah yang diunggah lagi pada isian "Peta area"."""
    from alokasi.documents import PdfError, area_sketch, render_pdf

    shapes = [
        (plot.geometry, plot.code, (11, 95, 204), (221, 236, 253)) for plot in plots
    ]
    if area is not None:
        shapes.append((area, _("Area diminta"), (184, 80, 20), (253, 232, 217)))
    context["sketch"] = area_sketch(shapes)
    context["official_disclaimer"] = disclaimer_text()
    try:
        pdf = render_pdf("kawasan/pdf/map_attachment.html", context)
    except PdfError:
        return HttpResponse(_("Lampiran peta gagal dibuat."), status=500)
    response = HttpResponse(pdf, content_type="application/pdf")
    response["Content-Disposition"] = 'attachment; filename="lampiran-peta-loi.pdf"'
    return response


# --------------------------------------------------------------------------
# Draf LoI dari templat
# --------------------------------------------------------------------------


@require_POST
def loi_draft(request):
    from alokasi.documents import PdfError, render_pdf
    from alokasi.views import _throttled, _too_many

    if _throttled(request, "kawasan-draf-loi", limit=10, window=600):
        return _too_many(request)
    context = loi.draft_context(request.POST, getattr(request.user, "pemohon", None))
    try:
        pdf = render_pdf("kawasan/pdf/loi_draft.html", context)
    except PdfError:
        return HttpResponse(_("Draf LoI gagal dibuat."), status=500)
    response = HttpResponse(pdf, content_type="application/pdf")
    name = slugify(context["values"]["perusahaan"]) or "investor"
    response["Content-Disposition"] = f'attachment; filename="draf-loi-{name}.pdf"'
    return response


# --------------------------------------------------------------------------
# Lacak tanpa akun
# --------------------------------------------------------------------------


def find_tracked_investment(number: str, pin: str):
    """Permintaan investasi menurut nomor + PIN, atau None.

    Nomor berurutan + surel bisa ditebak pihak luar (audit F-003): kunci
    pelacakan adalah PIN acak 64-bit milik permintaan itu.
    """
    if not number or not pin:
        return None
    return (
        InvestmentRequest.objects.filter(
            number__iexact=number, tracking_pin__iexact=pin
        )
        .exclude(tracking_pin="")
        .select_related("sector")
        .first()
    )


def tracked_context(investment) -> dict:
    return {
        "investment": investment,
        "investment_plots": list(
            investment.plots.order_by("code").values_list("code", flat=True)
        ),
        "investment_events": list(investment.events.order_by("created_at", "pk")),
        "timeline": kawasan_progress(investment),
    }


def track(request):
    """Alamat lama pelacakan LoI: halaman lacak yang sama untuk semua nomor."""
    from alokasi.views import track_application

    return track_application(request)


def lot_public_info(plot) -> dict | None:
    """Ringkasan kawasan untuk halaman lahan di portal (None bila bukan lot)."""
    lot = (
        Lot.objects.filter(plot=plot)
        .select_related("plot", "region", "zone", "land_use", "stage")
        .first()
    )
    if lot is None:
        return None
    status = services.public_status(lot)
    return {
        "lot": lot,
        "status": status,
        "status_label": enums.PublicStatus(status).label,
        "status_color": enums.PUBLIC_STATUS_COLORS[status],
        "loi_open": services.loi_open(lot, status),
        "envelope": spatial.envelope(lot.area_m2, lot.land_use),
    }


def directions_url(plot) -> str:
    """Petunjuk arah Google Maps ke titik di dalam lahan."""
    geometry = plot.geometry
    if geometry is None or geometry.empty:
        return ""
    point = geometry.point_on_surface
    return (
        "https://www.google.com/maps/dir/?api=1&destination="
        f"{point.y:.6f},{point.x:.6f}"
    )
