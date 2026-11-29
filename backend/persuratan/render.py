"""Isi surat (template + isian) dan PDF pratinjau/final."""

import hashlib
import io
import json
import re

from django.utils import timezone
from django.utils.html import escape, format_html_join
from django.utils.translation import gettext as _

from alokasi.documents import qr_data_uri, render_pdf
from alokasi.templatetags.alokasi_tags import tanggal
from dokumen.sanitizer import sanitize_html
from persuratan import enums, fields
from persuratan.models import LetterAttachment, PersuratanSettings

FIELD_RE = re.compile(r"\{\{\s*([a-z0-9_]+)\.([a-z0-9_]+)\s*\}\}")
PENDING_NUMBER = "(nomor diberikan Document Control)"
PENDING_DATE = "(tanggal terbit)"

# Isian yang bisa disisipkan ke template (dipakai menu editor & validasi).
FIELD_GROUPS = (
    (
        "surat",
        "Surat",
        (
            ("isi", "Isi surat"),
            ("nomor", "Nomor surat"),
            ("tanggal", "Tanggal surat"),
            ("hal", "Judul/Hal/Tentang"),
            ("kepada", "Ditujukan kepada"),
            ("jabatan_tujuan", "Jabatan tujuan"),
            ("alamat", "Alamat lengkap"),
            ("lampiran", "Lampiran"),
            ("sifat", "Sifat surat"),
            ("klasifikasi", "Klasifikasi"),
            ("jenis", "Jenis surat"),
            ("kode_jenis", "Kode jenis"),
            ("bagian", "Bagian"),
            ("surat_masuk_nomor", "No. surat masuk"),
            ("surat_masuk_tanggal", "Tanggal surat masuk"),
            ("undangan", "Daftar undangan"),
            ("tembusan", "Daftar tembusan"),
        ),
    ),
    (
        "kop",
        "Kop / PT",
        (
            ("nama", "Nama PT"),
            ("kode", "Kode PT"),
            ("alamat", "Alamat PT"),
            ("telepon", "Telepon"),
            ("surel", "Surel"),
            ("situs", "Situs web"),
            ("nib", "NIB"),
            ("npwp", "NPWP"),
            ("bank", "Bank"),
            ("nama_rekening", "Nama rekening"),
            ("no_rekening", "No. rekening"),
        ),
    ),
    (
        "ttd",
        "Penanda tangan",
        (("nama", "Nama"), ("jabatan", "Jabatan")),
    ),
    (
        "ttd2",
        "Penanda tangan 2",
        (("nama", "Nama"), ("jabatan", "Jabatan")),
    ),
    (
        "pembuat",
        "Pembuat",
        (("nama", "Nama"), ("jabatan", "Jabatan")),
    ),
)
KNOWN_KEYS = {
    f"{group}.{key}" for group, _l, items in FIELD_GROUPS for key, _t in items
}


def editor_groups(schema=None) -> list[dict]:
    groups = [
        {
            "label": label,
            "fields": [{"key": f"{group}.{key}", "label": text} for key, text in items],
        }
        for group, label, items in FIELD_GROUPS
    ]
    if schema:
        groups.append(
            {
                "label": "Isian khusus",
                "fields": [
                    {"key": f"isian.{f['key']}", "label": f["label"]} for f in schema
                ],
            }
        )
    return groups


def unknown_fields(text: str, schema) -> list[str]:
    allowed = set(KNOWN_KEYS)
    for field in schema or []:
        allowed.add(f"isian.{field['key']}")
        if field["type"] == enums.FieldType.ITEMS:
            allowed.update(
                {f"isian.{field['key']}_total", f"isian.{field['key']}_terbilang"}
            )
    found = {f"{a}.{b}" for a, b in FIELD_RE.findall(text or "")}
    return sorted(found - allowed)


# --------------------------------------------------------------------------
# Konteks isian
# --------------------------------------------------------------------------


def person_name(user) -> str:
    if user is None:
        return ""
    return user.get_full_name() or user.email or user.username


def person_position(user) -> str:
    profile = getattr(user, "pejabat", None) if user is not None else None
    return profile.position if profile else ""


def _list_html(lines) -> str:
    if not lines:
        return ""
    return "<ol>%s</ol>" % format_html_join("", "<li>{}</li>", ((x,) for x in lines))


def _letterhead(letter):
    return letter.final_letterhead or letter.letterhead


def _kop_context(kop) -> dict:
    values = {
        "nama": kop.name,
        "kode": kop.code,
        "alamat": kop.address,
        "telepon": kop.phone,
        "surel": kop.email,
        "situs": kop.website,
        "nib": kop.nib,
        "npwp": kop.npwp,
        "bank": kop.bank_name,
        "nama_rekening": kop.account_name,
        "no_rekening": kop.account_number,
    }
    return {k: escape(v or "") for k, v in values.items()}


def _surat_context(letter) -> dict:
    values = {
        "nomor": letter.letter_number or PENDING_NUMBER,
        "tanggal": tanggal(letter.letter_date) if letter.letter_date else PENDING_DATE,
        "hal": letter.subject,
        "kepada": letter.addressee,
        "jabatan_tujuan": letter.addressee_position,
        "alamat": letter.address,
        "lampiran": letter.enclosure or "-",
        "sifat": letter.get_nature_display(),
        "klasifikasi": letter.get_classification_display(),
        "jenis": letter.letter_type.name,
        "kode_jenis": letter.letter_type.code,
        "bagian": letter.unit,
        "surat_masuk_nomor": letter.incoming_number,
        "surat_masuk_tanggal": (
            tanggal(letter.incoming_date) if letter.incoming_date else ""
        ),
    }
    shown = {k: escape(v or "") for k, v in values.items()}
    shown["alamat"] = "<br>".join(escape(x) for x in letter.address.splitlines())
    shown["isi"] = sanitize_html(letter.body or "")
    shown["undangan"] = _list_html(letter.invitees)
    shown["tembusan"] = _list_html(letter.carbon_copies)
    return shown


def _person(user) -> dict:
    return {
        "nama": escape(person_name(user)),
        "jabatan": escape(person_position(user)),
    }


def image_uris(letter) -> dict:
    from persuratan.models import file_data_uri

    found: dict = {}
    for item in letter.attachments.filter(kind=LetterAttachment.Kind.IMAGE).order_by(
        "uploaded_at", "pk"
    ):
        found.setdefault(item.field_key, []).append(file_data_uri(item.file))
    return found


def _fill(template: str, values: dict) -> str:
    def replace(match):
        group, key = match.groups()
        return str(values.get(group, {}).get(key, ""))

    return FIELD_RE.sub(replace, template or "")


def context(letter) -> dict:
    schema = fields.schema_for(letter.letter_type)
    values = {
        "surat": _surat_context(letter),
        "kop": _kop_context(_letterhead(letter)),
        "ttd": _person(letter.signer1),
        "ttd2": _person(letter.signer2),
        "pembuat": _person(letter.creator),
        "isian": fields.render_values(schema, letter.field_values, image_uris(letter)),
    }
    # Isian yang disisipkan di Isi Surat ikut diganti (satu tingkat, tanpa
    # memasukkan isi ke dirinya sendiri).
    surat = values["surat"]
    surat["isi"] = _fill(surat["isi"], {**values, "surat": {**surat, "isi": ""}})
    return values


def template_for(letter) -> str:
    body = (letter.letter_type.template_body or "").strip()
    if body:
        return body
    general = PersuratanSettings.load().general_template.strip()
    return general or "{{ surat.isi }}"


def merge(template: str, values: dict) -> str:
    return sanitize_html(_fill(template, values))


def body_html(letter) -> str:
    return merge(template_for(letter), context(letter))


# --------------------------------------------------------------------------
# Sidik isi (pratinjau wajib & keputusan tercatat pada isi tertentu)
# --------------------------------------------------------------------------


def _normalized(html: str) -> str:
    """Isi tanpa beda tulisan yang tidak mengubah tampilan (spasi, titik koma
    gaya), agar penyuntingan ulang editor tidak membatalkan pratinjau."""
    return re.sub(r"[\s;]+", "", sanitize_html(html or ""))


def content_digest(letter) -> str:
    attachments = list(
        letter.attachments.order_by("pk").values_list("sha256", "field_key")
    )
    payload = {
        "type": letter.letter_type_id,
        "template": letter.letter_type.template_version,
        "kop": letter.letterhead_id,
        "fields": [
            letter.unit,
            letter.nature,
            letter.classification,
            letter.incoming_number,
            str(letter.incoming_date or ""),
            letter.subject,
            letter.addressee,
            letter.addressee_position,
            letter.enclosure,
            letter.address,
            _normalized(letter.body),
            letter.keywords,
        ],
        "values": letter.field_values,
        "people": [
            letter.signer1_id,
            letter.signer2_id,
            letter.is_plh,
            letter.plh_for_id,
        ],
        "lists": [letter.carbon_copies, letter.invitees],
        "attachments": attachments,
    }
    raw = json.dumps(payload, sort_keys=True, default=str).encode()
    return hashlib.sha256(raw).hexdigest()


# --------------------------------------------------------------------------
# PDF
# --------------------------------------------------------------------------


def _signature_cells(letter, final_steps: dict) -> list[dict]:
    cells = []
    for kind, user in (
        (enums.StepKind.SIGNER1, letter.signer1),
        (enums.StepKind.SIGNER2, letter.signer2),
    ):
        if user is None:
            continue
        step = final_steps.get(kind)
        position = (step.signer_position if step else "") or person_position(user)
        plh_note = ""
        if kind == enums.StepKind.SIGNER1 and letter.is_plh:
            plh_note = _("Plh. %(position)s") % {
                "position": person_position(letter.plh_for)
                or person_name(letter.plh_for)
            }
        cells.append(
            {
                "position": position,
                "plh": plh_note,
                "name": (step.signer_name if step else "") or person_name(user),
                "image": step.signature_image if step else "",
                "signed": bool(step and step.status == enums.StepStatus.APPROVED),
            }
        )
    return cells


def _signed_steps(letter) -> dict:
    return {
        step.kind: step
        for step in letter.steps.filter(
            kind__in=enums.SIGNER_KINDS, status=enums.StepStatus.APPROVED
        )
    }


def verification_url(letter) -> str:
    from alokasi.services import portal_url

    return portal_url(f"persuratan/verifikasi/{letter.verify_token}/")


def pdf_context(letter, *, final: bool) -> dict:
    template = template_for(letter)
    kop = _letterhead(letter)
    url = verification_url(letter)
    return {
        "letter": letter,
        "kop": kop,
        "header_image": kop.header_data_uri,
        "footer_image": kop.footer_data_uri,
        "body": body_html(letter),
        "number": letter.letter_number or PENDING_NUMBER,
        "date": tanggal(letter.letter_date) if letter.letter_date else PENDING_DATE,
        "signatures": _signature_cells(letter, _signed_steps(letter)),
        "show_cc": "surat.tembusan" not in template.replace(" ", ""),
        "show_invitees": "surat.undangan" not in template.replace(" ", ""),
        "steps": list(letter.steps.select_related("user").order_by("order", "pk")),
        "final": final,
        "verification_url": url,
        "qr": qr_data_uri(url) if final else "",
        "generated_at": timezone.now(),
    }


def _attachment_pdfs(letter) -> list[bytes]:
    parts = []
    for item in letter.attachments.filter(kind=LetterAttachment.Kind.ATTACHMENT):
        with item.file.open("rb") as handle:
            parts.append(handle.read())
    return parts


def _merge(parts: list[bytes]) -> bytes:
    from pypdf import PdfReader, PdfWriter

    writer = PdfWriter()
    for data in parts:
        for page in PdfReader(io.BytesIO(data)).pages:
            writer.add_page(page)
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def letter_pdf(letter, *, final: bool = False) -> bytes:
    from dokumen.pdf import watermark

    data = render_pdf("persuratan/pdf/letter.html", pdf_context(letter, final=final))
    attachments = _attachment_pdfs(letter)
    if attachments:
        data = _merge([data] + attachments)
    if not final:
        data = watermark(data, [_("PRATINJAU"), _("belum terbit")])
    return data
