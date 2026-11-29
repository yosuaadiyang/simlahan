from django import template
from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

register = template.Library()

DESCRIPTIONS = {
    "persuratan-new": gettext_lazy("Buat surat baru dari template jenis surat."),
    "persuratan-mine": gettext_lazy("Draf, revisi, dan surat yang Anda buat."),
    "persuratan-tasks": gettext_lazy(
        "Surat yang menunggu persetujuan atau tanda tangan Anda."
    ),
    "persuratan-queue": gettext_lazy(
        "Surat siap terbit: beri nomor, kop final, lalu terbitkan."
    ),
    "persuratan-all": gettext_lazy("Seluruh surat dengan pencarian dan filter status."),
    "persuratan-profile": gettext_lazy("Jabatan dan gambar tanda tangan Anda."),
}


@register.simple_tag(takes_context=True)
def persuratan_shortcuts(context):
    """Pintasan halaman persuratan di indeks aplikasi sesuai hak pengguna."""
    from persuratan import access
    from persuratan.views import tools

    request = context.get("request")
    if request is None or not access.can_use(request.user):
        return []
    items = []
    for tool in tools(request.user):
        items.append({**tool, "description": DESCRIPTIONS.get(tool["name"], "")})
    if access.is_admin(request.user):
        items.append(
            {
                "url": reverse("admin:persuratan_lettertype_changelist"),
                "label": _("Template jenis surat"),
                "description": _("Kategori, jenis, isian khusus, dan template."),
            }
        )
    return items


@register.simple_tag
def persuratan_login_links():
    """Tautan daftar/aktivasi akun persuratan di halaman masuk panel."""
    from persuratan.models import PersuratanSettings

    links = []
    if PersuratanSettings.load().domain_list():
        links.append({"url": reverse("persuratan-signup"), "label": _("Daftar akun")})
    links.append({"url": reverse("persuratan-activate"), "label": _("Aktivasi akun")})
    return links
