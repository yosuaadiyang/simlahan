"""Halaman portal Kerja Sama Kawasan (/portal/kawasan/…)."""

import re

from django import forms
from django.conf import settings
from django.db.models import Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.utils.text import slugify
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST

from alokasi import enums as alokasi_enums
from alokasi.models import InvestmentRequest, LandPlot
from kawasan import enums, loi, services, spatial
from kawasan.models import KawasanSettings, Lot, Zone
from kawasan.templatetags.kawasan_tags import kawasan_progress

MAX_KML_LOTS = 50
CODE_SPLIT = re.compile(r"[\s,;]+")


def _published_lots():
    return (
        Lot.objects.filter(plot__is_published=True)
        .exclude(plot__geometry__isnull=True)
        .select_related("plot", "region", "zone", "land_use", "stage")
    )


def _published_plots():
    return (
        LandPlot.objects.filter(is_published=True)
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


def lot_kml(request, code):
    plot = get_object_or_404(_published_plots(), code=code)
    return _kml_response(
        plot.code, [_plot_mark(plot)], f"lot-{slugify(plot.code) or 'kawasan'}.kml"
    )


def _codes(value: str) -> list[str]:
    return [c for c in CODE_SPLIT.split(value or "") if c][:MAX_KML_LOTS]


def lots_kml(request):
    codes = _codes(request.GET.get("lahan", ""))
    plots = list(_published_plots().filter(code__in=codes).order_by("code"))
    return _kml_response(
        _("Lot terpilih"), [_plot_mark(plot) for plot in plots], "lot-terpilih.kml"
    )


def zones_kml(request):
    """Batas semua zona; zona tanpa gambar batas memakai gabungan lot-nya."""
    marks = []
    lots = list(_published_lots())
    by_zone: dict[int, list] = {}
    for lot in lots:
        if lot.zone_id:
            by_zone.setdefault(lot.zone_id, []).append(lot)
    for zone in Zone.objects.select_related("region"):
        geometry = zone.geometry
        if geometry is None and zone.pk in by_zone:
            geometry = by_zone[zone.pk][0].plot.geometry
            for lot in by_zone[zone.pk][1:]:
                geometry = geometry.union(lot.plot.geometry)
        if geometry is None or geometry.empty:
            continue
        marks.append(
            {
                "name": str(zone),
                "geometry": geometry,
                "color": "#3a78d6",
                "rows": [
                    (_("Wilayah"), zone.region.name),
                    (_("Jumlah lot"), len(by_zone.get(zone.pk, []))),
                ],
            }
        )
    if not marks:
        marks = [_plot_mark(lot.plot) for lot in lots]
    return _kml_response(_("Batas zona kawasan"), marks, "zona-kawasan.kml")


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
    if request.method == "POST" and _throttled(
        request, "kawasan-lampiran", limit=30, window=600
    ):
        return _too_many(request)
    codes = _codes(data.get("lahan", ""))
    ids = [int(v) for v in data.getlist("plots") if str(v).isdigit()][:MAX_KML_LOTS]
    plots = list(
        LandPlot.objects.filter(is_published=True)
        .filter(Q(code__in=codes) | Q(pk__in=ids))
        .select_related("kawasan__region", "kawasan__zone", "kawasan__land_use")
        .order_by("code")
    )
    area = _area_geometry(data.get("requested_area_geojson", ""))
    from asetlahan.geo import area_m2

    area_size = area_m2(area) if area is not None else None
    total = sum((p.area_m2 or 0 for p in plots), 0)
    features = []
    for plot in plots:
        if plot.geometry is not None:
            features.append({"code": plot.code, "geometry": plot.geometry.geojson})
    config = KawasanSettings.load()
    return render(
        request,
        "kawasan/portal/map_attachment.html",
        {
            "plots": plots,
            "total": total,
            "area": area.geojson if area is not None else "",
            "area_size": area_size,
            "features": features,
            "company": (data.get("perusahaan") or "")[:255],
            "project": (data.get("project_name") or "")[:255],
            "manager": config.display_manager,
            "printed_at": timezone.localtime(),
            "map_center": [
                settings.MAP_CENTER_LAT,
                settings.MAP_CENTER_LNG,
                settings.MAP_DEFAULT_ZOOM,
            ],
        },
    )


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
# Lacak permintaan investasi tanpa akun
# --------------------------------------------------------------------------


class TrackForm(forms.Form):
    number = forms.CharField(label=gettext_lazy("Nomor permintaan"), max_length=32)
    pin = forms.CharField(
        label=gettext_lazy("PIN pelacakan"),
        max_length=20,
        help_text=gettext_lazy(
            "Tertera di halaman permintaan Anda di portal (menu Investasi)."
        ),
    )


def track(request):
    from alokasi.views import _throttled, _too_many

    form = TrackForm(request.POST or None)
    investment = None
    timeline = None
    events = []
    if request.method == "POST" and form.is_valid():
        if _throttled(request, "kawasan-lacak", limit=10, window=60):
            return _too_many(request)
        # Nomor berurutan + surel bisa ditebak pihak luar (audit F-003): kunci
        # pelacakan adalah PIN acak 64-bit milik permintaan itu.
        investment = (
            InvestmentRequest.objects.filter(
                number__iexact=form.cleaned_data["number"].strip(),
                tracking_pin__iexact=form.cleaned_data["pin"].strip(),
            )
            .exclude(tracking_pin="")
            .select_related("sector")
            .first()
        )
        if investment is None:
            form.add_error(None, _("Nomor atau PIN pelacakan tidak cocok."))
        else:
            events = list(investment.events.order_by("created_at", "pk"))
            timeline = kawasan_progress(investment)
    return render(
        request,
        "kawasan/portal/track.html",
        {
            "form": form,
            "investment": investment,
            "events": events,
            "timeline": timeline,
            "final": alokasi_enums.INVESTMENT_FINAL_STATUSES,
        },
    )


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
