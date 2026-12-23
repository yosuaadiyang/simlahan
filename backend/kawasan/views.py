"""Halaman petugas Kerja Sama Kawasan di /admin/kawasan/…"""

import functools
import hashlib
import json
from decimal import Decimal

from django.contrib import admin, messages
from django.contrib.admin.views.decorators import staff_member_required
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Prefetch, Q
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from alokasi import enums as alokasi_enums
from alokasi.models import InvestmentRequest
from asetlahan import geo as aset_geo
from kawasan import enums, native, services, spatial
from kawasan.forms import LetterForm, TaskForm
from kawasan.models import (
    CompanyRegister,
    Directorate,
    KawasanSettings,
    KawasanTask,
    LandUse,
    LiveLayer,
    Lot,
    LotLetter,
    Region,
    RequestRoute,
    RouteStep,
    Stage,
    Zone,
)
from utils.native import is_native

S = alokasi_enums.InvestmentStatus
# Lapisan live dari layanan ArcGIS luar disimpan sebentar (melindungi layanan
# sumber dari semburan geser peta) tanpa membuat data tertinggal lama.
LIVE_CACHE_SECONDS = 120
LIVE_MAX_BYTES = 8 * 1024 * 1024
LIVE_MAX_FEATURES = 2000
# Penanda sumber lapisan yang diimpor dari ruang kerja (boleh dihapus di sana).
IMPORT_SOURCE = "Impor peta kawasan"


def officer_view(view):
    @staff_member_required
    @functools.wraps(view)
    def wrapper(request, *args, **kwargs):
        if not services.can_view(request.user):
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return wrapper


def tools(user) -> list[dict]:
    open_tasks = KawasanTask.objects.exclude(status=enums.TaskStatus.DONE)
    mine = open_tasks.filter(
        Q(assignee=user) | Q(assignee__isnull=True, directorate__members=user)
    ).distinct()
    items = [
        ("kawasan-map", _("Peta kawasan"), 0),
        ("kawasan-board", _("Papan permohonan"), 0),
        ("kawasan-tasks", _("Tugas tim"), mine.count()),
        ("kawasan-registers", _("Register perusahaan"), 0),
        ("kawasan-recap", _("Rekap status kawasan"), 0),
    ]
    return [
        {"url": reverse(name), "label": label, "name": name, "count": count}
        for name, label, count in items
    ]


# Data yang dipantau tiap halaman alat (utils.realtime): halaman memuat ulang
# isinya saat data ini berubah. Halaman formulir (mis. terima LoI) tidak dipantau.
LIVE_TOPICS = {
    "kawasan-map": (
        "kawasan.lot,kawasan.stageevent,kawasan.zone,kawasan.region,"
        "kawasan.landuse,kawasan.livelayer,operasi.landplot,operasi.korwil,"
        "asetlahan.mapoverlay,asetlahan.mapoverlayfeature"
    ),
    "kawasan-work": (
        "alokasi.investmentrequest,kawasan.requestroute,kawasan.routeevent,"
        "kawasan.kawasantask,kawasan.companyregister,operasi.korwil,"
        "operasi.landplot,operasi.resident"
    ),
    "kawasan-board": "alokasi.investmentrequest,kawasan.requestroute,kawasan.routeevent",
    "kawasan-tasks": "kawasan.kawasantask",
    "kawasan-registers": "kawasan.companyregister",
    "kawasan-recap": "kawasan.lot,kawasan.stageevent,kawasan.zone,kawasan.region",
}


def render_page(request, template, title, context=None, status=200):
    url_name = request.resolver_match.url_name if request.resolver_match else ""
    return TemplateResponse(
        request,
        template,
        {
            **admin.site.each_context(request),
            "title": title,
            "tools": tools(request.user),
            "current": url_name,
            "live_topics": LIVE_TOPICS.get(url_name, ""),
            "config": KawasanSettings.load(),
            **(context or {}),
        },
        status=status,
    )


def _errors(error: ValidationError) -> str:
    return " ".join(error.messages)


def _json_error(error, status=400):
    message = _errors(error) if isinstance(error, ValidationError) else str(error)
    return JsonResponse({"error": message}, status=status)


def _wants_json(request) -> bool:
    """Ruang kerja (satu layar) meminta JSON; formulir halaman biasa dialihkan."""
    # Aplikasi Android/iOS selalu mengirim Accept JSON, tetapi menampilkan
    # halaman hasil pengalihan seperti peramban.
    return not is_native(request) and request.headers.get("Accept", "").startswith(
        "application/json"
    )


def _done(request, message: str, back: str, error: bool = False):
    """Akhiri aksi: JSON untuk ruang kerja, pesan + pengalihan untuk halaman."""
    if _wants_json(request):
        if error:
            return JsonResponse({"error": message}, status=400)
        return JsonResponse({"message": message})
    if message:
        (messages.error if error else messages.success)(request, message)
    return redirect(back)


def _num(value) -> float:
    return float(value or 0)


# --------------------------------------------------------------------------
# Peta kawasan
# --------------------------------------------------------------------------


def _lot_queryset():
    return Lot.objects.select_related(
        "plot", "region", "zone", "land_use", "stage", "investment_request"
    ).prefetch_related(
        Prefetch("registers", queryset=CompanyRegister.objects.only("name"))
    )


def _lot_properties(lot: Lot, pending, config, stage_last: int) -> dict:
    status = services.public_status(lot, pending, config)
    stage = lot.stage
    use = lot.land_use
    center = None
    geom = lot.plot.geometry
    if geom is not None and not geom.empty:
        point = geom.point_on_surface
        center = [round(point.x, 6), round(point.y, 6)]
    env = spatial.envelope(lot.area_m2, use)
    return {
        "id": lot.pk,
        "code": lot.code,
        "name": lot.display_name,
        "region": lot.region.name if lot.region_id else "",
        "region_id": lot.region_id or "",
        "zone": str(lot.zone) if lot.zone_id else "",
        "zone_id": lot.zone_id or "",
        "sublot": lot.sublot,
        "island": lot.island,
        "use": use.name if use else "",
        "use_id": use.pk if use else "",
        "use_color": use.color if use else enums.UNFILLED_COLOR,
        "stage": stage.name if stage else "",
        "stage_order": stage.order if stage else -1,
        "stage_group": (stage.group_name or stage.name) if stage else _("Belum diisi"),
        "stage_color": stage.color if stage else enums.UNFILLED_COLOR,
        "progress": (
            round(max(lot.stage_order, 0) * 100 / stage_last) if stage_last else 0
        ),
        "status": status,
        "status_label": str(enums.PublicStatus(status).label),
        "status_color": enums.PUBLIC_STATUS_COLORS[status],
        "plot_status": lot.plot.get_status_display(),
        "area_m2": _num(lot.area_m2),
        "investor": lot.investor_name,
        "request": lot.investment_request.number if lot.investment_request_id else "",
        "hpl": lot.hpl_step,
        "pl": lot.pl_step,
        "cc": lot.cc_step,
        "forest": lot.forest_classes or {},
        "forest_hpl_m2": _num(lot.forest_need_hpl_m2),
        "control_m2": _num(lot.control_m2),
        "investment": _num(lot.investment_value),
        "workforce": lot.workforce or 0,
        "registers": [r.name for r in lot.registers.all()],
        "center": center,
        "height": env["height_m"] if env else 0,
        "bw": env["building_w"] if env else 0,
        "bd": env["building_d"] if env else 0,
        "envelope": env,
        "published": lot.plot.is_published,
    }


def _features(items):
    return {"type": "FeatureCollection", "features": [f for f in items if f]}


def _geometry_feature(geom, properties):
    return aset_geo.display_feature(geom, properties)


def _map_center():
    from django.conf import settings

    return [settings.MAP_CENTER_LAT, settings.MAP_CENTER_LNG, settings.MAP_DEFAULT_ZOOM]


def map_core() -> dict:
    """Lot beserta tahapnya, wilayah, zona, dan batas wilayah kerja."""
    config = KawasanSettings.load()
    pending = services.open_request_plot_ids()
    stages = list(Stage.objects.all())
    stage_last = stages[-1].order if stages else 0
    items = list(_lot_queryset())
    boundary = spatial.work_boundary(config)
    return {
        "lots": _features(
            _geometry_feature(
                lot.plot.geometry, _lot_properties(lot, pending, config, stage_last)
            )
            for lot in items
        ),
        "regions": _features(
            _geometry_feature(shape, {"id": r.pk, "name": r.name, "code": r.code})
            for r, shape in spatial.area_shapes(
                Region.objects.all(), items, "region_id"
            )
        ),
        "zones": _features(
            _geometry_feature(
                shape, {"id": z.pk, "name": str(z), "region": z.region.name}
            )
            for z, shape in spatial.area_shapes(
                Zone.objects.select_related("region"), items, "zone_id"
            )
        ),
        "boundary": _features(
            _geometry_feature(f.geometry, {"name": boundary.name})
            for f in (boundary.features.all()[:50] if boundary else [])
        ),
        "stages": [
            {
                "order": s.order,
                "name": s.name,
                "group": s.group_name or s.name,
                "color": s.color,
            }
            for s in stages
        ],
        "land_uses": [
            {"id": u.pk, "name": u.name, "color": u.color}
            for u in LandUse.objects.all()
        ],
    }


def map_payload(user) -> dict:
    """Isi peta ruang kerja: ``map_core`` ditambah register, delineasi
    permohonan, Korwil, dan daftar lapisan."""
    registers = []
    for register in CompanyRegister.objects.exclude(geometry__isnull=True):
        registers.append(
            _geometry_feature(
                register.geometry,
                {
                    "id": register.pk,
                    "name": register.name,
                    "status": register.status,
                    "status_label": register.get_status_display(),
                    "color": enums.REGISTER_COLORS[register.status],
                    "activity": register.activity,
                },
            )
        )
    delineations = []
    for investment in InvestmentRequest.objects.filter(
        status__in=services.OPEN_REQUEST_STATUSES, requested_area__isnull=False
    ).select_related("applicant"):
        delineations.append(
            _geometry_feature(
                investment.requested_area,
                {
                    "number": investment.number,
                    "name": investment.applicant.name,
                    "project": investment.project_name,
                    "status": investment.get_status_display(),
                    "url": reverse(
                        "admin:alokasi_investmentrequest_change", args=[investment.pk]
                    ),
                },
            )
        )
    return {
        **map_core(),
        "registers": _features(registers),
        "delineations": _features(delineations),
        "korwil": _features(_korwil_features(user)),
        "command_plots": _features(_command_plot_features(user)),
        "regions_list": [{"id": r.pk, "name": r.name} for r in Region.objects.all()],
        "zones_list": [
            {"id": z.pk, "name": str(z), "region_id": z.region_id}
            for z in Zone.objects.all()
        ],
        "status_colors": {
            key: {"label": str(enums.PublicStatus(key).label), "color": color}
            for key, color in enums.PUBLIC_STATUS_COLORS.items()
        },
        "overlays": _overlay_list(user),
        "live": [
            {
                "id": layer.pk,
                "name": layer.name,
                "kind": layer.kind,
                "color": layer.color,
            }
            for layer in LiveLayer.objects.filter(is_active=True)
        ],
        "tracks": {
            "hpl": [str(x) for x in enums.HPL_STEPS],
            "pl": [str(x) for x in enums.PL_STEPS],
            "cc": [str(x) for x in enums.CC_STEPS],
        },
        "refresh_seconds": KawasanSettings.load().refresh_seconds,
        "now": timezone.now().isoformat(),
    }


@officer_view
def map_data(request):
    return JsonResponse(map_payload(request.user))


def _korwil_features(user):
    if not user.has_perm("operasi.view_korwil"):
        return []
    from operasi import geo as operasi_geo

    rows = []
    for korwil in operasi_geo.visible_korwils(user).exclude(geometry__isnull=True):
        rows.append(
            _geometry_feature(
                korwil.geometry,
                {"name": str(korwil), "code": korwil.code, "color": korwil.color},
            )
        )
    return rows


def _command_plot_features(user):
    if not user.has_perm("operasi.view_landplot"):
        return []
    from operasi import enums as operasi_enums
    from operasi import spatial as operasi_spatial

    rows = []
    for plot in operasi_spatial.visible_plots(user).only(
        "number", "name", "owner_name", "control_status", "geometry"
    )[:5000]:
        rows.append(
            _geometry_feature(
                plot.geometry,
                {
                    "name": f"{plot.number} {plot.name or plot.owner_name}".strip(),
                    "status": plot.get_control_status_display(),
                    "color": operasi_enums.CONTROL_COLORS.get(
                        plot.control_status, "#57606a"
                    ),
                },
            )
        )
    return rows


def _overlays_for(user):
    from asetlahan.models import MapOverlay

    if not (user.has_perm("asetlahan.view_mapoverlay") or services.can_view(user)):
        return MapOverlay.objects.none()
    return MapOverlay.objects.filter(is_active=True)


def _overlay_list(user):
    return [
        {
            "id": overlay.pk,
            "name": overlay.name,
            "kind": overlay.get_kind_display(),
            "color": overlay.display_color,
            "removable": overlay.source.startswith(f"{IMPORT_SOURCE}:"),
        }
        for overlay in _overlays_for(user).order_by("kind", "name")
    ]


@officer_view
def overlay(request, pk):
    item = get_object_or_404(_overlays_for(request.user), pk=pk)
    features = []
    for feature in item.features.all()[:20000]:
        color = item.display_color
        for key in ("_warna", "color", "warna"):
            value = str((feature.properties or {}).get(key, "")).strip()
            if len(value) == 7 and value.startswith("#"):
                color = value
                break
        features.append(
            aset_geo.display_feature(
                feature.geometry,
                {
                    "title": feature.name or item.name,
                    "color": color,
                    "rows": aset_geo.popup_rows(feature.properties),
                },
            )
        )
    return JsonResponse(_features(features))


def _public_host(url: str) -> bool:
    from utils.safe_http import public_host

    return public_host(url)


@officer_view
def live_layer(request, pk):  # noqa: C901
    """Teruskan kueri lapisan ArcGIS (server ke server) dalam kotak peta."""
    import requests
    from django.conf import settings

    from utils.safe_http import public_get

    layer = get_object_or_404(LiveLayer, pk=pk, is_active=True)
    try:
        bbox = [float(v) for v in request.GET.get("bbox", "").split(",")]
    except ValueError:
        bbox = []
    if len(bbox) != 4:
        return _json_error(ValidationError(_("Kotak peta tidak valid.")))
    west, south, east, north = [round(v, 4) for v in bbox]
    if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
        return _json_error(ValidationError(_("Kotak peta tidak valid.")))
    marker = hashlib.sha1(layer.url.encode()).hexdigest()[:12]
    key = f"kawasan:live:{layer.pk}:{marker}:{west},{south},{east},{north}"
    cached = cache.get(key)
    if cached is not None:
        return HttpResponse(cached, content_type="application/geo+json")
    url = layer.url.rstrip("/") + "/query"
    if not _public_host(url):
        return _json_error(
            ValidationError(_("Alamat layanan harus https dan publik.")), 502
        )
    params = {
        "where": "1=1",
        "outFields": "*",
        "f": "geojson",
        "geometry": f"{west},{south},{east},{north}",
        "geometryType": "esriGeometryEnvelope",
        "inSR": "4326",
        "outSR": "4326",
        "spatialRel": "esriSpatialRelIntersects",
        "resultRecordCount": str(LIVE_MAX_FEATURES),
        "geometryPrecision": "6",
    }
    try:
        # Alamat diperiksa lagi saat soket dibuka (DNS rebinding); pengalihan
        # tidak diikuti.
        response = public_get(
            url,
            params=params,
            timeout=20,
            stream=True,
            headers={"User-Agent": f"{settings.APP_NAME} (lapisan langsung)"},
        )
        if response.status_code != 200:
            raise ValueError(response.status_code)
        body = b""
        for chunk in response.iter_content(64 * 1024):
            body += chunk
            if len(body) > LIVE_MAX_BYTES:
                raise ValueError("terlalu besar")
        data = json.loads(body)
        if data.get("type") != "FeatureCollection":
            raise ValueError("bukan GeoJSON")
    except (requests.RequestException, ValueError, TypeError):
        return _json_error(
            ValidationError(_("Layanan lapisan tidak dapat dihubungi saat ini.")), 502
        )
    for feature in data.get("features", []):
        props = feature.get("properties") or {}
        feature["properties"] = {
            "title": str(props.get(layer.label_field, "") or layer.name)[:200],
            "rows": aset_geo.popup_rows(props),
        }
    payload = json.dumps(data, separators=(",", ":"))
    cache.set(key, payload, LIVE_CACHE_SECONDS)
    return HttpResponse(payload, content_type="application/geo+json")


def _lot_detail(lot: Lot, user) -> dict:
    config = KawasanSettings.load()
    pending = services.open_request_plot_ids()
    stages = list(Stage.objects.all())
    stage_last = stages[-1].order if stages else 0
    props = _lot_properties(lot, pending, config, stage_last)
    dates = services.stage_dates(lot)
    plot = lot.plot
    props.update(
        {
            "plot_code": plot.code,
            "district": plot.district,
            "village": plot.village,
            "zoning": plot.zoning,
            "free_zone": lot.free_zone_status,
            "business_field": lot.business_field,
            "building_plan": lot.building_plan,
            "utility_needs": lot.utility_needs,
            "pic_internal": (
                lot.pic_internal.get_full_name() or lot.pic_internal.username
                if lot.pic_internal_id
                else ""
            ),
            "pic_investor": lot.pic_investor,
            "contact": lot.investor_contact,
            "start_date": lot.start_date.isoformat() if lot.start_date else "",
            "term_years": lot.term_years or "",
            "ipl_rate": _num(lot.effective_ipl_rate),
            "ipl_year": _num(lot.ipl_per_year),
            "pl_note": lot.pl_note,
            "cc_note": lot.cc_note,
            "control": lot.control_classes or {},
            "control_pct": _num(lot.control_pct),
            "metrics_at": lot.metrics_at.isoformat() if lot.metrics_at else "",
            "note": lot.internal_note,
            "visibility": lot.get_public_visibility_display(),
            "envelope": spatial.envelope(lot.area_m2, lot.land_use),
            "loi_open": services.loi_open(lot, props["status"]),
            "can_open": lot.stage_order <= 0
            and plot.status
            in (alokasi_enums.PlotStatus.AVAILABLE, alokasi_enums.PlotStatus.CLOSED),
            "timeline": [
                {
                    "order": s.order,
                    "name": s.name,
                    "color": s.color,
                    "done": lot.stage_order >= s.order,
                    "current": lot.stage_order == s.order,
                    "date": dates[s.pk].isoformat() if s.pk in dates else "",
                }
                for s in stages
            ],
            "events": [
                {
                    "at": timezone.localtime(e.created_at).strftime("%d-%m-%Y %H.%M"),
                    "track": e.get_track_display(),
                    "from": e.old_value,
                    "to": e.new_value,
                    "note": e.note,
                    "by": (
                        (e.actor.get_full_name() or e.actor.username)
                        if e.actor_id
                        else ""
                    ),
                }
                for e in lot.events.select_related("actor")[:40]
            ],
            "letters": [
                {
                    "id": letter.pk,
                    "date": letter.date.isoformat(),
                    "direction": letter.get_direction_display(),
                    "number": letter.number,
                    "party": letter.party,
                    "subject": letter.subject,
                    "stage": letter.stage.name if letter.stage_id else "",
                    "link": letter.link,
                    "file": (
                        reverse("kawasan-letter-file", args=[letter.pk])
                        if letter.file
                        else ""
                    ),
                }
                for letter in lot.letters.select_related("stage")[:100]
            ],
            "tasks": [
                {
                    "title": t.title,
                    "status": t.get_status_display(),
                    "due": t.due_date.isoformat() if t.due_date else "",
                    "overdue": t.is_overdue,
                }
                for t in lot.tasks.all()[:20]
            ],
            "admin_url": reverse("admin:kawasan_lot_change", args=[lot.pk]),
            "plot_admin_url": reverse("admin:alokasi_landplot_change", args=[plot.pk]),
            "request_url": (
                reverse(
                    "admin:alokasi_investmentrequest_change",
                    args=[lot.investment_request_id],
                )
                if lot.investment_request_id
                else ""
            ),
            "portal_url": (
                reverse("portal:plot_detail", args=[plot.code])
                if plot.is_published
                else ""
            ),
            "can_edit": services.can_edit_lots(user),
            "can_stage": services.can_change_stage(user),
            "can_letter": user.is_superuser or user.has_perm("kawasan.add_lotletter"),
        }
    )
    return props


@officer_view
def lot_detail(request, pk):
    lot = get_object_or_404(_lot_queryset(), pk=pk)
    return JsonResponse(_lot_detail(lot, request.user))


@officer_view
@require_POST
def lot_action(request, pk):  # noqa: C901
    lot = get_object_or_404(Lot.objects.select_related("plot", "stage"), pk=pk)
    action = request.POST.get("aksi", "")
    user = request.user
    try:
        if action == "tahap":
            if not services.can_change_stage(user):
                raise PermissionDenied
            raw = request.POST.get("tahap", "")
            stage = (
                get_object_or_404(Stage, order=int(raw))
                if raw not in ("", "-1")
                else None
            )
            services.set_stage(lot, user, stage, request.POST.get("catatan", ""))
        elif action in ("hpl", "pl", "cc"):
            if not services.can_change_stage(user):
                raise PermissionDenied
            services.set_track(
                lot,
                user,
                action,
                int(request.POST.get("langkah", "-1")),
                request.POST.get("catatan", ""),
            )
        elif action in ("buka", "tutup"):
            if not services.can_edit_lots(user):
                raise PermissionDenied
            services.set_loi_open(lot, user, action == "buka")
        elif action == "hitung":
            if not services.can_edit_lots(user):
                raise PermissionDenied
            spatial.compute_metrics(lot)
        elif action == "surat":
            if not (user.is_superuser or user.has_perm("kawasan.add_lotletter")):
                raise PermissionDenied
            form = LetterForm(request.POST, request.FILES)
            if not form.is_valid():
                if is_native(request):
                    return native.lot_page(request, lot.code, letter_form=form)
                return JsonResponse({"error": form.errors_text()}, status=400)
            letter = form.save(commit=False)
            letter.lot = lot
            letter.created_by = user
            if letter.file:
                letter.file_name = request.FILES["file"].name[:255]
            letter.save()
        else:
            raise Http404
    except (ValueError, ValidationError) as error:
        if not isinstance(error, ValidationError):
            error = ValidationError(_("Isian tidak valid."))
        if is_native(request):
            return _done(request, _errors(error), native.manage_url(lot), True)
        return _json_error(error)
    if is_native(request):
        return _done(request, _("Lot diperbarui."), native.manage_url(lot))
    lot = get_object_or_404(_lot_queryset(), pk=pk)
    return JsonResponse(_lot_detail(lot, user))


@officer_view
def letter_file(request, pk):
    from alokasi.views import serve_file

    if not (
        request.user.is_superuser or request.user.has_perm("kawasan.view_lotletter")
    ):
        raise PermissionDenied
    letter = get_object_or_404(LotLetter, pk=pk)
    if not letter.file:
        raise Http404
    return serve_file(
        letter.file,
        inline=request.GET.get("lihat") == "1",
        filename=letter.file_name or None,
    )


@officer_view
def new_requests(request):
    """Jumlah permintaan investasi baru sejak waktu ``sejak`` (muat ulang otomatis)."""
    since = parse_datetime(request.GET.get("sejak", "") or "")
    now = timezone.now()
    count = 0
    latest = []
    if since is not None:
        queryset = InvestmentRequest.objects.filter(submitted_at__gt=since).order_by(
            "-submitted_at"
        )
        count = queryset.count()
        latest = [
            {"number": r.number, "project": r.project_name}
            for r in queryset.select_related("applicant")[:5]
        ]
    open_count = InvestmentRequest.objects.filter(status=S.SUBMITTED).count()
    return JsonResponse(
        {
            "count": count,
            "latest": latest,
            "submitted": open_count,
            "now": now.isoformat(),
        }
    )


# --------------------------------------------------------------------------
# Papan permohonan (alur antar direktorat)
# --------------------------------------------------------------------------


def _board_requests(request):
    queryset = (
        InvestmentRequest.objects.filter(status__in=services.OPEN_REQUEST_STATUSES)
        .select_related("applicant", "sector", "route__step__directorate")
        .prefetch_related("plots")
        .order_by("submitted_at")
    )
    q = (request.GET.get("q") or "").strip()
    if q:
        queryset = queryset.filter(
            Q(number__icontains=q)
            | Q(project_name__icontains=q)
            | Q(applicant__name__icontains=q)
            | Q(plots__code__icontains=q)
        ).distinct()
    status = request.GET.get("status") or ""
    if status in S.values:
        queryset = queryset.filter(status=status)
    return queryset


@officer_view
def board(request):
    for investment in InvestmentRequest.objects.filter(
        status__in=services.OPEN_REQUEST_STATUSES, route__isnull=True
    ):
        services.ensure_route(investment)
    steps = services.active_steps()
    directorate = request.GET.get("direktorat") or ""
    requests = list(_board_requests(request))
    columns = {step.pk: [] for step in steps}
    finished = []
    for investment in requests:
        route = getattr(investment, "route", None)
        if route is None:
            continue
        if directorate and (
            route.step_id is None or str(route.step.directorate_id) != directorate
        ):
            continue
        card = {
            "request": investment,
            "route": route,
            "progress": services.route_progress(route, steps),
            "later_steps": [
                s for s in steps if route.step is None or s.order > route.step.order
            ],
            "can_forward": services.can_forward(request.user, route),
            "days": (timezone.now() - route.moved_at).days,
        }
        if route.step_id in columns:
            columns[route.step_id].append(card)
        elif route.step_id is None:
            finished.append(card)
    return render_page(
        request,
        "admin/kawasan/board.html",
        _("Papan permohonan masuk"),
        {
            "columns": [(step, columns[step.pk]) for step in steps],
            "finished": finished,
            "workload": services.workload(),
            "directorates": Directorate.objects.filter(is_active=True),
            "statuses": [
                (v, l) for v, l in S.choices if v in services.OPEN_REQUEST_STATUSES
            ],
            "q": request.GET.get("q", ""),
            "status": request.GET.get("status", ""),
            "directorate": directorate,
            "new_url": reverse("kawasan-new-requests"),
            "can_manage": services.can_manage_routes(request.user),
        },
    )


@officer_view
@require_POST
def forward(request, number):
    investment = get_object_or_404(InvestmentRequest, number=number)
    raw = request.POST.get("langkah", "")
    target = None
    if raw != "selesai":
        target = get_object_or_404(RouteStep, pk=raw) if raw.isdigit() else None
        if target is None:
            return _done(request, _("Pilih langkah tujuan."), _back(request), True)
    try:
        # Alur yang baru dibuat ikut dibatalkan bila pengguna ternyata tidak
        # berhak meneruskan (audit OBS-03): tidak ada tugas/notifikasi liar.
        with transaction.atomic():
            services.ensure_route(investment, request.user)
            services.forward(
                investment, request.user, target, request.POST.get("catatan", "")
            )
    except ValidationError as error:
        return _done(request, _errors(error), _back(request), True)
    return _done(
        request,
        _("%(number)s diteruskan ke %(step)s.")
        % {
            "number": investment.number,
            "step": target.label if target else _("selesai"),
        },
        _back(request),
    )


def _back(request, fallback="kawasan-board"):
    from django.utils.http import url_has_allowed_host_and_scheme

    target = request.POST.get("kembali") or request.GET.get("kembali") or ""
    if target and url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return target
    return reverse(fallback)


def investment_panel(request, investment) -> dict | None:
    """Konteks panel kawasan di halaman permintaan investasi (admin alokasi)."""
    user = request.user
    if not services.can_view(user):
        return None
    route = (
        RequestRoute.objects.filter(request=investment)
        .select_related("step__directorate", "loi_accepted_by")
        .first()
    )
    steps = services.active_steps()
    lots = list(
        Lot.objects.filter(plot__in=investment.plots.all()).select_related(
            "plot", "stage", "land_use"
        )
    )
    return {
        "route": route,
        "steps": steps,
        "progress": services.route_progress(route, steps) if route else None,
        "events": route.events.select_related("actor") if route else [],
        "tasks": investment.kawasan_tasks.select_related("assignee", "directorate"),
        "later_steps": [
            s
            for s in steps
            if route and (route.step is None or s.order > route.step.order)
        ],
        "can_forward": bool(route)
        and services.can_forward(user, route)
        and not investment.is_final,
        "can_accept": services.can_accept_loi(user)
        and investment.status in services.LOI_ACCEPT_STATUSES
        and investment.plots.exists()
        and not (route and route.loi_accepted_at),
        "lots": lots,
        "back": request.get_full_path(),
    }


@officer_view
def accept_loi(request, number):
    investment = get_object_or_404(
        InvestmentRequest.objects.select_related("applicant"), number=number
    )
    if not services.can_accept_loi(request.user):
        raise PermissionDenied
    back = reverse("admin:alokasi_investmentrequest_change", args=[investment.pk])
    if request.method == "POST":
        try:
            lots = services.accept_loi(
                investment, request.user, request.POST.get("catatan", "")
            )
        except ValidationError as error:
            if _wants_json(request):
                return _json_error(error)
            messages.error(request, _errors(error))
        else:
            return _done(
                request,
                _("LoI %(number)s diterima; %(count)d lot dipesan.")
                % {"number": investment.number, "count": len(lots)},
                back,
            )
    plots = list(investment.plots.order_by("code"))
    weights = [p.area_m2 or Decimal("0") for p in plots]
    values = services._split(investment.investment_value, weights, "0.01")
    workforce = services._split(investment.workforce, weights, "1")
    rows = [
        {"plot": p, "value": v, "workforce": w, "holder": p.loi_reservation()}
        for p, v, w in zip(plots, values, workforce)
    ]
    return render_page(
        request,
        "admin/kawasan/accept_loi.html",
        _("Terima LoI %s") % investment.number,
        {"investment": investment, "rows": rows, "back": back},
    )


# --------------------------------------------------------------------------
# Tugas tim
# --------------------------------------------------------------------------


@officer_view
def tasks(request):
    user = request.user
    queryset = KawasanTask.objects.select_related(
        "request", "lot__plot", "directorate", "assignee", "step"
    )
    scope = request.GET.get("lingkup") or "saya"
    if scope == "saya":
        queryset = queryset.filter(
            Q(assignee=user) | Q(assignee__isnull=True, directorate__members=user)
        ).distinct()
    status = request.GET.get("status") or "terbuka"
    if status == "terbuka":
        queryset = queryset.exclude(status=enums.TaskStatus.DONE)
    elif status == "terlambat":
        queryset = queryset.exclude(status=enums.TaskStatus.DONE).filter(
            due_date__lt=timezone.localdate()
        )
    elif status in enums.TaskStatus.values:
        queryset = queryset.filter(status=status)
    directorate = request.GET.get("direktorat") or ""
    if directorate.isdigit():
        queryset = queryset.filter(directorate_id=directorate)
    form = TaskForm(request.POST or None)
    if request.method == "POST":
        if not (user.is_superuser or user.has_perm("kawasan.add_kawasantask")):
            raise PermissionDenied
        if form.is_valid():
            task = form.save(commit=False)
            task.created_by = user
            task.save()
            messages.success(request, _("Tugas ditambahkan."))
            return redirect(request.get_full_path())
    return render_page(
        request,
        "admin/kawasan/tasks.html",
        _("Tugas tim"),
        {
            "tasks": queryset.order_by("status", "due_date", "pk")[:500],
            "scope": scope,
            "status": status,
            "directorate": directorate,
            "directorates": Directorate.objects.filter(is_active=True),
            "statuses": enums.TaskStatus.choices,
            "form": form,
            "can_add": user.is_superuser or user.has_perm("kawasan.add_kawasantask"),
            "today": timezone.localdate(),
        },
    )


@officer_view
@require_POST
def task_status(request, pk):
    task = get_object_or_404(KawasanTask, pk=pk)
    try:
        services.set_task_status(task, request.user, request.POST.get("status", ""))
    except ValidationError as error:
        return _done(request, _errors(error), _back(request, "kawasan-tasks"), True)
    return _done(request, _("Status tugas disimpan."), _back(request, "kawasan-tasks"))


# --------------------------------------------------------------------------
# Register perusahaan / booking
# --------------------------------------------------------------------------


def _register_rows():
    rows = []
    for register in CompanyRegister.objects.prefetch_related(
        "lots__plot"
    ).select_related("investment_request"):
        parts = spatial.register_lot_areas(register)
        rows.append(
            {
                "register": register,
                "area": spatial.register_area(register),
                "lots": parts,
                "color": enums.REGISTER_COLORS[register.status],
            }
        )
    return rows


@officer_view
def registers(request):
    user = request.user
    can_change = user.is_superuser or user.has_perm("kawasan.change_companyregister")
    if request.method == "POST":
        if not can_change:
            raise PermissionDenied
        register = get_object_or_404(CompanyRegister, pk=request.POST.get("id", "0"))
        status = request.POST.get("status", "")
        if status in enums.RegisterStatus.values:
            register.status = status
        register.note = (request.POST.get("catatan", "") or "")[:500]
        register.save()
        return _done(
            request,
            _("Register %s disimpan.") % register.name,
            reverse("kawasan-registers"),
        )
    rows = _register_rows()
    totals = {
        key: sum((r["area"] for r in rows if r["register"].status == key), Decimal("0"))
        for key in enums.RegisterStatus.values
    }
    return render_page(
        request,
        "admin/kawasan/registers.html",
        _("Register perusahaan / booking"),
        {
            "rows": rows,
            "statuses": enums.RegisterStatus.choices,
            "totals": totals,
            "can_change": can_change,
            "can_add": user.is_superuser
            or user.has_perm("kawasan.add_companyregister"),
        },
    )


@officer_view
def registers_print(request):
    rows = _register_rows()
    return TemplateResponse(
        request,
        "admin/kawasan/registers_print.html",
        {
            "rows": rows,
            "printed_at": timezone.localtime(),
            "config": KawasanSettings.load(),
            "title": _("Register perusahaan / booking"),
        },
    )


# --------------------------------------------------------------------------
# Rekap status kawasan
# --------------------------------------------------------------------------


def _recap_context(request):
    lots = Lot.objects.all()
    region = request.GET.get("wilayah") or ""
    if region.isdigit():
        lots = lots.filter(region_id=region)
    data = services.recap(lots)
    return {
        "recap": data,
        "region": region,
        "regions": Region.objects.all(),
        "printed_at": timezone.localtime(),
    }


@officer_view
def recap(request):
    return render_page(
        request,
        "admin/kawasan/recap.html",
        _("Rekap status kawasan"),
        _recap_context(request),
    )


@officer_view
def recap_print(request):
    context = _recap_context(request)
    context.update(
        {
            "title": _("Rekap status kawasan"),
            "config": KawasanSettings.load(),
            "map_center": _map_center(),
            "data_url": reverse("kawasan-map-data"),
        }
    )
    return TemplateResponse(request, "admin/kawasan/recap_print.html", context)
