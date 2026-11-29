"""Isian khusus per jenis surat: skema, pembersihan nilai dari formulir, dan
tampilan HTML untuk template (``{{ isian.<kunci> }}``)."""

import datetime
import re
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.utils.html import escape, format_html, format_html_join
from django.utils.translation import gettext as _

from alokasi.templatetags.alokasi_tags import angka, rupiah, tanggal
from dokumen.sanitizer import sanitize_html
from persuratan.enums import FieldType

KEY_RE = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
MAX_FIELDS = 40
MAX_OPTIONS = 60
MAX_ITEMS = 200
MAX_LIST_LINES = 100
MAX_TEXT = 5000
MAX_RICH = 200_000
MAX_AMOUNT = Decimal("1e15")
ITEM_COLUMNS = ("uraian", "jumlah", "satuan", "harga")
LIST_TYPES = (FieldType.NUMBERED, FieldType.BULLETS)
SIMPLE_TYPES = (
    FieldType.TEXT,
    FieldType.PARAGRAPH,
    FieldType.NUMBER,
    FieldType.MONEY,
    FieldType.DATE,
    FieldType.CHOICE,
    FieldType.RICH,
)


# --------------------------------------------------------------------------
# Skema
# --------------------------------------------------------------------------


def _clean_entry(entry, seen: set) -> dict:
    if not isinstance(entry, dict):
        raise ValidationError(_("Setiap isian harus berupa objek."))
    key = str(entry.get("key", "")).strip()
    if not KEY_RE.match(key):
        raise ValidationError(
            _("Kunci isian '%s' tidak sah (huruf kecil, angka, garis bawah).") % key
        )
    if key in seen:
        raise ValidationError(_("Kunci isian '%s' dipakai dua kali.") % key)
    seen.add(key)
    kind = str(entry.get("type", FieldType.TEXT))
    if kind not in FieldType.values:
        raise ValidationError(_("Jenis isian '%s' tidak dikenal.") % kind)
    options = [
        str(o).strip()[:200] for o in entry.get("options") or [] if str(o).strip()
    ]
    if kind == FieldType.CHOICE and not options:
        raise ValidationError(_("Isian pilihan '%s' wajib punya opsi.") % key)
    return {
        "key": key,
        "label": str(entry.get("label") or key)[:120],
        "type": kind,
        "required": bool(entry.get("required")),
        "options": options[:MAX_OPTIONS],
        "hint": str(entry.get("hint") or "")[:300],
    }


def validate_schema(schema) -> list[dict]:
    """Normalkan daftar isian; ``ValidationError`` bila tidak sah."""
    if schema in (None, ""):
        return []
    if not isinstance(schema, list):
        raise ValidationError(_("Isian khusus harus berupa daftar."))
    if len(schema) > MAX_FIELDS:
        raise ValidationError(_("Maksimal %s isian per jenis surat.") % MAX_FIELDS)
    seen: set = set()
    return [_clean_entry(entry, seen) for entry in schema]


def schema_for(letter_type) -> list[dict]:
    try:
        return validate_schema(letter_type.fields if letter_type else [])
    except ValidationError:
        return []


# --------------------------------------------------------------------------
# Nilai dari formulir
# --------------------------------------------------------------------------


def parse_decimal(value: str) -> Decimal | None:
    text = (value or "").strip().replace(" ", "")
    if not text:
        return None
    # 1.250.000,50 → 1250000.50 ; 1250000.5 tetap.
    if "," in text:
        text = text.replace(".", "").replace(",", ".")
    elif text.count(".") > 1:
        text = text.replace(".", "")
    try:
        number = Decimal(text)
    except InvalidOperation as error:
        raise ValidationError(_("Angka '%s' tidak sah.") % value) from error
    if not number.is_finite() or abs(number) >= MAX_AMOUNT:
        raise ValidationError(_("Angka '%s' di luar batas.") % value)
    return number


def _decimal_text(value: str) -> str:
    number = parse_decimal(value)
    return "" if number is None else format(number.normalize(), "f")


def _date_text(value: str) -> str:
    text = (value or "").strip()
    if not text:
        return ""
    try:
        return datetime.date.fromisoformat(text).isoformat()
    except ValueError as error:
        raise ValidationError(_("Tanggal '%s' tidak sah.") % value) from error


def _choice_text(field: dict, value: str) -> str:
    text = (value or "").strip()
    if text and text not in field["options"]:
        raise ValidationError(_("Pilihan untuk %s tidak sah.") % field["label"])
    return text


def _simple_value(field: dict, raw: str):
    kind = field["type"]
    if kind in (FieldType.NUMBER, FieldType.MONEY):
        return _decimal_text(raw)
    if kind == FieldType.DATE:
        return _date_text(raw)
    if kind == FieldType.CHOICE:
        return _choice_text(field, raw)
    if kind == FieldType.RICH:
        return sanitize_html((raw or "")[:MAX_RICH])
    return (raw or "").strip()[:MAX_TEXT]


def _list_value(raw: str) -> list[str]:
    lines = [line.strip()[:1000] for line in (raw or "").splitlines()]
    return [line for line in lines if line][:MAX_LIST_LINES]


def _items_value(data, key: str) -> list[dict]:
    columns = {c: data.getlist(f"isian__{key}__{c}") for c in ITEM_COLUMNS}
    rows = []
    for index in range(min(len(columns["uraian"]), MAX_ITEMS)):
        row = {
            c: (columns[c][index] if index < len(columns[c]) else "")
            for c in ITEM_COLUMNS
        }
        if not any(str(v).strip() for v in row.values()):
            continue
        rows.append(
            {
                "uraian": row["uraian"].strip()[:500],
                "jumlah": _decimal_text(row["jumlah"]) or "1",
                "satuan": row["satuan"].strip()[:40],
                "harga": _decimal_text(row["harga"]) or "0",
            }
        )
    return rows


def _is_empty(value) -> bool:
    return value in ("", None, [], {})


def values_from_post(schema: list[dict], data) -> tuple[dict, list[str]]:
    """Ambil nilai isian dari ``request.POST``; kembalikan (nilai, galat)."""
    values, errors = {}, []
    for field in schema:
        key, kind = field["key"], field["type"]
        if kind == FieldType.IMAGES:
            continue
        try:
            if kind == FieldType.ITEMS:
                values[key] = _items_value(data, key)
            elif kind in LIST_TYPES:
                values[key] = _list_value(data.get(f"isian__{key}", ""))
            else:
                values[key] = _simple_value(field, data.get(f"isian__{key}", ""))
        except ValidationError as error:
            errors.extend(f"{field['label']}: {m}" for m in error.messages)
    return values, errors


def missing_required(schema: list[dict], values: dict, image_keys: set) -> list[str]:
    missing = []
    for field in schema:
        if not field["required"]:
            continue
        if field["type"] == FieldType.IMAGES:
            if field["key"] not in image_keys:
                missing.append(field["label"])
        elif _is_empty(values.get(field["key"])):
            missing.append(field["label"])
    return missing


# --------------------------------------------------------------------------
# Tampilan HTML
# --------------------------------------------------------------------------


def item_totals(rows: list[dict]) -> tuple[list[dict], Decimal]:
    shown, total = [], Decimal(0)
    for row in rows or []:
        try:
            quantity = Decimal(str(row.get("jumlah") or "0"))
            price = Decimal(str(row.get("harga") or "0"))
        except InvalidOperation:
            quantity, price = Decimal(0), Decimal(0)
        subtotal = quantity * price
        total += subtotal
        shown.append({**row, "subtotal": subtotal})
    return shown, total


def _items_html(rows) -> str:
    shown, total = item_totals(rows)
    if not shown:
        return ""
    body = format_html_join(
        "",
        '<tr><td>{}</td><td>{}</td><td style="text-align:right">{}</td><td>{}</td>'
        '<td style="text-align:right">{}</td><td style="text-align:right">{}</td></tr>',
        (
            (
                index,
                row["uraian"],
                angka(row["jumlah"], 2).rstrip("0").rstrip(","),
                row["satuan"],
                rupiah(row["harga"]),
                rupiah(row["subtotal"]),
            )
            for index, row in enumerate(shown, start=1)
        ),
    )
    return format_html(
        '<table border="1" cellpadding="4" width="100%">'
        "<thead><tr><th>No</th><th>Uraian</th><th>Jumlah</th>"
        "<th>Satuan</th><th>Harga satuan</th><th>Subtotal</th></tr></thead>"
        '<tbody>{}<tr><th colspan="5" style="text-align:right">Total</th>'
        '<th style="text-align:right">{}</th></tr></tbody></table>',
        body,
        rupiah(total),
    )


def _list_html(kind: str, lines) -> str:
    if not lines:
        return ""
    items = format_html_join("", "<li>{}</li>", ((line,) for line in lines))
    if kind == FieldType.NUMBERED:
        return format_html("<ol>{}</ol>", items)
    return format_html("<ul>{}</ul>", items)


def _images_html(uris: list[str]) -> str:
    return format_html_join(
        "",
        '<p><img src="{}" width="420"></p>',
        ((uri,) for uri in uris if uri),
    )


def _simple_html(kind: str, value) -> str:
    if _is_empty(value):
        return ""
    if kind == FieldType.MONEY:
        return escape(rupiah(value))
    if kind == FieldType.NUMBER:
        return escape(angka(value, 2).rstrip("0").rstrip(","))
    if kind == FieldType.DATE:
        return escape(tanggal(datetime.date.fromisoformat(value)))
    if kind == FieldType.RICH:
        return sanitize_html(value)
    if kind == FieldType.PARAGRAPH:
        return "<br>".join(escape(line) for line in str(value).splitlines())
    return escape(value)


def render_values(schema: list[dict], values: dict, images: dict) -> dict:
    """``{kunci: html}`` plus ``<kunci>_total`` dan ``<kunci>_terbilang`` untuk tabel item."""
    shown = {}
    for field in schema:
        key, kind = field["key"], field["type"]
        value = (values or {}).get(key)
        if kind == FieldType.ITEMS:
            shown[key] = _items_html(value)
            _rows, total = item_totals(value)
            shown[f"{key}_total"] = escape(rupiah(total))
            shown[f"{key}_terbilang"] = escape(terbilang_rupiah(total))
        elif kind in LIST_TYPES:
            shown[key] = _list_html(kind, value)
        elif kind == FieldType.IMAGES:
            shown[key] = _images_html(images.get(key, []))
        else:
            shown[key] = _simple_html(kind, value)
    return shown


# --------------------------------------------------------------------------
# Terbilang
# --------------------------------------------------------------------------

_UNITS = (
    "",
    "satu",
    "dua",
    "tiga",
    "empat",
    "lima",
    "enam",
    "tujuh",
    "delapan",
    "sembilan",
    "sepuluh",
    "sebelas",
)
_SCALES = (
    (10**12, "triliun"),
    (10**9, "miliar"),
    (10**6, "juta"),
    (1000, "ribu"),
)


def _below_thousand(n: int) -> str:
    if n < 12:
        return _UNITS[n]
    if n < 20:
        return f"{_UNITS[n - 10]} belas"
    if n < 100:
        rest = _below_thousand(n % 10)
        return f"{_UNITS[n // 10]} puluh {rest}".strip()
    head = "seratus" if n // 100 == 1 else f"{_UNITS[n // 100]} ratus"
    return f"{head} {_below_thousand(n % 100)}".strip()


def terbilang(n: int) -> str:
    n = int(n)
    if n == 0:
        return "nol"
    if n < 0:
        return f"minus {terbilang(-n)}"
    parts = []
    for scale, name in _SCALES:
        if n >= scale:
            count, n = divmod(n, scale)
            if scale == 1000 and count == 1:
                parts.append("seribu")
            else:
                parts.append(f"{terbilang(count)} {name}")
    if n:
        parts.append(_below_thousand(n))
    return " ".join(parts)


def terbilang_rupiah(amount) -> str:
    try:
        value = int(Decimal(str(amount)).to_integral_value())
    except (InvalidOperation, ValueError):
        return ""
    return f"{terbilang(value)} rupiah".capitalize()
