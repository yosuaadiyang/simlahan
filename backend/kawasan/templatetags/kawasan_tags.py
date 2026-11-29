from django import template
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from kawasan.models import Lot, Stage

register = template.Library()

DESCRIPTIONS = {
    "kawasan-map": gettext_lazy(
        "Peta lot: tahap kerja sama, tata ruang & 3D, kelas hutan, pilih banyak lot."
    ),
    "kawasan-board": gettext_lazy(
        "Permintaan investasi per langkah direktorat; teruskan dengan disposisi."
    ),
    "kawasan-tasks": gettext_lazy("Tugas otomatis dan tugas tim dengan tenggat."),
    "kawasan-registers": gettext_lazy("Entitas sudah LoI dan booking beserta luasnya."),
    "kawasan-recap": gettext_lazy("Rekap per wilayah dan zona, siap cetak."),
}


@register.simple_tag(takes_context=True)
def kawasan_shortcuts(context):
    from kawasan import services
    from kawasan.views import tools

    request = context.get("request")
    if request is None or not services.can_view(request.user):
        return []
    return [
        {**tool, "description": DESCRIPTIONS.get(tool["name"], "")}
        for tool in tools(request.user)
    ]


def _stages():
    return list(Stage.objects.all())


@register.simple_tag
def kawasan_progress(investment):
    """Progres kerja sama sebuah permintaan investasi terhadap tahap kawasan:
    tahap tertinggi di antara lot yang diminati (None bila bukan lot kawasan)."""
    lots = list(
        Lot.objects.filter(plot__in=investment.plots.all()).select_related(
            "plot", "stage"
        )
    )
    if not lots:
        return None
    stages = _stages()
    best = max(lot.stage_order for lot in lots)
    last = stages[-1].order if stages else 0
    current = next((s for s in stages if s.order == best), None)
    return {
        "lots": lots,
        "stages": stages,
        "current": best,
        "stage": current,
        "label": current.name if current else _("Belum diproses"),
        "percent": round(max(best, 0) * 100 / last) if last else 0,
    }
