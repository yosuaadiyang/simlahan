"""Tag ``{% live_script %}``: pasang pemantau data real time di halaman panel.

Topik diambil dari konteks templat:
- ``live_topics`` (daftar/string berkoma) bila tampilan menentukan sendiri;
- halaman daftar (changelist, ada ``cl``) → model daftar itu.
Formulir ubah/tambah/hapus tidak dipantau (pengguna sedang menyunting), dan
indeks panel hanya berisi tautan menu (tanpa data).
"""

from django import template
from django.templatetags.static import static
from django.urls import reverse
from django.utils.html import format_html

from utils import realtime

register = template.Library()


def page_topics(context) -> list[str]:
    explicit = context.get("live_topics")
    if explicit:
        if isinstance(explicit, str):
            explicit = explicit.split(",")
        return realtime.expand(explicit)
    changelist = context.get("cl")
    model = getattr(changelist, "model", None)
    if model is not None:
        topic = realtime.topic_for(model)
        return [topic] if topic else []
    return []


@register.simple_tag(takes_context=True)
def live_script(context):
    request = context.get("request")
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return ""
    topics = page_topics(context)
    if not topics:
        return ""
    return format_html(
        '<script src="{}" data-live-url="{}" data-live-topics="{}" '
        'data-live-since="{}" defer></script>',
        static("simlahan/live.js"),
        reverse("akun-realtime"),
        ",".join(topics),
        realtime.now_ms(),
    )
