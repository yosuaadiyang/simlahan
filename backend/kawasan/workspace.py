"""Ruang kerja kawasan (/admin/kawasan/peta/): data JSON dan aksi yang dipakai
satu layar peta, permohonan LoI, papan alur, tugas, Korwil, register, rekap,
serta impor lapisan/lot/batas.

Aturan bisnisnya tetap di ``services``; berkas ini hanya merangkai data untuk
layar dan memeriksa hak akses.
"""

import os

from django import forms
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Count, DecimalField, Q, Sum
from django.db.models.functions import Coalesce
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.template.loader import render_to_string
from django.template.response import TemplateResponse
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST

from alokasi.models import InvestmentRequest
from asetlahan.enums import OverlayKind
from kawasan import enums, impor_lot, native, services, spatial
from kawasan.forms import LotEditForm, TaskForm
from kawasan.models import (
    CompanyRegister,
    Directorate,
    KawasanSettings,
    KawasanTask,
    Lot,
    Region,
    RequestRoute,
)
from kawasan.views import (
    IMPORT_SOURCE,
    LIVE_TOPICS,
    _done,
    _lot_detail,
    _lot_queryset,
    _map_center,
    officer_view,
)
from utils.native import is_native

MAX_IMPORT_BYTES = 50 * 1024 * 1024
# Tugas selesai yang masih ditampilkan di papan tugas (hari).
DONE_TASK_DAYS = 14


def _person(user) -> str:
    return (user.get_full_name() or user.username) if user is not None else ""


def _num(value) -> float:
    return float(value or 0)


def _iso(value) -> str:
    return value.isoformat() if value else ""


def _moment(value) -> str:
    return timezone.localtime(value).strftime("%d-%m-%Y %H.%M") if value else ""


# --------------------------------------------------------------------------
# Hak akses
# --------------------------------------------------------------------------


def can_view_requests(user) -> bool:
    """Rincian permohonan (kontak, berkas) hanya untuk yang boleh membuka data
    permintaan investasi; ringkasannya terlihat di papan seperti biasa."""
    return user.is_superuser or user.has_perm("alokasi.view_investmentrequest")


def can_import_layer(user) -> bool:
    return user.is_superuser or user.has_perm("asetlahan.add_mapoverlay")


def can_delete_layer(user) -> bool:
    return user.is_superuser or user.has_perm("asetlahan.delete_mapoverlay")


def can_import_lots(user) -> bool:
    return user.is_superuser or (
        user.has_perm("kawasan.add_lot") and user.has_perm("kawasan.change_lot")
    )


def can_import_areas(user) -> bool:
    return user.is_superuser or (
        user.has_perm("kawasan.change_region") and user.has_perm("kawasan.change_zone")
    )


def permissions(user) -> dict:
    return {
        "lot": services.can_edit_lots(user),
        "tahap": services.can_change_stage(user),
        "permohonan": can_view_requests(user),
        "terima": services.can_accept_loi(user),
        "tugas": user.is_superuser or user.has_perm("kawasan.add_kawasantask"),
        "register": user.is_superuser
        or user.has_perm("kawasan.change_companyregister"),
        "register_baru": user.is_superuser
        or user.has_perm("kawasan.add_companyregister"),
        "impor_lapisan": can_import_layer(user),
        "hapus_lapisan": can_delete_layer(user),
        "impor_lot": can_import_lots(user),
        "impor_batas": can_import_areas(user),
        "korwil": user.has_perm("operasi.view_korwil"),
    }


# --------------------------------------------------------------------------
# Halaman
# --------------------------------------------------------------------------


@officer_view
def map_page(request):
    """Ruang kerja satu layar. Isinya dimuat lewat JSON (data peta di
    ``kawasan-map-data``, panel lain di ``kawasan-work``)."""
    if is_native(request):
        return native.staff_page(request)
    user = request.user
    number = "NOMOR"
    urls = {
        "data": reverse("kawasan-map-data"),
        "work": reverse("kawasan-work"),
        "lot": reverse("kawasan-lot", args=[0]),
        "lot_action": reverse("kawasan-lot-action", args=[0]),
        "lot_edit": reverse("kawasan-lot-edit", args=[0]),
        "overlay": reverse("kawasan-overlay", args=[0]),
        "live": reverse("kawasan-live", args=[0]),
        "new": reverse("kawasan-new-requests"),
        "request": reverse("kawasan-request", args=[number]),
        "forward": reverse("kawasan-forward", args=[number]),
        "accept": reverse("kawasan-accept-loi", args=[number]),
        "task_new": reverse("kawasan-task-create"),
        "task_status": reverse("kawasan-task-status", args=[0]),
        "registers": reverse("kawasan-registers"),
        "registers_print": reverse("kawasan-registers-print"),
        "register_add": reverse("admin:kawasan_companyregister_add"),
        "recap": reverse("kawasan-recap-data"),
        "import": reverse("kawasan-import"),
        "layer_delete": reverse("kawasan-layer-delete", args=[0]),
        "lots_kml": reverse("kawasan-lots-kml"),
        "attachment": reverse("kawasan-map-attachment"),
    }
    return TemplateResponse(
        request,
        "admin/kawasan/ruang_kerja.html",
        {
            "title": _("Ruang kerja kawasan"),
            "config": KawasanSettings.load(),
            "map_center": _map_center(),
            "urls": urls,
            "permissions": permissions(user),
            "overlay_kinds": OverlayKind.choices,
            "person": _person(user),
            "roles": ", ".join(user.groups.values_list("name", flat=True)[:3]),
            "topics": {
                "map": LIVE_TOPICS["kawasan-map"].split(","),
                "work": LIVE_TOPICS["kawasan-work"].split(","),
            },
        },
    )


# --------------------------------------------------------------------------
# Permohonan, tugas, register, Korwil
# --------------------------------------------------------------------------


def _request_row(investment, route, steps, user, lots) -> dict:
    step = route.step if route is not None else None
    return {
        "number": investment.number,
        "project": investment.project_name,
        "company": investment.applicant.name,
        "sector": investment.sector.name if investment.sector_id else "",
        "status": investment.status,
        "status_label": investment.get_status_display(),
        "submitted": _iso(timezone.localtime(investment.submitted_at).date()),
        "value": _num(investment.investment_value),
        "workforce": investment.workforce or 0,
        "area_m2": _num(investment.requested_area_m2)
        or sum(_num(p.area_m2) for p in investment.plots.all()),
        "plots": [p.code for p in investment.plots.all()],
        "lots": [lots[p.pk] for p in investment.plots.all() if p.pk in lots],
        "drawn": investment.requested_area is not None,
        "step_id": step.pk if step else None,
        "step": step.label if step else _("Alur selesai"),
        "directorate_id": step.directorate_id if step else None,
        "directorate": step.directorate.label if step else "",
        "progress": (services.route_progress(route, steps)["percent"] if route else 0),
        "days": (timezone.now() - route.moved_at).days if route else 0,
        "accepted": bool(route and route.loi_accepted_at),
        "can_forward": bool(route)
        and route.step_id is not None
        and services.can_forward(user, route),
        "can_accept": services.can_accept_loi(user)
        and investment.status in services.LOI_ACCEPT_STATUSES
        and bool(investment.plots.all())
        and not (route and route.loi_accepted_at),
    }


def _requests(user, steps) -> list[dict]:
    queryset = InvestmentRequest.objects.filter(
        status__in=services.OPEN_REQUEST_STATUSES
    )
    for investment in queryset.filter(route__isnull=True):
        services.ensure_route(investment)
    items = list(
        queryset.select_related("applicant", "sector", "route__step__directorate")
        .prefetch_related("plots")
        .order_by("-submitted_at", "-pk")
    )
    lots = dict(
        Lot.objects.filter(plot__investment_requests__in=items).values_list(
            "plot_id", "pk"
        )
    )
    return [
        _request_row(item, getattr(item, "route", None), steps, user, lots)
        for item in items
    ]


def _tasks(user) -> list[dict]:
    recent = timezone.now() - timezone.timedelta(days=DONE_TASK_DAYS)
    queryset = (
        KawasanTask.objects.filter(
            ~Q(status=enums.TaskStatus.DONE) | Q(done_at__gte=recent)
        )
        .select_related("request", "lot__plot", "directorate", "assignee")
        .prefetch_related("directorate__members")
        .order_by("status", "due_date", "pk")[:400]
    )
    manages = user.is_superuser or user.has_perm("kawasan.change_kawasantask")
    rows = []
    for task in queryset:
        member = bool(task.directorate_id) and any(
            person.pk == user.pk for person in task.directorate.members.all()
        )
        mine = task.assignee_id == user.pk or (task.assignee_id is None and member)
        rows.append(
            {
                "id": task.pk,
                "title": task.title,
                "status": task.status,
                "status_label": task.get_status_display(),
                "due": _iso(task.due_date),
                "overdue": task.is_overdue,
                "directorate": task.directorate.label if task.directorate_id else "",
                "directorate_id": task.directorate_id,
                "assignee": _person(task.assignee),
                "mine": mine,
                "note": task.note,
                "request": task.request.number if task.request_id else "",
                "lot": task.lot.code if task.lot_id else "",
                "lot_id": task.lot_id,
                "can_update": manages or task.assignee_id == user.pk or member,
            }
        )
    return rows


def _registers(user) -> list[dict]:
    rows = []
    for register in CompanyRegister.objects.prefetch_related(
        "lots__plot"
    ).select_related("investment_request"):
        rows.append(
            {
                "id": register.pk,
                "name": register.name,
                "status": register.status,
                "status_label": register.get_status_display(),
                "color": enums.REGISTER_COLORS[register.status],
                "activity": register.activity,
                "note": register.note,
                "request": (
                    register.investment_request.number
                    if register.investment_request_id
                    else ""
                ),
                "area_m2": _num(spatial.register_area(register)),
                "lots": [
                    {"id": lot.pk, "code": lot.code, "area_m2": _num(area)}
                    for lot, area in spatial.register_lot_areas(register)
                ],
                "drawn": register.geometry is not None,
                "url": reverse(
                    "admin:kawasan_companyregister_change", args=[register.pk]
                ),
            }
        )
    return rows


def _korwil(user) -> list[dict]:
    """Pembebasan lahan per Korwil: keluarga terdata/bebas dan bidang yang
    sudah dikuasai, dalam cakupan Korwil pengguna."""
    if not user.has_perm("operasi.view_korwil"):
        return []
    from operasi import geo as operasi_geo
    from operasi import services as operasi_services
    from operasi.enums import CONTROL_COLORS, ControlStatus

    stats = operasi_services.korwil_stats(user)
    plots: dict[int, dict] = {}
    if user.has_perm("operasi.view_landplot"):
        from operasi.spatial import visible_plots

        size = Coalesce(
            "official_area_ha",
            "measured_area_ha",
            0,
            output_field=DecimalField(max_digits=16, decimal_places=4),
        )
        for row in (
            visible_plots(user)
            .exclude(korwil=None)
            .order_by()
            .values("korwil", "control_status")
            .annotate(n=Count("pk"), area=Sum(size))
        ):
            plots.setdefault(row["korwil"], {})[row["control_status"]] = {
                "n": row["n"],
                "area_ha": _num(row["area"]),
            }
    rows = []
    for korwil in operasi_geo.visible_korwils(user).select_related("coordinator"):
        stat = stats.get(korwil.pk, {})
        rows.append(
            {
                "id": korwil.pk,
                "code": korwil.code,
                "name": korwil.name,
                "color": korwil.color,
                "coordinator": _person(korwil.coordinator),
                "villages": korwil.villages,
                "families": stat.get("total", 0),
                "released": stat.get("released", 0),
                "released_pct": stat.get("released_pct") or 0,
                "support_pct": stat.get("pro_pct") or 0,
                "control": [
                    {
                        "key": status,
                        "label": str(ControlStatus(status).label),
                        "color": CONTROL_COLORS[status],
                        **plots.get(korwil.pk, {}).get(status, {"n": 0, "area_ha": 0}),
                    }
                    for status in ControlStatus.values
                ],
                "drawn": korwil.geometry is not None,
            }
        )
    return rows


@officer_view
def work_data(request):
    """Semua isi panel ruang kerja selain peta (dimuat ulang saat berubah)."""
    user = request.user
    steps = services.active_steps()
    return JsonResponse(
        {
            "requests": _requests(user, steps),
            "steps": [
                {
                    "id": step.pk,
                    "order": step.order,
                    "label": step.label,
                    "action": step.action,
                    "days": step.task_days,
                    "directorate": step.directorate.label,
                    "directorate_id": step.directorate_id,
                }
                for step in steps
            ],
            "tasks": _tasks(user),
            "task_statuses": [
                {"key": key, "label": str(label)}
                for key, label in enums.TaskStatus.choices
            ],
            "workload": [
                {
                    "id": row["directorate"].pk,
                    "name": row["directorate"].name,
                    "label": row["directorate"].label,
                    "requests": row["requests"],
                    "tasks": row["tasks"],
                    "overdue": row["overdue"],
                }
                for row in services.workload()
            ],
            "directorates": [
                {"id": d.pk, "label": d.label}
                for d in Directorate.objects.filter(is_active=True)
            ],
            "registers": _registers(user),
            "register_statuses": [
                {"key": key, "label": str(label), "color": enums.REGISTER_COLORS[key]}
                for key, label in enums.RegisterStatus.choices
            ],
            "korwil": _korwil(user),
            "now": timezone.now().isoformat(),
        }
    )


# --------------------------------------------------------------------------
# Rincian permohonan
# --------------------------------------------------------------------------


def _files(investment) -> list[dict]:
    rows = []
    for field, kind, label, name in (
        ("signed_loi", "investasi_loi", _("LoI bertanda tangan"), "signed_loi_name"),
        ("area_map", "investasi_peta", _("Peta area"), "area_map_name"),
        ("attachment", "investasi", _("Lampiran"), "attachment_name"),
    ):
        if getattr(investment, field):
            rows.append(
                {
                    "label": label,
                    "name": getattr(investment, name) or label,
                    "url": reverse("alokasi-officer-file", args=[kind, investment.pk]),
                }
            )
    return rows


def request_payload(investment, user) -> dict:
    route = (
        RequestRoute.objects.filter(request=investment)
        .select_related("step__directorate", "loi_accepted_by")
        .first()
    )
    steps = services.active_steps()
    lots = {
        lot.plot_id: lot
        for lot in Lot.objects.filter(plot__in=investment.plots.all()).select_related(
            "stage"
        )
    }
    data = _request_row(
        investment, route, steps, user, {key: lot.pk for key, lot in lots.items()}
    )
    applicant = investment.applicant
    order = route.step.order if route and route.step_id else None
    data.update(
        {
            "activity": investment.activity,
            "scheme": investment.get_scheme_display(),
            "capital": investment.get_capital_origin_display(),
            "country": investment.origin_country,
            "term_years": investment.term_years,
            "target_start": _iso(investment.target_start),
            "water": investment.water_m3_day,
            "power": investment.power_kva,
            "waste": investment.waste_management,
            "website": investment.website,
            "note": investment.investor_note,
            "signer": ", ".join(
                filter(None, [investment.signer_name, investment.signer_position])
            ),
            "contact": {
                "name": applicant.pic_name,
                "email": applicant.user.email,
                "phone": applicant.phone,
                "address": ", ".join(filter(None, [applicant.address, applicant.city])),
                # LoI bisa dikirim sebelum surel akunnya dikonfirmasi.
                "active": applicant.user.is_active,
            },
            "assigned": _person(investment.assigned_to),
            "files": _files(investment),
            "plot_rows": [
                {
                    "code": plot.code,
                    "name": plot.name,
                    "area_m2": _num(plot.area_m2),
                    "lot_id": lots[plot.pk].pk if plot.pk in lots else None,
                    "stage": (
                        lots[plot.pk].stage.name
                        if plot.pk in lots and lots[plot.pk].stage_id
                        else ""
                    ),
                    "status": plot.get_status_display(),
                }
                for plot in investment.plots.order_by("code")
            ],
            "accepted_at": _moment(route.loi_accepted_at) if route else "",
            "accepted_by": _person(route.loi_accepted_by) if route else "",
            "path": [
                {
                    "id": step.pk,
                    "label": step.label,
                    "directorate": step.directorate.label,
                    "done": route is not None and (order is None or step.order < order),
                    "current": order == step.order,
                    "later": order is not None and step.order > order,
                }
                for step in steps
            ],
            "route_events": [
                {
                    "time": event.created_at.isoformat(),
                    "at": _moment(event.created_at),
                    "step": event.step_label,
                    "directorate": event.directorate_label,
                    "note": event.note,
                    "by": _person(event.actor),
                }
                for event in (route.events.select_related("actor") if route else [])
            ],
            "events": [
                {
                    "time": event.created_at.isoformat(),
                    "at": _moment(event.created_at),
                    "status": event.get_status_display(),
                    "note": event.note,
                    "by": _person(event.actor),
                }
                for event in investment.events.select_related("actor").order_by(
                    "-created_at", "-pk"
                )
            ],
            "url": reverse(
                "admin:alokasi_investmentrequest_change", args=[investment.pk]
            ),
        }
    )
    return data


@officer_view
def request_detail(request, number):
    if not can_view_requests(request.user):
        raise PermissionDenied
    investment = get_object_or_404(
        InvestmentRequest.objects.select_related(
            "applicant__user", "sector", "assigned_to"
        ),
        number=number,
    )
    return JsonResponse(request_payload(investment, request.user))


# --------------------------------------------------------------------------
# Rekap
# --------------------------------------------------------------------------


def _recap_row(row: dict) -> dict:
    return {
        "label": str(row["label"]),
        "region": str(row.get("region", "")),
        "lots": row["lots"],
        "area_m2": _num(row["area"]),
        "loi": row["loi"],
        "investors": row["investors"],
        "forest_hpl_m2": _num(row["forest_hpl"]),
        "hpl_done": row["hpl_done"],
        "pl_done": row["pl_done"],
        "cc_m2": _num(row["cc_m2"]),
        "investment": _num(row["investment"]),
        "workforce": row["workforce"],
    }


@officer_view
def recap_data(request):
    lots = Lot.objects.all()
    region = request.GET.get("wilayah") or ""
    if region.isdigit():
        lots = lots.filter(region_id=region)
    data = services.recap(lots)
    query = f"?wilayah={region}" if region.isdigit() else ""
    return JsonResponse(
        {
            "total": _recap_row(data["total"]),
            "regions": [_recap_row(row) for row in data["regions"]],
            "zones": [_recap_row(row) for row in data["zones"]],
            "forest": [
                {"label": key, "area_m2": _num(value)} for key, value in data["forest"]
            ],
            "stage_groups": [
                {
                    "label": str(group["label"]),
                    "color": group["color"],
                    "lots": group["lots"],
                    "area_m2": _num(group["area"]),
                    "percent": group["percent"],
                }
                for group in data["stage_groups"]
            ],
            "registers": data["registers"],
            "region": region,
            "region_choices": [
                {"id": item.pk, "name": item.name} for item in Region.objects.all()
            ],
            "print_url": reverse("kawasan-recap-print") + query,
        }
    )


# --------------------------------------------------------------------------
# Formulir di dalam dialog (ubah lot, tugas baru)
# --------------------------------------------------------------------------


def _form_html(request, form, context=None) -> str:
    return render_to_string(
        "admin/kawasan/_formulir.html", {"form": form, **(context or {})}, request
    )


@officer_view
def lot_edit(request, pk):
    """GET: isi formulir (HTML) untuk dialog; POST: simpan lalu kembalikan
    rincian lot terbaru."""
    if not services.can_edit_lots(request.user):
        raise PermissionDenied
    lot = get_object_or_404(Lot.objects.select_related("plot"), pk=pk)
    form = LotEditForm(request.POST or None, instance=lot)
    if is_native(request):
        if request.method != "POST" or not form.is_valid():
            return native.lot_page(
                request, lot.code, edit_form=form if form.is_bound else None
            )
        form.save()
        return _done(request, _("Lot diperbarui."), native.manage_url(lot))
    if request.method != "POST":
        return JsonResponse({"title": lot.code, "html": _form_html(request, form)})
    if not form.is_valid():
        return JsonResponse(
            {"error": form.errors_text(), "html": _form_html(request, form)}, status=400
        )
    form.save()
    lot = get_object_or_404(_lot_queryset(), pk=pk)
    return JsonResponse(_lot_detail(lot, request.user))


@officer_view
def task_create(request):
    user = request.user
    if not (user.is_superuser or user.has_perm("kawasan.add_kawasantask")):
        raise PermissionDenied
    initial = {}
    if request.GET.get("lot", "").isdigit():
        initial["lot"] = int(request.GET["lot"])
    form = TaskForm(request.POST or None, initial=initial)
    if request.method != "POST":
        return JsonResponse({"html": _form_html(request, form)})
    if not form.is_valid():
        return JsonResponse(
            {"error": form.errors_text(), "html": _form_html(request, form)}, status=400
        )
    task = form.save(commit=False)
    task.created_by = user
    task.save()
    return JsonResponse({"id": task.pk, "message": _("Tugas ditambahkan.")})


# --------------------------------------------------------------------------
# Impor dari peta: lapisan referensi, lot, batas wilayah/zona
# --------------------------------------------------------------------------


class LayerForm(forms.Form):
    name = forms.CharField(
        label=gettext_lazy("Nama lapisan"), max_length=255, required=False
    )
    kind = forms.ChoiceField(
        label=gettext_lazy("Jenis"),
        choices=OverlayKind.choices,
        required=False,
    )
    color = forms.RegexField(
        label=gettext_lazy("Warna"), regex=r"^#[0-9A-Fa-f]{6}$", required=False
    )


def _upload(request):
    """Berkas unggahan yang sudah diperiksa: (isi, nama)."""
    upload = request.FILES.get("berkas")
    if upload is None:
        raise ValidationError(_("Pilih berkas KMZ, KML, GeoJSON, atau SHP (ZIP)."))
    if upload.size > MAX_IMPORT_BYTES:
        raise ValidationError(_("Berkas maksimal 50 MB."))
    return upload.read(), upload.name or "berkas"


def _import_layer(request, data, filename) -> dict:
    from asetlahan.importers import (
        AssetImportError,
        read_overlay_features,
        replace_overlay_features,
    )
    from asetlahan.models import MapOverlay

    form = LayerForm(request.POST)
    if not form.is_valid():
        raise ValidationError([e for errors in form.errors.values() for e in errors])
    try:
        features = read_overlay_features(data, filename)
    except AssetImportError as error:
        raise ValidationError(str(error))
    title = form.cleaned_data["name"].strip() or os.path.splitext(filename)[0]
    with transaction.atomic():
        overlay = MapOverlay.objects.create(
            name=title[:255],
            kind=form.cleaned_data["kind"] or OverlayKind.OTHER,
            color=form.cleaned_data["color"],
            source=f"{IMPORT_SOURCE}: {filename}"[:255],
        )
        count = replace_overlay_features(overlay, features)
    return {
        "message": _("%(count)d objek masuk ke lapisan %(name)s.")
        % {"count": count, "name": overlay.name},
        "overlay": {
            "id": overlay.pk,
            "name": overlay.name,
            "kind": overlay.get_kind_display(),
            "color": overlay.display_color,
            "removable": True,
        },
    }


def _import_lots(request, data, filename, dry_run: bool) -> dict:
    prefix = (request.POST.get("awalan") or "KR-").strip()[:8]
    rows = impor_lot.read_file(data, filename, prefix)
    if dry_run:
        return {"preview": impor_lot.preview(rows)}
    result = impor_lot.apply(rows)
    return {
        "message": _(
            "Impor lot selesai: %(created)d baru, %(updated)d diperbarui, "
            "%(regions)d wilayah dan %(zones)d zona baru."
        )
        % result,
        "result": result,
    }


def _import_areas(request, data, filename, dry_run: bool) -> dict:
    target = request.POST.get("jenis_batas", "zona")
    rows = impor_lot.read_areas(data, filename, target)
    if dry_run:
        return {"preview": impor_lot.preview_areas(rows, target)}
    result = impor_lot.apply_areas(rows, target)
    return {
        "message": _("Impor batas selesai: %(created)d baru, %(updated)d diperbarui.")
        % result,
        "result": result,
    }


@officer_view
@require_POST
def import_file(request):
    user = request.user
    target = request.POST.get("tujuan", "")
    allowed = {
        "lapisan": can_import_layer,
        "lot": can_import_lots,
        "batas": can_import_areas,
    }.get(target)
    if allowed is None:
        return JsonResponse({"error": _("Pilih tujuan impor.")}, status=400)
    if not allowed(user):
        raise PermissionDenied
    dry_run = request.POST.get("coba") == "1"
    try:
        data, filename = _upload(request)
        if target == "lapisan":
            body = _import_layer(request, data, filename)
        elif target == "lot":
            body = _import_lots(request, data, filename, dry_run)
        else:
            body = _import_areas(request, data, filename, dry_run)
    except ValidationError as error:
        return JsonResponse({"error": " ".join(error.messages)}, status=400)
    except impor_lot.LotImportError as error:
        return JsonResponse({"error": str(error)}, status=400)
    return JsonResponse(body)


@officer_view
@require_POST
def layer_delete(request, pk):
    """Hapus lapisan yang diimpor dari ruang kerja ini (lapisan lain dikelola
    di Lapisan peta referensi)."""
    from asetlahan.models import MapOverlay

    if not can_delete_layer(request.user):
        raise PermissionDenied
    overlay = get_object_or_404(
        MapOverlay, pk=pk, source__startswith=f"{IMPORT_SOURCE}:"
    )
    name = overlay.name
    overlay.delete()
    return JsonResponse({"message": _("Lapisan %s dihapus.") % name})
