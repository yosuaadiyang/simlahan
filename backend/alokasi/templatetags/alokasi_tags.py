"""Filter templat: format rupiah, luas, dan tanggal Bahasa Indonesia."""

import datetime
import re
from decimal import Decimal, InvalidOperation

from django import template
from django.utils import timezone
from django.utils.html import conditional_escape, format_html, format_html_join
from django.utils.safestring import mark_safe

register = template.Library()

MONTHS = (
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
)


def _group(value: Decimal, decimals: int) -> str:
    text = f"{value:,.{decimals}f}"
    # 1,234,567.89 → 1.234.567,89
    return text.replace(",", "_").replace(".", ",").replace("_", ".")


@register.filter
def rupiah(value) -> str:
    if value in (None, ""):
        return "-"
    try:
        amount = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        return str(value)
    sign = "-" if amount < 0 else ""
    return sign + "Rp" + _group(abs(amount), 0)


@register.filter
def angka(value, decimals=0) -> str:
    if value in (None, ""):
        return "-"
    try:
        return _group(Decimal(value), int(decimals))
    except (InvalidOperation, TypeError, ValueError):
        return str(value)


@register.filter(needs_autoescape=True)
def patah(value, autoescape=True) -> str:
    """Sisipkan titik patah baris (<wbr>) setelah pemisah ribuan sehingga
    nominal panjang di kartu sempit pindah baris dengan rapi, tidak meluber."""
    text = str(conditional_escape(value) if autoescape else value)
    return mark_safe(text.replace(".", ".<wbr>"))


@register.filter(needs_autoescape=True)
def kpi(value, autoescape=True) -> str:
    """Angka kartu ringkasan: seperti ``patah``, tetapi nominal panjang
    dikecilkan dulu agar tetap satu baris dan baru dipatah bila masih sempit."""
    text = str(value)
    html = patah(value, autoescape=autoescape)
    if len(text) > 15:
        return mark_safe(f'<span class="kpi-panjang kpi-panjang--sm">{html}</span>')
    if len(text) > 11:
        return mark_safe(f'<span class="kpi-panjang kpi-panjang--md">{html}</span>')
    return html


@register.filter
def hektare(value) -> str:
    """Luas m² sebagai hektare, contoh 125000 → '12,5 ha'."""
    if value in (None, ""):
        return "-"
    try:
        ha = Decimal(value) / Decimal(10000)
    except (InvalidOperation, TypeError, ValueError):
        return str(value)
    text = _group(ha, 2).rstrip("0").rstrip(",")
    return f"{text} ha"


@register.filter
def tanggal(value) -> str:
    if not value:
        return "-"
    if isinstance(value, datetime.datetime):
        if timezone.is_aware(value):
            value = timezone.localtime(value)
        value = value.date()
    return f"{value.day} {MONTHS[value.month - 1]} {value.year}"


@register.filter
def bulan_ke_tahun(months) -> str:
    """Contoh: 30 → '2 tahun 6 bulan'."""
    if months in (None, ""):
        return "-"
    months = int(months)
    years, rest = divmod(months, 12)
    parts = []
    if years:
        parts.append(f"{years} tahun")
    if rest or not parts:
        parts.append(f"{rest} bulan")
    return " ".join(parts)


class OfficialSourcesNode(template.Node):
    """Render isi halaman lalu tambahkan tautan sumber resmi untuk topiknya."""

    child_nodelists = ("nodelist",)

    def __init__(self, nodelist):
        self.nodelist = nodelist

    def render(self, context):
        from utils.official_sources import sources_for_text

        content = self.nodelist.render(context)
        present = set(re.findall(r'href="(https://[^"]+)"', content))
        sources = sources_for_text(content, exclude=present)
        if not sources:
            return content
        items = format_html_join(
            "",
            '<li><a href="{}" target="_blank" rel="noopener noreferrer">{}</a>'
            ' <span class="source-url">{}</span></li>',
            ((url, label, url) for label, url in sources),
        )
        box = format_html(
            '<aside class="related-sources" aria-label="Sumber resmi terkait">'
            "<h2>Sumber resmi terkait</h2>"
            "<p>Informasi pemerintah di halaman ini berasal dari sumber resmi berikut. "
            "Bila ada perbedaan, yang berlaku adalah sumber resmi.</p>"
            "<ul>{}</ul></aside>",
            items,
        )
        return mark_safe(content + box)


@register.simple_tag(takes_context=True)
def status_lahan(context, plot):
    """Lencana status lahan yang sama di semua halaman portal."""
    from kawasan.services import held_plots, plot_badge

    request = context.get("request")
    held = getattr(request, "_held_plots", None)
    if held is None:
        held = held_plots()
        if request is not None:
            request._held_plots = held
    css, label = plot_badge(plot, held)
    return format_html('<span class="badge badge-{}">{}</span>', css, label)


@register.tag("sumber_resmi")
def official_sources_box(parser, token):
    """``{% sumber_resmi %}…{% endsumber_resmi %}``: kotak sumber resmi terkait."""
    nodelist = parser.parse(("endsumber_resmi",))
    parser.delete_first_token()
    return OfficialSourcesNode(nodelist)
