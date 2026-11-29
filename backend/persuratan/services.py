"""Alur surat: jalur persetujuan, keputusan, revisi, Document Control, lampiran."""

import hashlib
import io

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from sequences import get_last_value, get_next_value

from alokasi.services import send_email
from persuratan import access, enums, fields, render
from persuratan.models import (
    Letter,
    LetterActivity,
    LetterAttachment,
    LetterRevision,
    LetterStep,
    PersuratanSettings,
    roman_month,
)

S = enums.Status
STEP = enums.StepStatus
MAX_NUMBER_ATTEMPTS = 1000


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValidationError(message)


def client_ip(request) -> str | None:
    if request is None:
        return None
    return request.META.get("REMOTE_ADDR") or None


def log(letter, action, *, actor=None, request=None, detail="") -> LetterActivity:
    return LetterActivity.objects.create(
        letter=letter,
        action=action,
        actor=actor if actor is not None and actor.pk else None,
        actor_name=render.person_name(actor) or _("Sistem"),
        detail=(detail or "")[:5000],
        ip_address=client_ip(request),
    )


def letter_url(letter) -> str:
    base = (getattr(settings, "OFFICER_UI_URL", "") or "").rstrip("/")
    return base + reverse("persuratan-detail", args=[letter.number])


def notify(users, subject: str, lines: list[str]) -> None:
    emails = sorted({u.email for u in users if u is not None and u.email})
    if not emails:
        return
    body = "\n".join(lines)
    transaction.on_commit(lambda: send_email(emails, subject, body))


def _lock(letter: Letter) -> Letter:
    return Letter.objects.select_for_update().get(pk=letter.pk)


# --------------------------------------------------------------------------
# Jalur persetujuan
# --------------------------------------------------------------------------


def _approver_ids() -> set[int]:
    return set(access.approvers().values_list("pk", flat=True))


def _check_chain(reviewer_ids: list[int], signer1, signer2) -> None:
    allowed = _approver_ids()
    require(
        len(reviewer_ids) == len(set(reviewer_ids)),
        _("Penyetuju sudah ada di jalur."),
    )
    for pk in reviewer_ids:
        require(pk in allowed, _("Pemeriksa yang dipilih bukan pejabat aktif."))
    for signer in (signer1, signer2):
        if signer is None:
            continue
        require(signer.pk in allowed, _("Penanda tangan bukan pejabat aktif."))
        require(
            signer.pk not in reviewer_ids,
            _("Penanda tangan otomatis menjadi tahap akhir, tidak perlu ditambahkan."),
        )
    require(
        signer2 is None or signer1 is not None,
        _("Pilih penanda tangan pertama sebelum penanda tangan 2."),
    )
    require(
        signer2 is None or signer1.pk != signer2.pk,
        _("Penanda tangan 2 harus orang yang berbeda."),
    )


def set_chain(letter: Letter, reviewer_ids: list[int]) -> None:
    """Susun ulang tahap (pemeriksa berurutan, lalu penanda tangan)."""
    _check_chain(reviewer_ids, letter.signer1, letter.signer2)
    letter.steps.all().delete()
    rows = [(enums.StepKind.REVIEWER, pk) for pk in reviewer_ids]
    if letter.signer1_id:
        rows.append((enums.StepKind.SIGNER1, letter.signer1_id))
    if letter.signer2_id:
        rows.append((enums.StepKind.SIGNER2, letter.signer2_id))
    LetterStep.objects.bulk_create(
        LetterStep(letter=letter, order=index, kind=kind, user_id=pk)
        for index, (kind, pk) in enumerate(rows, start=1)
    )


def routes_for(letter_type) -> list:
    from persuratan.models import ApprovalRoute

    code = letter_type.code if letter_type else ""
    return [
        route
        for route in ApprovalRoute.objects.filter(is_active=True).prefetch_related(
            "steps"
        )
        if route.matches(code)
    ]


# --------------------------------------------------------------------------
# Kelengkapan
# --------------------------------------------------------------------------


def _basic_problems(letter: Letter) -> list[str]:
    checks = (
        (letter.subject.strip(), _("Judul/Hal")),
        (render.sanitize_html(letter.body).strip(), _("Isi Surat")),
        (letter.signer1_id, _("Penanda Tangan")),
        (not letter.is_plh or letter.plh_for_id, _("Pejabat yang digantikan")),
        (
            letter.letter_type.layout != enums.Layout.LETTER
            or letter.addressee.strip(),
            _("Ditujukan Kepada"),
        ),
        (letter.letterhead.is_active, _("Kop Surat (PT) aktif")),
        (letter.letter_type.is_active, _("Jenis Dokumen aktif")),
        (
            letter.reviewer_steps().exists(),
            _("Jalur Persetujuan (pilih penyetuju lalu klik +)"),
        ),
    )
    return [label for ok, label in checks if not ok]


def _image_keys(letter: Letter) -> set:
    return set(
        letter.attachments.filter(kind=LetterAttachment.Kind.IMAGE).values_list(
            "field_key", flat=True
        )
    )


def problems(letter: Letter) -> list[str]:
    missing = _basic_problems(letter)
    schema = fields.schema_for(letter.letter_type)
    missing += fields.missing_required(schema, letter.field_values, _image_keys(letter))
    return missing


# --------------------------------------------------------------------------
# Kirim & kirim ulang
# --------------------------------------------------------------------------


def _snapshot(letter: Letter, before_order) -> list[dict]:
    """Tahap pemeriksa sebelum peminta revisi, untuk dipulihkan saat 'lanjut'."""
    steps = letter.reviewer_steps()
    if before_order is not None:
        steps = steps.filter(order__lt=before_order)
    return [
        {
            "order": s.order,
            "user": s.user_id,
            "status": s.status,
            "decided_at": s.decided_at.isoformat() if s.decided_at else "",
            "note": s.note,
            "digest": s.content_sha256,
            "position": s.signer_position,
        }
        for s in steps
    ]


def _chain_changed(letter: Letter, revision: LetterRevision) -> bool:
    snapshot = revision.chain_snapshot or []
    current = {
        s.order: s.user_id
        for s in letter.reviewer_steps().filter(order__lte=len(snapshot))
    }
    return any(current.get(item["order"]) != item["user"] for item in snapshot)


def _restore(letter: Letter, revision: LetterRevision) -> None:
    for item in revision.chain_snapshot or []:
        if item["status"] != STEP.APPROVED:
            continue
        letter.steps.filter(
            order=item["order"], user_id=item["user"], kind=enums.StepKind.REVIEWER
        ).update(
            status=STEP.APPROVED,
            decided_at=item["decided_at"] or timezone.now(),
            note=item["note"],
            content_sha256=item["digest"],
            signer_position=item.get("position", ""),
        )


def _reset_steps(letter: Letter) -> None:
    letter.steps.update(
        status=STEP.WAITING,
        decided_at=None,
        note="",
        content_sha256="",
        signer_name="",
        signer_position="",
        signature_image="",
    )


def _open_revision(letter: Letter):
    return (
        letter.revisions.filter(resubmitted_at__isnull=True)
        .order_by("-sequence")
        .first()
    )


def _apply_resubmit(letter: Letter, mode: str) -> str:
    revision = _open_revision(letter)
    _reset_steps(letter)
    if revision is None:
        return enums.ResubmitMode.RESTART
    require(mode in enums.ResubmitMode.values, _("Pilih cara kirim ulang."))
    if mode == enums.ResubmitMode.CONTINUE and _chain_changed(letter, revision):
        mode = enums.ResubmitMode.RESTART
    if mode == enums.ResubmitMode.CONTINUE:
        _restore(letter, revision)
    revision.resubmitted_at = timezone.now()
    revision.mode = mode
    revision.save(update_fields=["resubmitted_at", "mode"])
    return mode


def _status_for_next(letter: Letter):
    step = letter.steps.filter(status=STEP.WAITING).order_by("order", "pk").first()
    if step is None:
        return S.CONTROL, None
    return (S.SIGNATURE if step.is_signer else S.REVIEW), step


def _turn_message(letter: Letter, step) -> None:
    if step is None:
        notify(
            access.control_users(),
            _("Surat %s menunggu Document Control") % letter.number,
            [
                _('Surat "%s" sudah disetujui dan ditandatangani.') % letter.subject,
                _("Beri nomor, tanggal, dan kop final lalu terbitkan:"),
                letter_url(letter),
            ],
        )
        return
    verb = _("menandatangani") if step.is_signer else _("memeriksa")
    notify(
        [step.user],
        _("Giliran Anda: %s") % letter.number,
        [
            _('Anda diminta %(verb)s surat "%(subject)s" dari %(creator)s.')
            % {
                "verb": verb,
                "subject": letter.subject,
                "creator": render.person_name(letter.creator),
            },
            letter_url(letter),
        ],
    )


def _move_on(letter: Letter) -> None:
    status, step = _status_for_next(letter)
    letter.status = status
    if status == S.CONTROL:
        letter.signed_at = timezone.now()
    letter.save(update_fields=["status", "signed_at", "modified_at"])
    _turn_message(letter, step)


@transaction.atomic
def submit(letter: Letter, user, *, mode: str = "", request=None) -> str:
    """Kirim surat ke jalur persetujuan; untuk surat revisi, kirim ulang."""
    letter = _lock(letter)
    require(access.can_edit(user, letter), _("Surat ini tidak dapat dikirim."))
    missing = problems(letter)
    require(not missing, _("Lengkapi: %s") % ", ".join(missing))
    digest = render.content_digest(letter)
    if PersuratanSettings.load().require_preview:
        require(
            letter.preview_digest == digest,
            _("Klik Preview terlebih dahulu sebelum Kirim."),
        )
    resubmit = letter.status == S.REVISION
    used_mode = _apply_resubmit(letter, mode) if resubmit else ""
    if not resubmit:
        _reset_steps(letter)
    letter.round += 1
    letter.submitted_at = timezone.now()
    letter.save(update_fields=["round", "submitted_at", "modified_at"])
    _move_on(letter)
    if resubmit:
        log(
            letter,
            enums.Action.RESUBMITTED,
            actor=user,
            request=request,
            detail=str(enums.ResubmitMode(used_mode).label),
        )
    else:
        log(letter, enums.Action.SUBMITTED, actor=user, request=request)
    return used_mode


# --------------------------------------------------------------------------
# Keputusan pemeriksa / penanda tangan
# --------------------------------------------------------------------------


def _close_revision(letter: Letter, user, result: str, note: str, *, control=False):
    """Catat hasil revisi terakhir yang sudah dikirim ulang dan belum dinilai."""
    revision = (
        letter.revisions.filter(
            resubmitted_at__isnull=False, result="", from_control=control
        )
        .order_by("-sequence")
        .first()
    )
    if revision is None:
        return
    if not control and revision.requested_by_id != user.pk:
        return
    revision.result = result
    revision.result_by = render.person_name(user)
    revision.result_at = timezone.now()
    revision.result_note = note
    revision.save(update_fields=["result", "result_by", "result_at", "result_note"])


def _new_revision(letter: Letter, user, note: str, *, step=None) -> LetterRevision:
    last = letter.revisions.order_by("-sequence").first()
    return LetterRevision.objects.create(
        letter=letter,
        sequence=(last.sequence + 1) if last else 1,
        requested_by=user,
        requester_name=render.person_name(user),
        stage=step.stage_label if step else str(_("Document Control")),
        step_order=step.order if step else None,
        from_control=step is None,
        note=note,
        requested_at=timezone.now(),
        chain_snapshot=_snapshot(letter, step.order if step else None),
    )


def _sign(step: LetterStep, user) -> None:
    from dokumen.models import SavedSignature

    saved = SavedSignature.objects.filter(user=user).first()
    require(
        saved is not None and bool(saved.image),
        _("Unggah gambar tanda tangan Anda dulu (Profil → Tanda tangan)."),
    )
    step.signature_image = saved.image
    step.signer_name = saved.name or render.person_name(user)


def _decided(step, decision, note, digest) -> None:
    step.status = {
        enums.Decision.APPROVE: STEP.APPROVED,
        enums.Decision.REVISE: STEP.REVISION,
        enums.Decision.REJECT: STEP.REJECTED,
    }[decision]
    step.note = note
    step.decided_at = timezone.now()
    step.content_sha256 = digest
    step.signer_position = render.person_position(step.user)


def _creator_message(letter: Letter, subject: str, note: str) -> None:
    notify(
        [letter.creator],
        subject % letter.number,
        [f'"{letter.subject}"', _("Catatan: %s") % (note or "-"), letter_url(letter)],
    )


def _after_decision(letter, step, user, decision, note, request) -> None:
    if decision == enums.Decision.APPROVE:
        _close_revision(letter, user, enums.RevisionResult.ACCEPTED, note)
        action = enums.Action.SIGNED if step.is_signer else enums.Action.APPROVED
        log(letter, action, actor=user, request=request, detail=note)
        _move_on(letter)
        return
    _close_revision(letter, user, enums.RevisionResult.REJECTED, note)
    if decision == enums.Decision.REVISE:
        _new_revision(letter, user, note, step=step)
        letter.status = S.REVISION
        action, subject = enums.Action.REVISION, _("Surat %s perlu direvisi")
    else:
        letter.status = S.REJECTED
        action, subject = enums.Action.REJECTED, _("Surat %s ditolak")
    letter.save(update_fields=["status", "modified_at"])
    log(letter, action, actor=user, request=request, detail=note)
    _creator_message(letter, subject, note)


@transaction.atomic
def decide(letter: Letter, user, decision: str, note: str = "", request=None):
    letter = _lock(letter)
    step = letter.current_step()
    require(
        step is not None and step.user_id == user.pk and access.can_use(user),
        _("Bukan giliran Anda memutuskan surat ini."),
    )
    require(decision in enums.Decision.values, _("Pilih keputusan."))
    note = (note or "").strip()
    if decision != enums.Decision.APPROVE:
        require(bool(note), _("Isi catatan untuk keputusan ini."))
    if decision == enums.Decision.APPROVE and step.is_signer:
        _sign(step, user)
    _decided(step, decision, note, render.content_digest(letter))
    step.save()
    _after_decision(letter, step, user, decision, note, request)
    return step


# --------------------------------------------------------------------------
# Document Control
# --------------------------------------------------------------------------


def _number_key(letterhead, year: int) -> str:
    return f"persuratan_nomor_{letterhead.code}_{year}"


def format_number(letter: Letter, letterhead, date, sequence: int) -> str:
    config = PersuratanSettings.load()
    template = letter.letter_type.number_format or config.number_format
    values = {
        "urut": str(sequence).zfill(config.number_digits),
        "kode_jenis": letter.letter_type.code,
        "kop": letterhead.code,
        "bagian": letter.unit,
        "bulan": f"{date.month:02d}",
        "bulan_romawi": roman_month(date.month),
        "tahun": str(date.year),
    }
    return template.format(**values)


def suggest_number(letter: Letter, letterhead=None, date=None) -> str:
    letterhead = letterhead or letter.final_letterhead or letter.letterhead
    date = date or timezone.localdate()
    last = get_last_value(_number_key(letterhead, date.year)) or 0
    return format_number(letter, letterhead, date, last + 1)


def _assign_number(letter: Letter, letterhead, date) -> str:
    key = _number_key(letterhead, date.year)
    for _attempt in range(MAX_NUMBER_ATTEMPTS):
        number = format_number(letter, letterhead, date, get_next_value(key))
        if not Letter.objects.filter(letter_number=number).exists():
            return number
    raise ValidationError(_("Nomor surat otomatis habis; isi nomor manual."))


def _final_number(letter, letterhead, date, number: str) -> str:
    number = (number or "").strip()
    if not number or number == suggest_number(letter, letterhead, date):
        return _assign_number(letter, letterhead, date)
    require(
        not Letter.objects.filter(letter_number=number).exclude(pk=letter.pk).exists(),
        _("Nomor surat %s sudah dipakai.") % number,
    )
    return number


def _store_final(letter: Letter) -> None:
    data = render.letter_pdf(letter, final=True)
    letter.final_sha256 = hashlib.sha256(data).hexdigest()
    name = f"{(letter.letter_number or letter.number).replace('/', '-')}.pdf"
    letter.final_file.save(name, ContentFile(data), save=False)


def _require_control(user, letter: Letter) -> None:
    require(
        access.is_control(user), _("Hanya Document Control yang dapat melakukan ini.")
    )
    require(
        letter.status == S.CONTROL, _("Surat tidak sedang menunggu Document Control.")
    )


@transaction.atomic
def publish(
    letter: Letter,
    user,
    *,
    number="",
    date=None,
    letterhead=None,
    body=None,
    request=None,
) -> Letter:
    letter = _lock(letter)
    _require_control(user, letter)
    letterhead = letterhead or letter.letterhead
    require(letterhead.is_active, _("Kop final tidak aktif."))
    date = date or timezone.localdate()
    if body is not None and render._normalized(body) != render._normalized(letter.body):
        letter.body = render.sanitize_html(body)
        log(
            letter,
            enums.Action.UPDATED,
            actor=user,
            request=request,
            detail=_("Isi disunting Document Control sebelum terbit"),
        )
    letter.letter_number = _final_number(letter, letterhead, date, number)
    letter.letter_date = date
    letter.final_letterhead = letterhead
    letter.status = S.PUBLISHED
    letter.published_at = timezone.now()
    letter.published_by = user
    _store_final(letter)
    letter.save()
    _close_revision(letter, user, enums.RevisionResult.ACCEPTED, "", control=True)
    log(
        letter,
        enums.Action.PUBLISHED,
        actor=user,
        request=request,
        detail=letter.letter_number,
    )
    notify(
        [letter.creator, letter.signer1, letter.signer2],
        _("Surat %s terbit") % letter.letter_number,
        [f'"{letter.subject}"', letter_url(letter)],
    )
    return letter


@transaction.atomic
def control_return(letter: Letter, user, note: str, request=None) -> Letter:
    letter = _lock(letter)
    _require_control(user, letter)
    note = (note or "").strip()
    require(bool(note), _("Isi catatan revisi."))
    _close_revision(letter, user, enums.RevisionResult.REJECTED, note, control=True)
    _new_revision(letter, user, note)
    letter.status = S.REVISION
    letter.save(update_fields=["status", "modified_at"])
    log(letter, enums.Action.RETURNED, actor=user, request=request, detail=note)
    _creator_message(letter, _("Surat %s dikembalikan Document Control"), note)
    return letter


def record_preview(letter: Letter, user) -> None:
    if access.can_edit(user, letter):
        letter.preview_digest = render.content_digest(letter)
        letter.save(update_fields=["preview_digest"])
        log(letter, enums.Action.PREVIEWED, actor=user)


# --------------------------------------------------------------------------
# Lampiran & gambar isian
# --------------------------------------------------------------------------


def _check_pdf(data: bytes) -> None:
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    try:
        reader = PdfReader(io.BytesIO(data))
        encrypted = reader.is_encrypted
        pages = len(reader.pages)
    except (PdfReadError, ValueError, KeyError, OSError) as error:
        raise ValidationError(_("Berkas PDF rusak atau tidak terbaca.")) from error
    require(not encrypted, _("PDF terkunci sandi tidak dapat dilampirkan."))
    require(pages > 0, _("PDF tidak berisi halaman."))


def _check_image(data: bytes) -> None:
    from PIL import Image, UnidentifiedImageError

    require(len(data) <= 2 * 1024 * 1024, _("Ukuran gambar maksimal 2 MB."))
    try:
        image = Image.open(io.BytesIO(data))
        fmt = image.format
        size = image.size
    except (UnidentifiedImageError, OSError) as error:
        raise ValidationError(_("Berkas bukan gambar PNG/JPG.")) from error
    require(fmt in ("PNG", "JPEG"), _("Berkas bukan gambar PNG/JPG."))
    require(size[0] <= 6000 and size[1] <= 6000, _("Resolusi gambar terlalu besar."))


def _total_size(letter: Letter) -> int:
    return sum(letter.attachments.values_list("size", flat=True))


def add_attachment(
    letter: Letter, upload, user, *, kind=LetterAttachment.Kind.ATTACHMENT, field_key=""
) -> LetterAttachment:
    require(
        access.can_edit(user, letter), _("Lampiran hanya bisa diubah saat draf/revisi.")
    )
    data = upload.read()
    upload.seek(0)
    if kind == LetterAttachment.Kind.IMAGE:
        _check_image(data)
    else:
        require(upload.name.lower().endswith(".pdf"), _("%s bukan PDF.") % upload.name)
        _check_pdf(data)
    limit = PersuratanSettings.load().max_attachment_mb * 1024 * 1024
    require(
        _total_size(letter) + len(data) <= limit,
        _("Total lampiran melebihi %s MB.") % (limit // (1024 * 1024)),
    )
    item = LetterAttachment(
        letter=letter,
        kind=kind,
        field_key=field_key,
        name=upload.name[:255],
        size=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        uploaded_by=user,
    )
    item.file.save(upload.name, ContentFile(data), save=False)
    item.full_clean(exclude=["file"])
    item.save()
    log(letter, enums.Action.ATTACHED, actor=user, detail=item.name)
    return item


def remove_attachment(letter: Letter, attachment_id: int, user) -> None:
    require(
        access.can_edit(user, letter), _("Lampiran hanya bisa diubah saat draf/revisi.")
    )
    item = letter.attachments.filter(pk=attachment_id).first()
    if item is not None:
        item.file.delete(save=False)
        item.delete()
