"""Alur kerja Kerja Sama Kawasan.

- alur internal permintaan investasi antar direktorat + tugas otomatis;
- terima LoI multi-lot (lot dipesan, investor terisi, nilai dibagi luas);
- tahap kerja sama & jalur HPL/PL/Clean & Clear per lot;
- status publik lot dan rekap per wilayah/zona.
"""

import datetime
import hashlib
import json
from collections import OrderedDict
from decimal import ROUND_HALF_UP, Decimal

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Count, Min, Q
from django.utils import timezone
from django.utils.translation import gettext as _

from alokasi import enums as alokasi_enums
from alokasi.models import InvestmentEvent, InvestmentRequest, LandPlot
from kawasan import enums
from kawasan.models import (
    CompanyRegister,
    Directorate,
    KawasanSettings,
    KawasanTask,
    Lot,
    RequestRoute,
    RouteEvent,
    RouteStep,
    Stage,
    StageEvent,
)

S = alokasi_enums.InvestmentStatus
OPEN_REQUEST_STATUSES = (S.SUBMITTED, S.REVIEW, S.CONSULTATION, S.OFFERED, S.ACCEPTED)
LOI_ACCEPT_STATUSES = (S.SUBMITTED, S.REVIEW, S.CONSULTATION)
ZERO = Decimal("0")


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValidationError(message)


# --------------------------------------------------------------------------
# Hak akses
# --------------------------------------------------------------------------


def can_view(user) -> bool:
    return bool(
        user.is_active
        and user.is_staff
        and (user.is_superuser or user.has_perm("kawasan.view_lot"))
    )


def can_edit_lots(user) -> bool:
    return user.is_superuser or user.has_perm("kawasan.change_lot")


def can_change_stage(user) -> bool:
    return user.is_superuser or user.has_perm("kawasan.change_lot_stage")


def can_accept_loi(user) -> bool:
    return user.is_superuser or user.has_perm("alokasi.process_investmentrequest")


def can_manage_routes(user) -> bool:
    return user.is_superuser or user.has_perm("kawasan.forward_requestroute")


def can_forward(user, route: RequestRoute) -> bool:
    """Pengelola alur dapat meneruskan semua permohonan; anggota direktorat
    hanya permohonan yang sedang berada di langkah direktoratnya."""
    if can_manage_routes(user):
        return True
    if route.step_id is None or not can_view(user):
        return False
    return route.step.directorate.members.filter(pk=user.pk).exists()


def can_update_task(user, task: KawasanTask) -> bool:
    if user.is_superuser or user.has_perm("kawasan.change_kawasantask"):
        return True
    if task.assignee_id == user.pk:
        return True
    return bool(
        task.directorate_id and task.directorate.members.filter(pk=user.pk).exists()
    )


# --------------------------------------------------------------------------
# Alur antar direktorat
# --------------------------------------------------------------------------


def active_steps() -> list[RouteStep]:
    return list(
        RouteStep.objects.filter(is_active=True, directorate__is_active=True)
        .select_related("directorate")
        .order_by("order")
    )


def route_progress(route: RequestRoute, steps=None) -> dict:
    steps = steps if steps is not None else active_steps()
    total = len(steps)
    if route.step_id is None:
        index = total
    else:
        index = next((i for i, s in enumerate(steps) if s.pk == route.step_id), 0)
    percent = round(index * 100 / total) if total else 100
    return {"index": index, "total": total, "percent": percent}


def _task_assignee(directorate: Directorate):
    members = list(directorate.members.filter(is_active=True)[:2])
    return members[0] if len(members) == 1 else None


def _create_step_task(route: RequestRoute, step: RouteStep, actor=None):
    investment = route.request
    return KawasanTask.objects.create(
        title=f"{step.label}: {investment.number} – {investment.project_name}"[:255],
        request=investment,
        step=step,
        directorate=step.directorate,
        assignee=_task_assignee(step.directorate),
        due_date=timezone.localdate() + datetime.timedelta(days=step.task_days),
        note=step.action,
        created_by=actor,
    )


def _notify_directorate(step: RouteStep, investment: InvestmentRequest, note: str):
    from alokasi import investment_services as inv
    from alokasi import services as alokasi_services

    emails = list(
        step.directorate.members.filter(is_active=True)
        .exclude(email="")
        .values_list("email", flat=True)
    )
    if not emails:
        return
    lines = [
        _("Permintaan investasi %(number)s – %(project)s masuk ke langkah: %(step)s.")
        % {
            "number": investment.number,
            "project": investment.project_name,
            "step": step.label,
        },
    ]
    if step.action:
        lines.append(_("Tindakan: %s") % step.action)
    if note:
        lines += ["", _("Catatan disposisi:"), note]
    lines += ["", _("Buka di panel petugas: %s") % inv.admin_url(investment)]
    alokasi_services.send_email(
        sorted(set(emails)),
        _("Disposisi %(number)s: %(step)s")
        % {"number": investment.number, "step": step.label},
        "\n".join(lines),
    )


@transaction.atomic
def ensure_route(investment: InvestmentRequest, actor=None) -> RequestRoute:
    """Buat posisi alur untuk permintaan baru (langkah pertama + tugasnya)."""
    route = RequestRoute.objects.filter(request=investment).first()
    if route is not None:
        return route
    steps = active_steps()
    first = steps[0] if steps else None
    route = RequestRoute.objects.create(request=investment, step=first)
    if first is not None:
        RouteEvent.objects.create(
            route=route,
            step=first,
            step_label=first.label,
            directorate_label=first.directorate.label,
            note=_("Permohonan masuk."),
            actor=actor,
        )
        _create_step_task(route, first, actor)
        transaction.on_commit(lambda: _notify_directorate(first, investment, ""))
    return route


@transaction.atomic
def forward(investment: InvestmentRequest, user, target, note: str = ""):
    """Teruskan permohonan ke langkah berikut mana pun (``target`` = RouteStep)
    atau tandai alur selesai (``target`` None)."""
    route = RequestRoute.objects.select_for_update().get(request=investment)
    if not can_forward(user, route):
        raise PermissionDenied
    _require(not investment.is_final, _("Permintaan ini sudah ditutup."))
    note = (note or "").strip()[:500]
    current = route.step
    if target is not None:
        _require(target.is_active, _("Langkah tujuan tidak aktif."))
        _require(
            current is None or target.order > current.order,
            _("Pilih langkah setelah langkah saat ini."),
        )
    else:
        _require(current is not None, _("Alur permohonan ini sudah selesai."))
    KawasanTask.objects.filter(
        request=investment,
        step=current,
        status__in=(enums.TaskStatus.NEW, enums.TaskStatus.IN_PROGRESS),
    ).update(
        status=enums.TaskStatus.DONE, done_at=timezone.now(), modified_at=timezone.now()
    )
    route.step = target
    route.moved_at = timezone.now()
    route.save(update_fields=["step", "moved_at"])
    RouteEvent.objects.create(
        route=route,
        from_step=current,
        step=target,
        step_label=target.label if target else _("Alur internal selesai"),
        directorate_label=target.directorate.label if target else "",
        note=note,
        actor=user,
    )
    if target is not None:
        _create_step_task(route, target, user)
        transaction.on_commit(lambda: _notify_directorate(target, investment, note))
    return route


def workload(routes=None) -> list[dict]:
    """Beban aktif per direktorat: permohonan di langkahnya, tugas terbuka,
    tugas terlambat."""
    today = timezone.localdate()
    open_tasks = KawasanTask.objects.exclude(status=enums.TaskStatus.DONE)
    rows = []
    for directorate in Directorate.objects.filter(is_active=True):
        requests = RequestRoute.objects.filter(
            step__directorate=directorate, request__status__in=OPEN_REQUEST_STATUSES
        ).count()
        tasks = open_tasks.filter(directorate=directorate)
        rows.append(
            {
                "directorate": directorate,
                "requests": requests,
                "tasks": tasks.count(),
                "overdue": tasks.filter(due_date__lt=today).count(),
            }
        )
    return rows


# --------------------------------------------------------------------------
# Tugas
# --------------------------------------------------------------------------


def set_task_status(task: KawasanTask, user, status: str) -> KawasanTask:
    if not can_update_task(user, task):
        raise PermissionDenied
    _require(status in enums.TaskStatus.values, _("Status tugas tidak dikenal."))
    task.status = status
    if status != enums.TaskStatus.NEW and task.assignee_id is None:
        task.assignee = user
    task.save()
    return task


# --------------------------------------------------------------------------
# Lot: profil, tahap, jalur paralel
# --------------------------------------------------------------------------


def lot_for(plot: LandPlot) -> Lot:
    lot = Lot.objects.filter(plot=plot).first()
    if lot is None:
        lot = Lot.objects.create(plot=plot)
    return lot


def stage_by_order(order: int) -> Stage | None:
    return Stage.objects.filter(order=order).first()


def _log(lot, track, old, new, user, note="", stage=None):
    StageEvent.objects.create(
        lot=lot,
        track=track,
        old_value=str(old or "")[:160],
        new_value=str(new or "")[:160],
        stage=stage,
        note=(note or "")[:500],
        actor=user,
    )


def log_admin_changes(lot: Lot, before: dict, user, note: str = "") -> None:
    """Catat riwayat bila tahap / jalur diubah lewat formulir admin."""
    if before.get("stage_id") != lot.stage_id:
        old = Stage.objects.filter(pk=before.get("stage_id")).first()
        _log(
            lot,
            enums.Track.PARTNERSHIP,
            str(old) if old else _("Belum diisi"),
            str(lot.stage) if lot.stage_id else _("Belum diisi"),
            user,
            note,
            lot.stage,
        )
    for track, labels in enums.TRACK_STEPS.items():
        field = f"{track}_step"
        if field in before and before[field] != getattr(lot, field):
            _log(
                lot,
                track,
                labels[before[field]],
                labels[getattr(lot, field)],
                user,
                note,
            )


@transaction.atomic
def set_stage(lot: Lot, user, stage: Stage | None, note: str = "") -> Lot:
    lot = (
        Lot.objects.select_for_update(of=("self",))
        .select_related("stage")
        .get(pk=lot.pk)
    )
    if lot.stage_id == (stage.pk if stage else None):
        return lot
    old = str(lot.stage) if lot.stage_id else _("Belum diisi")
    lot.stage = stage
    lot.save(update_fields=["stage", "modified_at"])
    _log(
        lot,
        enums.Track.PARTNERSHIP,
        old,
        str(stage) if stage else _("Belum diisi"),
        user,
        note,
        stage,
    )
    return lot


@transaction.atomic
def set_track(lot: Lot, user, track: str, step: int, note: str = "") -> Lot:
    _require(track in enums.TRACK_STEPS, _("Jalur tidak dikenal."))
    labels = enums.TRACK_STEPS[track]
    _require(0 <= step < len(labels), _("Tahap jalur tidak dikenal."))
    lot = Lot.objects.select_for_update().get(pk=lot.pk)
    field = f"{track}_step"
    old = getattr(lot, field)
    note = (note or "").strip()[:255]
    fields = ["modified_at"]
    if old != step:
        setattr(lot, field, step)
        fields.append(field)
    if track in (enums.Track.PL, enums.Track.CC) and note:
        setattr(lot, f"{track}_note", note)
        fields.append(f"{track}_note")
    if len(fields) == 1:
        return lot
    lot.save(update_fields=fields)
    _log(lot, track, labels[old], labels[step], user, note)
    return lot


@transaction.atomic
def set_loi_open(lot: Lot, user, is_open: bool) -> Lot:
    """Buka/tutup lot untuk pengajuan LoI dalam satu klik."""
    plot = LandPlot.objects.select_for_update().get(pk=lot.plot_id)
    if is_open:
        _require(
            plot.status
            in (alokasi_enums.PlotStatus.AVAILABLE, alokasi_enums.PlotStatus.CLOSED),
            _("Lot %s sedang dipesan atau sudah terikat; tidak dapat dibuka.")
            % plot.code,
        )
        _require(
            lot.stage_order <= 0,
            _(
                "Lot %s sudah di tahap kerja sama; kembalikan tahapnya ke "
                "Tersedia sebelum dibuka untuk LoI."
            )
            % plot.code,
        )
        plot.status = alokasi_enums.PlotStatus.AVAILABLE
        plot.is_published = True
        if not (plot.offer_allocation or plot.offer_lease):
            plot.offer_allocation = True
        first = stage_by_order(0)
        if lot.stage_id is None and first is not None:
            set_stage(lot, user, first, _("Dibuka untuk LoI."))
            lot.refresh_from_db()
    else:
        _require(
            plot.status == alokasi_enums.PlotStatus.AVAILABLE,
            _("Hanya lot yang tersedia yang dapat ditutup."),
        )
        plot.status = alokasi_enums.PlotStatus.CLOSED
    plot.save()
    _log(
        lot,
        enums.Track.PARTNERSHIP,
        "",
        _("Dibuka untuk LoI") if is_open else _("Ditutup untuk LoI"),
        user,
    )
    return lot


def _split(total, weights: list[Decimal], places: str):
    """Bagi ``total`` sebanding ``weights``; sisa pembulatan ke bobot terbesar
    sehingga jumlah bagian sama persis dengan total."""
    if total is None or not weights:
        return [None] * len(weights)
    weight_sum = sum(weights, ZERO)
    count = len(weights)
    if weight_sum <= 0:
        weights = [Decimal(1)] * count
        weight_sum = Decimal(count)
    quantum = Decimal(places)
    parts = [
        (Decimal(total) * w / weight_sum).quantize(quantum, rounding=ROUND_HALF_UP)
        for w in weights
    ]
    biggest = max(range(count), key=lambda i: weights[i])
    parts[biggest] += Decimal(total) - sum(parts, ZERO)
    return parts


@transaction.atomic
def accept_loi(investment: InvestmentRequest, user, note: str = ""):  # noqa: C901
    """Terima LoI: semua lot dipesan untuk investor, data investor & kontak
    terisi ke tiap lot, nilai investasi & tenaga kerja dibagi sebanding luas,
    tahap kerja sama menjadi LoI, dan investor tercatat di register."""
    from alokasi import investment_services as inv

    if not can_accept_loi(user):
        raise PermissionDenied
    investment = InvestmentRequest.objects.select_for_update().get(pk=investment.pk)
    route = ensure_route(investment, user)
    route = RequestRoute.objects.select_for_update().get(pk=route.pk)
    _require(route.loi_accepted_at is None, _("LoI permintaan ini sudah diterima."))
    _require(
        investment.status in LOI_ACCEPT_STATUSES,
        _("LoI hanya dapat diterima untuk permintaan yang masih ditinjau."),
    )
    plots = list(
        LandPlot.objects.select_for_update()
        .filter(pk__in=investment.plots.values("pk"))
        .order_by("code")
    )
    _require(bool(plots), _("Permintaan ini belum memilih lot/lahan."))
    blocked = []
    for plot in plots:
        holder = plot.loi_reservation()
        if holder is not None and holder.pk != investment.pk:
            blocked.append(f"{plot.code} ({holder.number})")
        elif plot.status not in (
            alokasi_enums.PlotStatus.AVAILABLE,
            alokasi_enums.PlotStatus.RESERVED,
        ):
            blocked.append(f"{plot.code} ({plot.get_status_display().lower()})")
        elif plot.status == alokasi_enums.PlotStatus.RESERVED and holder is None:
            blocked.append(f"{plot.code} ({_('sedang dimohonkan')})")
    _require(
        not blocked,
        _("Lot berikut tidak dapat dipesan: %s.") % ", ".join(blocked),
    )
    applicant = investment.applicant
    weights = [plot.area_m2 or ZERO for plot in plots]
    values = _split(investment.investment_value, weights, "0.01")
    workforce = _split(investment.workforce, weights, "1")
    loi_stage = stage_by_order(1)
    contact = " · ".join(filter(None, [applicant.user.email, applicant.phone]))
    pic = investment.signer_name or applicant.pic_name
    utilities = "; ".join(
        filter(
            None,
            [
                (
                    _("Air %s m³/hari") % investment.water_m3_day
                    if investment.water_m3_day
                    else ""
                ),
                (
                    _("Listrik %s kVA") % investment.power_kva
                    if investment.power_kva
                    else ""
                ),
                (
                    _("Limbah: %s") % investment.waste_management
                    if investment.waste_management
                    else ""
                ),
            ],
        )
    )[:500]
    lots = []
    for plot, value, people in zip(plots, values, workforce):
        plot.status = alokasi_enums.PlotStatus.RESERVED
        plot.save(update_fields=["status", "modified_at"])
        lot = lot_for(plot)
        lot.investor = applicant
        lot.investor_name = applicant.name[:255]
        lot.business_field = (investment.sector.name if investment.sector_id else "")[
            :255
        ]
        lot.building_plan = investment.project_name[:255]
        lot.investment_value = value
        lot.workforce = int(people) if people is not None else None
        lot.utility_needs = utilities
        lot.investment_request = investment
        lot.pic_investor = pic[:255]
        lot.investor_contact = contact[:255]
        if investment.term_years and not lot.term_years:
            lot.term_years = min(investment.term_years, 99)
        lot.save()
        if loi_stage is not None and lot.stage_order < loi_stage.order:
            set_stage(lot, user, loi_stage, _("LoI %s diterima.") % investment.number)
        lots.append(lot)
    register, _created = CompanyRegister.objects.get_or_create(
        name=applicant.name[:255],
        defaults={"status": enums.RegisterStatus.LOI},
    )
    register.status = enums.RegisterStatus.LOI
    register.applicant = applicant
    register.investment_request = investment
    register.activity = register.activity or investment.project_name[:255]
    register.save()
    register.lots.add(*lots)
    route.loi_accepted_at = timezone.now()
    route.loi_accepted_by = user
    route.save(update_fields=["loi_accepted_at", "loi_accepted_by"])
    codes = ", ".join(plot.code for plot in plots)
    summary = _("LoI diterima. Lot dipesan untuk investor: %s.") % codes
    full_note = "\n".join(filter(None, [summary, (note or "").strip()]))
    if investment.status == S.SUBMITTED:
        inv._set_status(investment, S.REVIEW, user, full_note)
    else:
        InvestmentEvent.objects.create(
            request=investment, status=investment.status, note=full_note, actor=user
        )
    if investment.assigned_to_id is None:
        investment.assigned_to = user
        investment.save(update_fields=["assigned_to"])
    transaction.on_commit(lambda: inv._notify_status(investment, full_note))
    return lots


@transaction.atomic
def release_loi(investment: InvestmentRequest, user=None) -> int:
    """Permintaan ditolak/dibatalkan setelah LoI diterima: lot kembali
    tersedia dan tahapnya kembali ke awal."""
    lots = list(
        Lot.objects.select_for_update(of=("self",))
        .filter(investment_request=investment)
        .select_related("plot", "stage")
    )
    from alokasi import services as alokasi_services

    first = stage_by_order(0)
    for lot in lots:
        plot = LandPlot.objects.select_for_update().get(pk=lot.plot_id)
        bound = plot.applications.filter(
            status__in=alokasi_services.RESERVING_STATUSES
        ).exists()
        if plot.status == alokasi_enums.PlotStatus.RESERVED and not bound:
            plot.status = alokasi_enums.PlotStatus.AVAILABLE
            plot.save(update_fields=["status", "modified_at"])
        lot.investment_request = None
        lot.investor = None
        lot.save()
        if first is not None and lot.stage_order > 0:
            set_stage(
                lot,
                user,
                first,
                _("Permintaan %(number)s %(status)s; lot dibuka kembali.")
                % {
                    "number": investment.number,
                    "status": investment.get_status_display().lower(),
                },
            )
    CompanyRegister.objects.filter(
        investment_request=investment, status=enums.RegisterStatus.LOI
    ).update(status=enums.RegisterStatus.BOOKING, modified_at=timezone.now())
    KawasanTask.objects.filter(request=investment).exclude(
        status=enums.TaskStatus.DONE
    ).update(
        status=enums.TaskStatus.DONE, done_at=timezone.now(), modified_at=timezone.now()
    )
    return len(lots)


# --------------------------------------------------------------------------
# Status publik & tanggal tahap
# --------------------------------------------------------------------------


def open_request_plot_ids() -> set[int]:
    return set(
        InvestmentRequest.objects.filter(
            status__in=(S.SUBMITTED, S.REVIEW, S.CONSULTATION)
        ).values_list("plots", flat=True)
    ) - {None}


def public_status(lot: Lot, pending_ids=None, config=None) -> str:
    config = config or KawasanSettings.load()
    pending_ids = pending_ids if pending_ids is not None else open_request_plot_ids()
    P = enums.PublicStatus
    plot = lot.plot
    if lot.public_visibility == enums.PublicVisibility.SHOW:
        return P.ACTIVE
    order = lot.stage_order
    if order >= config.public_activity_from:
        return P.ACTIVE
    if plot.status in (
        alokasi_enums.PlotStatus.ALLOCATED,
        alokasi_enums.PlotStatus.LEASED,
    ):
        return P.ACTIVE
    if order >= 1 or plot.status == alokasi_enums.PlotStatus.RESERVED:
        return P.RESERVED
    if order < 0 or plot.status == alokasi_enums.PlotStatus.CLOSED:
        return P.INFO
    if plot.pk in pending_ids:
        return P.VERIFYING
    return P.AVAILABLE


def loi_open(lot: Lot, status: str) -> bool:
    plot = lot.plot
    return (
        status in enums.LOI_OPEN_STATUSES
        and plot.is_available
        and (plot.offer_allocation or plot.offer_lease)
        and (lot.land_use is None or lot.land_use.allow_loi)
    )


def _held_lots(config):
    """Lot yang lahannya "Tersedia" di modul alokasi, tetapi menurut kerja sama
    kawasan sudah dipesan, sudah ada kegiatan, atau belum dibuka."""
    lots = (
        Lot.objects.filter(
            plot__is_published=True,
            plot__status=alokasi_enums.PlotStatus.AVAILABLE,
        )
        .select_related("plot", "stage", "land_use")
        .defer("plot__geometry")
    )
    for lot in lots:
        # Pengajuan yang masih diperiksa tidak menutup lot: abaikan di sini.
        yield lot, public_status(lot, frozenset(), config)


# Data yang menentukan held_plots(); begitu salah satunya berubah (utils.realtime)
# hasil di cache tidak dipakai lagi. Batas waktu menjaga perubahan massal
# (QuerySet.update) yang tidak memicu sinyal.
HELD_TOPICS = (
    "kawasan.lot",
    "kawasan.stage",
    "kawasan.landuse",
    "kawasan.kawasansettings",
    "alokasi.landplot",
)
HELD_CACHE_SECONDS = 60


def held_plots(config=None) -> dict[int, str]:
    """``{id lahan: status publik}`` untuk lahan "Tersedia" yang sebenarnya
    tidak sedang ditawarkan, agar semua halaman portal sama dengan peta.

    Dipanggil hampir setiap halaman portal dan membaca semua lot, jadi hasil
    dengan pengaturan tersimpan disimpan di cache bersama."""
    if config is not None:
        return _compute_held_plots(config)
    from django.core.cache import cache

    from utils import realtime

    marker = json.dumps(realtime.versions(HELD_TOPICS), sort_keys=True)
    key = "kawasan:held:" + hashlib.sha1(marker.encode()).hexdigest()[:16]
    held = cache.get(key)
    if held is None:
        held = _compute_held_plots(KawasanSettings.load())
        cache.set(key, held, HELD_CACHE_SECONDS)
    return held


def _compute_held_plots(config) -> dict[int, str]:
    return {
        lot.plot_id: str(status)
        for lot, status in _held_lots(config)
        if status not in enums.LOI_OPEN_STATUSES
    }


def plot_badge(plot, held: dict[int, str]) -> tuple[str, str]:
    """``(kelas, label)`` status lahan untuk publik. Lot kawasan yang tidak
    sedang ditawarkan (``held_plots``) memakai status di peta kawasan."""
    status = held.get(plot.pk)
    if status is None:
        return plot.status, plot.get_status_display()
    css = "info" if status == enums.PublicStatus.INFO else "dipesan"
    return css, str(enums.PublicStatus(status).label)


def loi_closed_plot_ids(config=None) -> set[int]:
    """Lahan lot kawasan yang tidak menerima LoI (lihat ``loi_open``)."""
    config = config or KawasanSettings.load()
    return {
        lot.plot_id for lot, status in _held_lots(config) if not loi_open(lot, status)
    }


def public_lots(config=None):
    """Lot yang boleh terlihat di peta publik.

    Lot "Tampil di portal: Tidak" tidak pernah ikut. Lot yang belum dibuka
    (lahannya belum terbit) ikut hanya bila pengaturannya mengizinkan, dan
    halaman publik hanya menampilkan data dasarnya."""
    config = config or KawasanSettings.load()
    queryset = (
        Lot.objects.exclude(public_visibility=enums.PublicVisibility.HIDE)
        .exclude(plot__geometry__isnull=True)
        .select_related("plot", "region", "zone__region", "land_use", "stage")
        .order_by("plot__code")
    )
    if not config.public_show_all:
        queryset = queryset.filter(plot__is_published=True)
    return queryset


def stage_dates(lot: Lot) -> dict[int, datetime.date]:
    """Tanggal tiap tahap: surat paling awal untuk tahap itu, atau saat tahap
    pertama kali dicapai."""
    dates = {}
    for row in (
        lot.letters.filter(stage__isnull=False)
        .values("stage_id")
        .annotate(first=Min("date"))
    ):
        dates[row["stage_id"]] = row["first"]
    for row in (
        lot.events.filter(track=enums.Track.PARTNERSHIP, stage__isnull=False)
        .values("stage_id")
        .annotate(first=Min("created_at"))
    ):
        if row["stage_id"] not in dates:
            dates[row["stage_id"]] = timezone.localtime(row["first"]).date()
    return dates


def progress(lot: Lot, stages=None) -> dict:
    stages = stages if stages is not None else list(Stage.objects.all())
    if not stages:
        return {"percent": 0, "index": -1, "total": 0}
    last = stages[-1].order or 1
    order = max(lot.stage_order, 0)
    return {
        "percent": round(order * 100 / last) if last else 0,
        "index": order,
        "total": len(stages),
    }


# --------------------------------------------------------------------------
# Rekap
# --------------------------------------------------------------------------


def _blank_row(label):
    return {
        "label": label,
        "lots": 0,
        "area": ZERO,
        "loi": 0,
        "investors": set(),
        "forest_hpl": ZERO,
        "hpl_done": 0,
        "pl_done": 0,
        "cc_m2": ZERO,
        "investment": ZERO,
        "workforce": 0,
    }


def _add(row, lot):
    row["lots"] += 1
    row["area"] += lot.area_m2
    if lot.stage_order >= 1:
        row["loi"] += 1
    if lot.investor_name:
        row["investors"].add(lot.investor_name.strip().lower())
    row["forest_hpl"] += lot.forest_need_hpl_m2
    row["hpl_done"] += int(lot.hpl_step == enums.TRACK_DONE)
    row["pl_done"] += int(lot.pl_step == enums.TRACK_DONE)
    row["cc_m2"] += lot.control_m2
    row["investment"] += lot.investment_value or ZERO
    row["workforce"] += lot.workforce or 0


def _finish(row):
    row = dict(row)
    row["investors"] = len(row["investors"])
    return row


def recap(lots=None) -> dict:
    lots = list(
        (lots if lots is not None else Lot.objects.all()).select_related(
            "plot", "region", "zone", "stage"
        )
    )
    total = _blank_row(_("Total"))
    regions: "OrderedDict[str, dict]" = OrderedDict()
    zones: "OrderedDict[str, dict]" = OrderedDict()
    forest: dict[str, Decimal] = {}
    stage_groups: "OrderedDict[str, dict]" = OrderedDict()
    for stage in Stage.objects.all():
        key = stage.group_name or stage.name
        stage_groups.setdefault(
            key, {"label": key, "color": stage.color, "lots": 0, "area": ZERO}
        )
    unfilled = {
        "label": _("Belum diisi"),
        "color": enums.UNFILLED_COLOR,
        "lots": 0,
        "area": ZERO,
    }
    ordered = sorted(
        lots,
        key=lambda item: (
            item.region.order if item.region_id else 999,
            item.region.code if item.region_id else "",
            item.zone.code if item.zone_id else "",
            item.code,
        ),
    )
    for lot in ordered:
        _add(total, lot)
        region_label = lot.region.name if lot.region_id else _("Tanpa wilayah")
        _add(regions.setdefault(region_label, _blank_row(region_label)), lot)
        zone_label = str(lot.zone) if lot.zone_id else _("Tanpa zona")
        zone_key = f"{region_label}|{zone_label}"
        zone_row = zones.setdefault(zone_key, _blank_row(zone_label))
        zone_row["region"] = region_label
        _add(zone_row, lot)
        for key, value in (lot.forest_classes or {}).items():
            forest[key] = forest.get(key, ZERO) + Decimal(str(value))
        group = (
            stage_groups.get(lot.stage.group_name or lot.stage.name)
            if lot.stage_id
            else unfilled
        )
        if group is None:
            group = unfilled
        group["lots"] += 1
        group["area"] += lot.area_m2
    groups = list(stage_groups.values()) + ([unfilled] if unfilled["lots"] else [])
    area_total = total["area"] or Decimal(1)
    for group in groups:
        group["percent"] = float(
            (group["area"] * 100 / area_total).quantize(Decimal("0.1"))
        )
    registers = CompanyRegister.objects.aggregate(
        loi=Count("pk", filter=Q(status=enums.RegisterStatus.LOI)),
        booking=Count("pk", filter=Q(status=enums.RegisterStatus.BOOKING)),
    )
    return {
        "total": _finish(total),
        "regions": [_finish(row) for row in regions.values()],
        "zones": [_finish(row) for row in zones.values()],
        "forest": sorted(forest.items(), key=lambda item: -item[1]),
        "stage_groups": groups,
        "registers": registers,
    }
