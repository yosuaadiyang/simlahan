"""Draf surat minat (Letter of Intent) dari templat pengaturan kawasan."""

import re
from decimal import Decimal, InvalidOperation

from django.utils import timezone
from django.utils.html import escape, linebreaks
from django.utils.safestring import mark_safe

from alokasi.models import LandPlot
from kawasan.models import KawasanSettings

PLACEHOLDER = re.compile(r"{{\s*([a-z_]+)\s*}}")
MAX_TEXT = 2000

DEFAULT_TEMPLATE = """Kepada Yth.
Pimpinan {{ pengelola }}
di tempat

Perihal: Surat Minat (Letter of Intent) Pemanfaatan Lahan

Dengan hormat,

Kami yang bertanda tangan di bawah ini:
Nama: {{ penandatangan }}
Jabatan: {{ jabatan }}
Bertindak untuk dan atas nama {{ perusahaan }}, beralamat di {{ alamat }}
(surel {{ email }}, telepon {{ telepon }}),

dengan ini menyampaikan minat untuk memanfaatkan lahan pada lot {{ lot }} dengan luas
indikatif {{ luas }} guna kegiatan usaha {{ kegiatan }}.

Rencana nilai investasi sebesar {{ nilai_investasi }} dengan serapan tenaga kerja
{{ tenaga_kerja }} orang. Kebutuhan air {{ air }}, listrik {{ listrik }}, dan
pengelolaan limbah: {{ limbah }}. Rencana jadwal mulai: {{ jadwal }}.

Surat ini merupakan pernyataan minat dan tidak mengikat para pihak sampai
ditandatanganinya perjanjian. Kami bersedia melengkapi dokumen yang diperlukan
dan mengikuti proses evaluasi.

Demikian surat ini kami sampaikan. Atas perhatiannya kami ucapkan terima kasih.

{{ tanggal }}
{{ perusahaan }}



{{ penandatangan }}
{{ jabatan }}"""


def _text(data, key, default="") -> str:
    return " ".join(str(data.get(key, "") or default).split())[:MAX_TEXT]


def _rupiah(value: str) -> str:
    try:
        number = Decimal(str(value).replace(".", "").replace(",", "."))
    except (InvalidOperation, ValueError):
        return ""
    if not number.is_finite() or number <= 0:
        return ""
    return "Rp" + f"{number:,.0f}".replace(",", ".")


def _plots(data):
    ids = [int(v) for v in data.getlist("plots") if str(v).isdigit()][:50]
    return list(LandPlot.objects.filter(pk__in=ids, is_published=True).order_by("code"))


def _address(street: str, city: str) -> str:
    """Alamat + kota, tanpa mengulang kota yang sudah tertulis di alamat."""
    if not city or city.lower() in (street or "").lower():
        return street
    return ", ".join(filter(None, (street, city)))


def _company(data, applicant) -> dict:
    """Identitas perusahaan: dari akun, atau dari isian formulir tanpa akun."""
    if applicant:
        return {
            "perusahaan": applicant.name,
            "alamat": _address(applicant.address, applicant.city),
            "email": applicant.user.email,
            "telepon": applicant.phone,
            "penandatangan": applicant.pic_name,
            "jabatan": applicant.pic_position,
        }

    def own(key, field):
        return _text(data, key) or _text(data, f"akun-{field}")

    return {
        "perusahaan": own("perusahaan", "name"),
        "alamat": _address(own("alamat", "address"), _text(data, "akun-city")),
        "email": own("email", "email"),
        "telepon": own("telepon", "phone"),
        "penandatangan": _text(data, "akun-pic_name"),
        "jabatan": _text(data, "akun-pic_position"),
    }


def draft_context(data, applicant=None) -> dict:
    config = KawasanSettings.load()
    company = _company(data, applicant)
    plots = _plots(data)
    total = sum((p.area_m2 or Decimal("0") for p in plots), Decimal("0"))
    if not total:
        try:
            total = Decimal(str(data.get("requested_area_m2") or "0"))
        except InvalidOperation:
            total = Decimal("0")
    values = {
        **company,
        "penandatangan": _text(data, "signer_name") or company["penandatangan"],
        "jabatan": _text(data, "signer_position") or company["jabatan"],
        "kegiatan": _text(data, "project_name") or _text(data, "activity"),
        "nilai_investasi": _rupiah(data.get("investment_value", "")),
        "tenaga_kerja": _text(data, "workforce"),
        "air": (
            (_text(data, "water_m3_day") + " m³/hari")
            if _text(data, "water_m3_day")
            else ""
        ),
        "listrik": (
            (_text(data, "power_kva") + " kVA") if _text(data, "power_kva") else ""
        ),
        "limbah": _text(data, "waste_management"),
        "jadwal": _text(data, "target_start"),
        "lot": ", ".join(p.code for p in plots),
        "luas": (
            (
                f"{total / 10000:,.2f} ha".replace(",", "#")
                .replace(".", ",")
                .replace("#", ".")
            )
            if total
            else ""
        ),
        "pengelola": config.display_manager,
        "tanggal": timezone.localdate().strftime("%d-%m-%Y"),
    }
    template = config.loi_template.strip() or DEFAULT_TEMPLATE

    def fill(match):
        value = values.get(match.group(1))
        if value is None:
            return match.group(0)
        return escape(value) if value else "…………"

    # Templat di-escape lebih dulu, lalu isian (juga di-escape) disisipkan:
    # isian investor tidak dapat menyisipkan HTML ke PDF.
    body = PLACEHOLDER.sub(fill, escape(template))
    return {
        "values": values,
        "body": mark_safe(linebreaks(body, autoescape=False)),
        "plots": plots,
        "total": total,
        "config": config,
    }
