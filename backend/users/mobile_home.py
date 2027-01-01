"""First screen of the native apps: what needs attention, then shortcuts."""

from django.contrib import admin
from django.urls import reverse
from django.utils import timezone
from django.utils.text import capfirst

from users.mobile_blocks import plain

# Newest first is not useful here: the order is how urgent the work is.
LIMIT = 3
TASK_LIMIT = 5
LIST_LIMIT = 5  # The rest opens with "Tampilkan semua".
ALERT_FILTERS = {"admin:asetlahan_task_changelist": "?milik=terlambat"}
SHORTCUT_LIMIT = 9
SHORTCUTS = (
    ("leasing.lease", "Sewa", "surat"),
    ("leasing.invoice", "Tagihan", "kalkulator"),
    ("leasing.contact", "Kontak", "orang"),
    ("pengadaan.acquisitionproject", "Proyek pengadaan", "gedung"),
    ("alokasi.application", "Permohonan", "berkas"),
    ("alokasi.landplot", "Data lahan", "lot"),
    ("asetlahan.landasset", "Aset lahan", "lot"),
    ("asetlahan.task", "Tugas", "centang"),
)


def _examples(items):
    return ", ".join(plain(str(item)) for item in items[:LIMIT])


def _records(key, **filters):
    """Opens the record list of a model with these filters already applied."""
    from django.apps import apps

    from users.mobile_api import LABELS

    meta = apps.get_model(key)._meta
    return {
        "open": {
            "screen": "records",
            "key": key,
            "label": capfirst(meta.verbose_name_plural),
            "module": LABELS[meta.app_label],
            "filters": filters,
            "query": "",
        }
    }


def _entry(title, queryset, link, icon, tone="warning"):
    """One line of "Perlu tindakan", or ``None`` when there is nothing to do."""
    count = len(queryset) if isinstance(queryset, list) else queryset.count()
    if not count:
        return None
    return {
        "title": title,
        "subtitle": _examples(list(queryset[:LIMIT])),
        "badge": {"text": str(count), "tone": tone},
        "icon": icon,
        **link,
    }


def _letters(user, raw):
    from persuratan import access, enums
    from persuratan.models import Letter

    if not access.can_use(user):
        return
    yield _entry(
        "Surat menunggu keputusan Anda",
        access.waiting_for(user),
        {"path": "/admin/persuratan/persetujuan/"},
        "surat",
    )
    if access.is_control(user):
        yield _entry(
            "Surat siap diterbitkan",
            Letter.objects.filter(status=enums.Status.CONTROL),
            {"path": "/admin/persuratan/antrean/"},
            "surat",
        )
    yield _entry(
        "Surat Anda perlu direvisi",
        Letter.objects.filter(creator=user, status=enums.Status.REVISION),
        {"path": "/admin/persuratan/surat-saya/"},
        "surat",
        "danger",
    )


def _documents(user, raw):
    from dokumen import enums
    from dokumen.admin_views import staff_tasks
    from dokumen.downloads import pending_for
    from dokumen.models import PermitRecord

    tasks = staff_tasks(user)
    link = {"path": "/admin/dokumen/dasbor/"}
    if len(tasks) == 1:
        link = {"path": reverse("dokumen_portal:sign", args=[tasks[0].token])}
    documents = [task.document for task in tasks]
    yield _entry("Dokumen menunggu tanda tangan Anda", documents, link, "berkas")
    if user.has_perm("dokumen.verify_permitrecord"):
        yield _entry(
            "Dokumen perizinan menunggu verifikasi",
            _scoped(PermitRecord, raw).filter(status=enums.RecordStatus.SUBMITTED),
            _records("dokumen.permitrecord", status__exact="diajukan"),
            "berkas",
        )
    if user.has_perm("dokumen.view_downloadrequest"):
        yield _entry(
            "Permintaan unduh menunggu izin",
            pending_for(user),
            _records("dokumen.downloadrequest", status__exact="menunggu"),
            "berkas",
        )


def _allocations(user, raw):
    from alokasi import enums
    from alokasi.models import Application, InvestmentRequest, Invoice

    if user.has_perm("alokasi.change_application"):
        for status, title in (
            (enums.ApplicationStatus.SUBMITTED, "Permohonan alokasi baru"),
            (enums.ApplicationStatus.VERIFYING, "Permohonan dalam verifikasi"),
        ):
            yield _entry(
                title,
                _scoped(Application, raw).filter(status=status),
                _records("alokasi.application", status__exact=status.value),
                "berkas",
                "warning" if status == "diajukan" else "info",
            )
    if user.has_perm("alokasi.change_invoice"):
        status = enums.InvoiceStatus.PROOF_UPLOADED
        yield _entry(
            "Bukti bayar menunggu verifikasi",
            _scoped(Invoice, raw).filter(status=status),
            _records("alokasi.invoice", status__exact=status.value),
            "kalkulator",
        )
    if user.has_perm("alokasi.change_investmentrequest"):
        status = enums.InvestmentStatus.SUBMITTED
        yield _entry(
            "Minat investasi baru",
            _scoped(InvestmentRequest, raw).filter(status=status),
            _records("alokasi.investmentrequest", status__exact=status.value),
            "gedung",
        )


def _area_tasks(user, raw):
    from django.db.models import Q

    from kawasan import enums, services
    from kawasan.models import KawasanTask

    if not services.can_view(user):
        return
    mine = Q(assignee=user) | Q(assignee__isnull=True, directorate__members=user)
    yield _entry(
        "Tugas tim kawasan terlambat",
        KawasanTask.objects.filter(mine, due_date__lt=timezone.localdate())
        .exclude(status=enums.TaskStatus.DONE)
        .distinct(),
        {"path": "/admin/kawasan/tugas-tim/?status=terlambat"},
        "papan",
        "danger",
    )


def _command(user, raw):
    from operasi import approvals
    from operasi.auth_views import has_command_access

    if not has_command_access(user):
        return
    yield _entry(
        "Persetujuan lapangan",
        [item["title"] for item in approvals.pending(user)],
        {"open": {"screen": "command"}},
        "centang",
    )


def _assets(user, raw):
    from asetlahan.monitoring import alerts
    from users.mobile_targets import native_target

    if not user.is_staff:
        return
    for alert in alerts(user):
        url = reverse(alert["url_name"]) + ALERT_FILTERS.get(alert["url_name"], "")
        target = native_target(raw._native_request, url)
        if alert["count"] and target:
            yield {
                "title": str(alert["label"]),
                "subtitle": _examples(alert["items"]),
                "badge": {"text": str(alert["count"]), "tone": "warning"},
                "icon": "lot",
                "open": target,
            }


def _accounts(user, raw):
    from users.models import AccountDeletionRequest

    if user.is_superuser:
        yield _entry(
            "Permintaan hapus akun",
            AccountDeletionRequest.objects.filter(completed_at__isnull=True),
            _records("users.accountdeletionrequest"),
            "orang",
            "danger",
        )


def _scoped(model, raw):
    return admin.site._registry[model].get_queryset(raw)


def attention(user, raw):
    sources = (_letters, _documents, _allocations, _command, _area_tasks)
    sources += (_assets, _accounts)
    return [item for source in sources for item in source(user, raw) if item]


def my_tasks(user):
    """Open tasks given to this user, nearest deadline first."""
    from asetlahan import enums
    from asetlahan.models import Task
    from users.mobile_api import LABELS, native_id

    if not user.has_perm("asetlahan.view_task"):
        return []
    tasks = Task.objects.filter(assignee=user, status__in=enums.OPEN_TASK_STATUSES)
    items = []
    for task in tasks.order_by("due_date", "pk")[:TASK_LIMIT]:
        late = task.due_date and task.due_date < timezone.localdate()
        item = {
            "title": plain(task.title),
            "overline": task.number,
            "subtitle": (f"Tenggat {task.due_date:%d-%m-%Y}" if task.due_date else ""),
            "badge": {
                "text": "Lewat tenggat" if late else str(task.get_status_display()),
                "tone": "danger" if late else "info",
            },
            "open": {
                "screen": "record",
                "key": "asetlahan.task",
                "label": capfirst(Task._meta.verbose_name_plural),
                "module": LABELS["asetlahan"],
                "id": native_id(task.pk),
            },
        }
        items.append(item)
    return items


def shortcuts(resources, workspaces):
    """A handful of daily screens; everything else is one tap away under Data."""
    keys = {r["key"] for r in resources}
    items = [
        {"label": label, "icon": icon, **_records(key)}
        for key, label, icon in SHORTCUTS
        if key in keys
    ]
    items += [
        {"label": w["label"], "icon": w["icon"], "path": w["path"]}
        for w in workspaces
        if w["path"].startswith("/admin/")
    ]
    return items[:SHORTCUT_LIMIT]


def officer_blocks(request, raw, resources, workspaces):
    user = request.user
    blocks = []
    todo = attention(user, raw)
    section = {"type": "section", "title": "Perlu tindakan", "blocks": []}
    if todo:
        section["badge"] = {"text": str(len(todo)), "tone": "warning"}
        section["blocks"] = [{"type": "list", "items": todo, "limit": LIST_LIMIT}]
    else:
        section["blocks"] = [
            {"type": "list", "items": [], "empty": "Tidak ada yang perlu ditindak."}
        ]
    blocks.append(section)
    tasks = my_tasks(user)
    if tasks:
        blocks.append(
            {
                "type": "section",
                "title": "Tugas saya",
                "blocks": [{"type": "list", "items": tasks}],
            }
        )
    quick = shortcuts(resources, workspaces)
    if quick:
        blocks.append(
            {
                "type": "section",
                "title": "Akses cepat",
                "more": {"label": "Semua", "open": {"screen": "data"}},
                "blocks": [{"type": "shortcuts", "items": quick}],
            }
        )
    return blocks
