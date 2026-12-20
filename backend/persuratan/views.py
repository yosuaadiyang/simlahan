"""Halaman petugas persuratan di /admin/persuratan/…"""

import functools
import json

from django.contrib import admin, messages
from django.contrib.admin.views.decorators import staff_member_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.forms.utils import ErrorDict
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from dokumen.models import SavedSignature
from file_operations.errors import FileScanError, FileScanPendingError, FileUnsafeError
from persuratan import access, accounts, enums, fields, render, services
from persuratan.forms import (
    DecisionForm,
    LetterForm,
    PublishForm,
    ResubmitForm,
    ReturnForm,
    SignatureForm,
)
from persuratan.models import (
    Letter,
    LetterAttachment,
    LetterStep,
    LetterType,
    PersuratanSettings,
)

PAGE_SIZE = 25
WIDE_FIELDS = (
    enums.FieldType.PARAGRAPH,
    enums.FieldType.RICH,
    enums.FieldType.NUMBERED,
    enums.FieldType.BULLETS,
    enums.FieldType.ITEMS,
    enums.FieldType.IMAGES,
)
FILE_ERRORS = (FileScanError, FileScanPendingError, FileUnsafeError, OSError)


def officer_view(view):
    @staff_member_required
    @functools.wraps(view)
    def wrapper(request, *args, **kwargs):
        if not access.can_use(request.user):
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return wrapper


def counts(user) -> dict:
    return {
        "tasks": len(access.waiting_for(user)),
        "queue": (
            Letter.objects.filter(status=enums.Status.CONTROL).count()
            if access.is_control(user)
            else 0
        ),
    }


def tools(user) -> list[dict]:
    badge = counts(user)
    items = [
        ("persuratan-new", _("Tambah Data"), True, 0),
        ("persuratan-mine", _("Surat Saya"), True, 0),
        ("persuratan-tasks", _("Persetujuan"), True, badge["tasks"]),
        (
            "persuratan-queue",
            _("Antrean Terbit"),
            access.is_control(user),
            badge["queue"],
        ),
        ("persuratan-all", _("Semua Surat"), access.sees_all(user), 0),
        ("persuratan-profile", _("Profil & tanda tangan"), True, 0),
    ]
    return [
        {"url": reverse(name), "label": label, "name": name, "count": count}
        for name, label, shown, count in items
        if shown
    ]


# Daftar surat yang diperbarui otomatis saat data persuratan berubah
# (utils.realtime). Formulir tulis, rincian (persetujuan), dan profil tidak.
LIVE_PAGES = frozenset(
    {"persuratan-mine", "persuratan-tasks", "persuratan-queue", "persuratan-all"}
)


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
            "live_topics": "persuratan" if url_name in LIVE_PAGES else "",
            "is_control": access.is_control(request.user),
            **(context or {}),
        },
        status=status,
    )


def _letter_for(request, number) -> Letter:
    letter = get_object_or_404(
        Letter.objects.select_related(
            "letter_type", "letterhead", "creator", "signer1", "signer2", "plh_for"
        ),
        number=number,
    )
    if not access.can_view(request.user, letter):
        raise Http404
    return letter


def _errors(error: ValidationError) -> str:
    return " ".join(error.messages)


# --------------------------------------------------------------------------
# Daftar
# --------------------------------------------------------------------------


def _filtered(request, queryset):
    q = (request.GET.get("q") or "").strip()
    if q:
        queryset = queryset.filter(
            Q(number__icontains=q)
            | Q(letter_number__icontains=q)
            | Q(subject__icontains=q)
            | Q(addressee__icontains=q)
            | Q(keywords__icontains=q)
            | Q(letter_type__name__icontains=q)
        )
    status = request.GET.get("status") or ""
    if status in enums.Status.values:
        queryset = queryset.filter(status=status)
    order = "created_at" if request.GET.get("urut") == "lama" else "-created_at"
    return queryset.select_related("letter_type", "creator").order_by(order, "pk")


def _list(request, queryset, title, empty):
    page = Paginator(_filtered(request, queryset), PAGE_SIZE).get_page(
        request.GET.get("hal")
    )
    return render_page(
        request,
        "admin/persuratan/list.html",
        title,
        {
            "page": page,
            "statuses": enums.Status.choices,
            "q": request.GET.get("q", ""),
            "status": request.GET.get("status", ""),
            "urut": request.GET.get("urut", ""),
            "empty": empty,
        },
    )


@officer_view
def mine(request):
    return _list(
        request,
        Letter.objects.filter(creator=request.user),
        _("Surat Saya"),
        _("Belum ada surat. Mulai dari Tambah Data."),
    )


@officer_view
def all_letters(request):
    if not access.sees_all(request.user):
        raise PermissionDenied
    return _list(request, Letter.objects.all(), _("Semua Surat"), _("Tidak ada data."))


@officer_view
def queue(request):
    if not access.is_control(request.user):
        raise PermissionDenied
    return _list(
        request,
        Letter.objects.filter(status=enums.Status.CONTROL),
        _("Antrean Document Control"),
        _("Tidak ada surat yang menunggu penerbitan."),
    )


@officer_view
def tasks(request):
    tab = "riwayat" if request.GET.get("tab") == "riwayat" else "menunggu"
    history = (
        LetterStep.objects.filter(user=request.user, decided_at__isnull=False)
        .select_related("letter", "letter__letter_type")
        .order_by("-decided_at")[:200]
    )
    return render_page(
        request,
        "admin/persuratan/tasks.html",
        _("Persetujuan"),
        {
            "tab": tab,
            "waiting": access.waiting_for(request.user),
            "history": history,
        },
    )


# --------------------------------------------------------------------------
# Form surat (Tambah Data / Edit)
# --------------------------------------------------------------------------


def _type_data() -> dict:
    return {
        str(t.pk): {"category": t.category_id, "subjects": t.subject_list()}
        for t in LetterType.objects.filter(is_active=True)
    }


def _route_data(letter_type) -> dict:
    return {
        str(route.pk): {
            "reviewers": [s.user_id for s in route.steps.all()],
            "signer1": route.signer1_id,
            "signer2": route.signer2_id,
        }
        for route in services.routes_for(letter_type)
    }


def _approver_data() -> list[dict]:
    return [{"id": user.pk, "label": str(user.pejabat)} for user in access.approvers()]


def _field_rows(form, letter) -> list[dict]:
    values = form.field_values if hasattr(form, "field_values") else None
    values = values if values is not None else (letter.field_values if letter else {})
    images = {}
    if letter and letter.pk:
        for item in letter.attachments.filter(kind=LetterAttachment.Kind.IMAGE):
            images.setdefault(item.field_key, []).append(item)
    rows = []
    for field in form.schema:
        value = values.get(field["key"])
        if field["type"] in fields.LIST_TYPES:
            value = "\n".join(value or [])
        rows.append(
            {
                **field,
                "value": value,
                "images": images.get(field["key"], []),
                "wide": field["type"] in WIDE_FIELDS,
            }
        )
    return rows


def _compose_context(form, letter, preview=False) -> dict:
    letter_type = form._current_type()
    config = PersuratanSettings.load()
    return {
        "form": form,
        "letter": letter,
        "field_rows": _field_rows(form, letter),
        "type_data_json": json.dumps(_type_data()),
        "route_data_json": json.dumps(_route_data(letter_type)),
        "approver_data_json": json.dumps(_approver_data()),
        "attachments": (
            letter.attachments.filter(kind=LetterAttachment.Kind.ATTACHMENT)
            if letter and letter.pk
            else []
        ),
        "max_attachment_mb": config.max_attachment_mb,
        "require_preview": config.require_preview,
        "preview_ok": bool(
            letter
            and letter.pk
            and letter.preview_digest
            and letter.preview_digest == render.content_digest(letter)
        ),
        "show_preview": preview,
        "resubmit_form": (
            ResubmitForm()
            if letter and letter.status == enums.Status.REVISION
            else None
        ),
        "open_revision": (
            letter.revisions.filter(resubmitted_at__isnull=True).last()
            if letter and letter.pk
            else None
        ),
        "field_types": enums.FieldType,
    }


def _store_files(request, letter) -> None:
    for pk in request.POST.getlist("hapus_lampiran"):
        if str(pk).isdigit():
            services.remove_attachment(letter, int(pk), request.user)
    for upload in request.FILES.getlist("lampiran"):
        services.add_attachment(letter, upload, request.user)
    schema = fields.schema_for(letter.letter_type)
    for field in schema:
        if field["type"] != enums.FieldType.IMAGES:
            continue
        for upload in request.FILES.getlist(f"isian__{field['key']}"):
            services.add_attachment(
                letter,
                upload,
                request.user,
                kind=LetterAttachment.Kind.IMAGE,
                field_key=field["key"],
            )


def _save_letter(request, form) -> Letter:
    is_new = form.instance.pk is None
    with transaction.atomic():
        letter = form.save()
        services.set_chain(letter, form.cleaned_data["reviewers"])
        _store_files(request, letter)
        services.log(
            letter,
            enums.Action.CREATED if is_new else enums.Action.UPDATED,
            actor=request.user,
            request=request,
        )
    return letter


def _after_save(request, letter, action):
    if action == "pratinjau":
        return redirect(
            reverse("persuratan-edit", args=[letter.number]) + "?pratinjau=1"
        )
    if action == "kirim":
        try:
            mode = services.submit(
                letter, request.user, mode=request.POST.get("mode", ""), request=request
            )
        except ValidationError as error:
            messages.error(request, _errors(error))
            return redirect("persuratan-edit", letter.number)
        if mode == enums.ResubmitMode.RESTART and request.POST.get("mode") == "lanjut":
            messages.warning(
                request,
                _(
                    "Jalur sebelum peminta revisi diubah, jadi persetujuan diulang dari awal."
                ),
            )
        messages.success(request, _("Dokumen terkirim."))
        return redirect("persuratan-detail", letter.number)
    messages.success(request, _("Draft tersimpan (%s).") % letter.number)
    return redirect("persuratan-edit", letter.number)


def _compose(request, letter=None):
    form = LetterForm(request.POST or None, instance=letter, user=request.user)
    if request.method == "POST":
        action = request.POST.get("aksi", "simpan")
        if action == "jenis":
            # Jenis surat diganti: tampilkan ulang formulir dengan isian khusus
            # jenis baru tanpa menyimpan dan tanpa menandai isian yang belum
            # diisi (pengguna biasanya memilih jenis sebelum isian lain).
            form._errors = ErrorDict()
        elif not request.POST.get("letter_type"):
            messages.error(
                request, _("Pilih Jenis Dokumen dulu untuk menyimpan draft.")
            )
        elif form.is_valid():
            try:
                saved = _save_letter(request, form)
            except ValidationError as error:
                form.add_error(None, _errors(error))
            else:
                return _after_save(request, saved, action)
    title = _("Edit Dokumen") if letter else _("Tambah Data")
    preview = request.GET.get("pratinjau") == "1"
    return render_page(
        request,
        "admin/persuratan/compose.html",
        title,
        _compose_context(form, letter, preview),
    )


@officer_view
def new(request):
    return _compose(request)


@officer_view
def edit(request, number):
    letter = _letter_for(request, number)
    if not access.can_edit(request.user, letter):
        messages.error(request, _("Surat ini tidak dapat diubah."))
        return redirect("persuratan-detail", number)
    return _compose(request, letter)


@officer_view
@require_POST
def delete(request, number):
    letter = _letter_for(request, number)
    if not (
        access.can_edit(request.user, letter) and letter.status == enums.Status.DRAFT
    ):
        raise PermissionDenied
    for item in letter.attachments.all():
        item.file.delete(save=False)
    letter.delete()
    messages.success(request, _("Draft dihapus."))
    return redirect("persuratan-mine")


# --------------------------------------------------------------------------
# Detail & keputusan
# --------------------------------------------------------------------------


def _my_position(letter, user) -> str:
    current = letter.current_step()
    if current is not None and current.user_id == user.pk:
        return "giliran"
    mine = letter.steps.filter(user=user)
    if not mine.exists():
        return "bukan_jalur"
    if mine.exclude(status=enums.StepStatus.WAITING).exists():
        return "dilewati"
    return "menunggu"


def _detail_context(request, letter) -> dict:
    user = request.user
    position = _my_position(letter, user)
    control = access.is_control(user) and letter.status == enums.Status.CONTROL
    return {
        "letter": letter,
        "steps": letter.steps.select_related("user", "user__pejabat").order_by(
            "order", "pk"
        ),
        "revisions": letter.revisions.order_by("sequence"),
        "attachments": letter.attachments.order_by("kind", "pk"),
        "activities": letter.activities.order_by("-created_at", "-pk")[:100],
        "position": position,
        "current_step": letter.current_step(),
        "decision_form": DecisionForm() if position == "giliran" else None,
        "needs_signature": position == "giliran"
        and letter.current_step().is_signer
        and not SavedSignature.objects.filter(user=user).exists(),
        "signature_form": SignatureForm(initial={"name": render.person_name(user)}),
        "publish_form": _publish_form(letter) if control else None,
        "return_form": ReturnForm() if control else None,
        "can_edit": access.can_edit(user, letter),
        "body_html": render.body_html(letter),
    }


def _publish_form(letter) -> PublishForm:
    today = timezone.localdate()
    letterhead = letter.final_letterhead or letter.letterhead
    return PublishForm(
        initial={
            "letter_number": services.suggest_number(letter, letterhead, today),
            "letter_date": today,
            "letterhead": letterhead,
            "body": letter.body,
        }
    )


@officer_view
def detail(request, number):
    letter = _letter_for(request, number)
    return render_page(
        request,
        "admin/persuratan/detail.html",
        f"{letter.letter_number or letter.number} · {letter.subject or '-'}",
        _detail_context(request, letter),
    )


@officer_view
@require_POST
def decide(request, number):
    letter = _letter_for(request, number)
    form = DecisionForm(request.POST)
    if not form.is_valid():
        messages.error(request, _("Pilih keputusan."))
        return redirect("persuratan-detail", number)
    try:
        services.decide(
            letter,
            request.user,
            form.cleaned_data["decision"],
            form.cleaned_data["note"],
            request=request,
        )
    except ValidationError as error:
        messages.error(request, _errors(error))
    else:
        messages.success(request, _("Keputusan tersimpan."))
    return redirect("persuratan-detail", number)


@officer_view
@require_POST
def publish(request, number):
    letter = _letter_for(request, number)
    form = PublishForm(request.POST)
    if not form.is_valid():
        messages.error(request, _("Isi Nomor Surat, Tanggal Surat, dan kop final."))
        return redirect("persuratan-detail", number)
    data = form.cleaned_data
    try:
        services.publish(
            letter,
            request.user,
            number=data["letter_number"],
            date=data["letter_date"],
            letterhead=data["letterhead"],
            body=data["body"] if "body" in request.POST else None,
            request=request,
        )
    except ValidationError as error:
        messages.error(request, _errors(error))
    else:
        messages.success(request, _("Dokumen terbit."))
    return redirect("persuratan-detail", number)


@officer_view
@require_POST
def control_return(request, number):
    letter = _letter_for(request, number)
    form = ReturnForm(request.POST)
    try:
        if not form.is_valid():
            raise ValidationError(_("Isi catatan revisi."))
        services.control_return(
            letter, request.user, form.cleaned_data["note"], request=request
        )
    except ValidationError as error:
        messages.error(request, _errors(error))
    else:
        messages.success(request, _("Dokumen dikembalikan ke pembuat."))
    return redirect("persuratan-detail", number)


# --------------------------------------------------------------------------
# Berkas
# --------------------------------------------------------------------------


def _pdf_response(data: bytes, filename: str, inline=True) -> HttpResponse:
    response = HttpResponse(data, content_type="application/pdf")
    kind = "inline" if inline else "attachment"
    response["Content-Disposition"] = f'{kind}; filename="{filename}"'
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@officer_view
def preview(request, number):
    letter = _letter_for(request, number)
    try:
        data = render.letter_pdf(letter, final=False)
    except FILE_ERRORS:
        messages.error(request, _("Lampiran belum bisa dibaca (pemindaian berkas)."))
        return redirect("persuratan-detail", number)
    services.record_preview(letter, request.user)
    return _pdf_response(data, f"pratinjau-{letter.number}.pdf")


@officer_view
def final_pdf(request, number):
    letter = _letter_for(request, number)
    if letter.status != enums.Status.PUBLISHED or not letter.final_file:
        raise Http404
    try:
        handle = letter.final_file.open("rb")
    except FILE_ERRORS as error:
        raise Http404 from error
    services.log(letter, enums.Action.DOWNLOADED, actor=request.user, request=request)
    name = (letter.letter_number or letter.number).replace("/", "-")
    response = FileResponse(
        handle, content_type="application/pdf", filename=f"{name}.pdf"
    )
    response["Cache-Control"] = "private, no-store"
    return response


@officer_view
def attachment(request, number, pk):
    letter = _letter_for(request, number)
    item = get_object_or_404(LetterAttachment, pk=pk, letter=letter)
    try:
        handle = item.file.open("rb")
    except FILE_ERRORS as error:
        raise Http404 from error
    content_type = (
        "application/pdf" if item.name.lower().endswith(".pdf") else "image/png"
    )
    if item.name.lower().endswith((".jpg", ".jpeg")):
        content_type = "image/jpeg"
    response = FileResponse(handle, content_type=content_type, filename=item.name)
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


# --------------------------------------------------------------------------
# Profil & tanda tangan
# --------------------------------------------------------------------------


def _save_signature(request, form, back):
    try:
        accounts.save_signature_upload(
            request.user, form.cleaned_data["image"], form.cleaned_data["name"]
        )
    except ValidationError as error:
        messages.error(request, _errors(error))
    else:
        messages.success(request, _("Tanda tangan tersimpan."))
    return redirect(back)


@officer_view
def profile(request):
    form = SignatureForm(
        request.POST or None,
        request.FILES or None,
        initial={"name": render.person_name(request.user)},
    )
    back = request.POST.get("kembali") or ""
    if not back.startswith("/admin/persuratan/"):
        back = reverse("persuratan-profile")
    if request.method == "POST":
        if form.is_valid():
            return _save_signature(request, form, back)
        messages.error(request, _("Pilih file gambar TTD."))
    return render_page(
        request,
        "admin/persuratan/profile.html",
        _("Profil & tanda tangan"),
        {
            "form": form,
            "official": access.official(request.user),
            "saved": SavedSignature.objects.filter(user=request.user).first(),
        },
    )
