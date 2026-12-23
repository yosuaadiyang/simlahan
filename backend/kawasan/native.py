"""Layar kawasan di aplikasi Android dan iOS.

Peta web digerakkan skrip, sedangkan aplikasi tidak pernah menjalankan skrip
halaman. Untuk aplikasi, alamat yang sama menjawab dengan tiga hal:

- halaman ringkas (ringkasan, saringan, daftar lot) untuk semua versi;
- ``map-config``: peta berlapis yang sudah dikenal semua versi;
- ``native-screen``: penanda layar peta khusus (aplikasi 1.0.7+), yang memuat
  isinya dari ``?isi=layar``. Label dan angka sudah jadi dari server supaya
  Android dan iOS menampilkan hal yang persis sama.
"""

import json
import math
from urllib.parse import urlencode

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.http import Http404, JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from alokasi.investment_forms import MAX_PLOTS_PER_REQUEST
from alokasi.templatetags.alokasi_tags import angka, hektare, rupiah
from kawasan import enums, services

LIST_LIMIT = 100
ZONE_COLOR, BOUNDARY_COLOR = "#f5b700", "#e5484d"
# Peta berlapis tidak punya keterangan warna, jadi namanya menyebut warnanya.
STATUS_COLOR_NAMES = {
    enums.PublicStatus.AVAILABLE: gettext_lazy("hijau"),
    enums.PublicStatus.VERIFYING: gettext_lazy("kuning"),
    enums.PublicStatus.RESERVED: gettext_lazy("jingga"),
    enums.PublicStatus.ACTIVE: gettext_lazy("biru"),
    enums.PublicStatus.INFO: gettext_lazy("abu-abu"),
}


# --------------------------------------------------------------------------
# Kartu lot: bentuk yang sama untuk publik dan petugas
# --------------------------------------------------------------------------


def _dms(value: float, positive: str, negative: str) -> str:
    total = round(abs(value) * 3600)
    side = positive if value >= 0 else negative
    return f"{total // 3600}°{total % 3600 // 60:02d}'{total % 60:02d}\" {side}"


def _coordinate(center) -> str:
    if not center:
        return ""
    lng, lat = center
    return f"{_dms(lat, 'LU', 'LS')}, {_dms(lng, 'BT', 'BB')}"


def _capacity(envelope) -> list[dict]:
    if not envelope:
        return []
    return [
        {
            "label": _("Tapak bangunan (KDB)"),
            "value": f"{angka(envelope['kdb'])}%",
            "percent": min(envelope["kdb"], 100),
        },
        {
            "label": _("Ruang hijau (KDH)"),
            "value": f"≥ {angka(envelope['kdh'])}%",
            "percent": min(envelope["kdh"], 100),
        },
        {
            "label": _("Luas tapak"),
            "value": f"{angka(envelope['footprint_m2'])} m²",
            "percent": None,
        },
        {
            "label": _("Luas lantai"),
            "value": _("%(area)s m², %(floors)s lantai")
            % {
                "area": angka(envelope["gfa_effective_m2"]),
                "floors": envelope["floors"],
            },
            "percent": None,
        },
    ]


def _rows(pairs) -> list[list[str]]:
    return [[str(label), str(value)] for label, value in pairs if value]


def _card(feature, *, badge, rows, links, rate, extra) -> dict:
    p = feature["properties"]
    return {
        "code": p["code"],
        "name": p["name"],
        "geometry": feature["geometry"],
        "center": p["center"],
        "area_m2": p["area_m2"],
        "area": hektare(p["area_m2"]),
        "badge": badge,
        "zone": str(p["zone_id"] or ""),
        "rows": _rows(rows),
        "capacity": _capacity(p.get("envelope")),
        "rate": rate,
        "estimate": rupiah(round(p["area_m2"] * rate)) if rate else "",
        "links": links,
        **extra,
    }


def _status_label(key) -> str:
    return str(enums.PublicStatus(key).label)


def _public_card(feature) -> dict:
    p = feature["properties"]
    code = urlencode({"lahan": p["code"]})
    return _card(
        feature,
        badge={
            "label": _status_label(p["status"]),
            "color": enums.PUBLIC_STATUS_COLORS[p["status"]],
        },
        rows=[
            (_("Peruntukan"), p["use"]),
            (_("Wilayah"), p["region"]),
            (_("Zona"), p["zone"]),
            (_("Pulau"), p["island"]),
            (_("Kecamatan"), p["district"]),
            (_("Kelurahan"), p["village"]),
            (_("Koordinat"), _coordinate(p["center"])),
        ],
        rate=p["rate"],
        links={
            "request": (
                f"{reverse('portal:investment_request_create')}?{code}"
                if p["loi"]
                else ""
            ),
            "detail": p["url"],
            "kml": reverse("kawasan-lot-kml", args=[p["code"]]),
            "contact": (
                reverse("portal:contact")
                if p["status"] == enums.PublicStatus.INFO
                else ""
            ),
            "manage": "",
        },
        extra={"status": p["status"], "use": str(p["use_id"]), "stage": ""},
    )


def _track(steps, index) -> str:
    return str(steps[index]) if index else ""


def _staff_card(feature) -> dict:
    p = feature["properties"]
    page = reverse("kawasan-map")
    return _card(
        feature,
        badge={"label": p["stage"] or _("Belum diisi"), "color": p["stage_color"]},
        rows=[
            (_("Status di portal"), p["status_label"]),
            (_("Peruntukan"), p["use"]),
            (_("Wilayah"), p["region"]),
            (_("Zona"), p["zone"]),
            (_("Perusahaan"), p["investor"]),
            (_("Permohonan"), p["request"]),
            (_("Nilai investasi"), rupiah(p["investment"]) if p["investment"] else ""),
            (
                _("Tenaga kerja"),
                _("%s orang") % angka(p["workforce"]) if p["workforce"] else "",
            ),
            (_("HPL"), _track(enums.HPL_STEPS, p["hpl"])),
            (_("PL otoritas kawasan"), _track(enums.PL_STEPS, p["pl"])),
            (_("Clean & Clear"), _track(enums.CC_STEPS, p["cc"])),
            (_("Koordinat"), _coordinate(p["center"])),
        ],
        rate=0,
        links={
            "request": "",
            "detail": (
                reverse("portal:plot_detail", args=[p["code"]])
                if p["published"]
                else ""
            ),
            "kml": reverse("kawasan-lot-kml", args=[p["code"]]),
            "contact": "",
            "manage": f"{page}?{urlencode({'lot': p['code'], 'kelola': 1})}",
        },
        extra={
            "status": p["status"],
            "use": str(p["use_id"] or 0),
            "stage": p["stage_group"],
        },
    )


# --------------------------------------------------------------------------
# Isi peta
# --------------------------------------------------------------------------


def _mode(key, label, items, cards) -> dict:
    """Satu cara mewarnai peta; pilihannya sekaligus saringan."""
    groups: dict[str, list] = {}
    for card in cards:
        groups.setdefault(card[key], []).append(card["area_m2"])
    return {
        "key": key,
        "label": label,
        "items": [
            {
                "key": str(value),
                "label": str(text),
                "color": color,
                "count": len(groups[str(value)]),
                "area": hektare(sum(groups[str(value)])),
            }
            for value, text, color in items
            if str(value) in groups
        ],
    }


def _status_items():
    return [
        (key, enums.PublicStatus(key).label, enums.PUBLIC_STATUS_COLORS[key])
        for key in enums.PublicStatus.values
    ]


def _outline(features, color) -> dict:
    return {
        "type": "FeatureCollection",
        "features": [
            {
                **feature,
                "properties": {
                    "name": feature["properties"].get("name", ""),
                    "color": color,
                    "outline": True,
                },
            }
            for feature in features
        ],
    }


def _content(data, cards, modes) -> dict:
    zones = {}
    for card in cards:
        if card["zone"]:
            zones.setdefault(card["zone"], dict(card["rows"]).get(_("Zona"), ""))
    return {
        "cards": cards,
        "modes": [mode for mode in modes if mode["items"]],
        "zones": [
            {"key": key, "label": label}
            for key, label in sorted(zones.items(), key=lambda z: z[1])
        ],
        "outlines": [
            {
                "key": "zona",
                "label": _("Zona"),
                "visible": True,
                "features": _outline(data["zones"]["features"], ZONE_COLOR),
            },
            {
                "key": "batas",
                "label": _("Batas wilayah kerja"),
                "visible": True,
                "features": _outline(data["boundary"]["features"], BOUNDARY_COLOR),
            },
        ],
    }


def _public_content() -> dict:
    from kawasan.public_views import public_map_json

    data = json.loads(public_map_json())
    cards = [_public_card(f) for f in data["lots"]["features"]]
    uses = [(u["id"], u["name"], u["color"]) for u in data["uses"]]
    uses.append((0, _("Peruntukan lain"), enums.UNFILLED_COLOR))
    return _content(
        data,
        cards,
        [
            _mode("status", _("Ketersediaan"), _status_items(), cards),
            _mode("use", _("Peruntukan"), uses, cards),
        ],
    )


def _staff_content() -> dict:
    from kawasan.views import map_core

    data = map_core()
    cards = [_staff_card(f) for f in data["lots"]["features"]]
    # Satu warna per kelompok tahap: warna tahap terakhirnya, seperti di web.
    stages = {s["group"]: s["color"] for s in data["stages"]}
    stage_items = [(_("Belum diisi"), _("Belum diisi"), enums.UNFILLED_COLOR)]
    stage_items += [(group, group, color) for group, color in stages.items()]
    uses = [(u["id"], u["name"], u["color"]) for u in data["land_uses"]]
    uses.append((0, _("Belum diisi"), enums.UNFILLED_COLOR))
    return _content(
        data,
        cards,
        [
            _mode("stage", _("Tahap"), stage_items, cards),
            _mode("status", _("Ketersediaan"), _status_items(), cards),
            _mode("use", _("Peruntukan"), uses, cards),
        ],
    )


# --------------------------------------------------------------------------
# Halaman ringkas + peta berlapis (semua versi aplikasi)
# --------------------------------------------------------------------------


def _filtered(content, params) -> tuple[list[dict], dict]:
    """Lot sesuai saringan halaman, dan saringan yang benar-benar dipakai."""
    used = {}
    cards = content["cards"]
    text = params.get("q", "").strip()
    if text:
        used["q"] = text
        needle = text.casefold()
        cards = [
            c
            for c in cards
            if needle in f"{c['code']} {c['name']} {c['rows']}".casefold()
        ]
    for key, options in [
        *((mode["key"], mode["items"]) for mode in content["modes"]),
        ("zone", content["zones"]),
    ]:
        value = params.get(key, "")
        if value in {option["key"] for option in options}:
            used[key] = value
            cards = [c for c in cards if c[key] == value]
    return cards, used


def _points(shape) -> list:
    if shape and isinstance(shape[0], (int, float)):
        return [shape]
    return [point for part in shape for point in _points(part)]


def _view(cards) -> dict:
    """Titik tengah dan zoom yang memuat semua lot di layar ponsel."""
    points = [p for c in cards for p in _points(c["geometry"]["coordinates"])]
    if not points:
        return {
            "center": [settings.MAP_CENTER_LAT, settings.MAP_CENTER_LNG],
            "zoom": settings.MAP_DEFAULT_ZOOM,
        }
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    span = max(max(xs) - min(xs), max(ys) - min(ys), 0.004) * 1.3
    return {
        "center": [(min(ys) + max(ys)) / 2, (min(xs) + max(xs)) / 2],
        "zoom": max(8, min(17, math.floor(math.log2(360 * 360 / 256 / span)))),
    }


def _layer(content, cards, name) -> dict:
    kind, _sep, value = name.partition(":")
    if kind == "titik":
        colors = _colors(content["modes"][0]) if content["modes"] else {}
        key = content["modes"][0]["key"] if content["modes"] else "status"
        features = [
            _feature(
                {"type": "Point", "coordinates": c["center"]},
                c,
                colors.get(c[key], enums.UNFILLED_COLOR),
            )
            for c in cards
            if c["center"]
        ]
        return {"type": "FeatureCollection", "features": features}
    if kind == "garis":
        features = [f for o in content["outlines"] for f in o["features"]["features"]]
        return {"type": "FeatureCollection", "features": features}
    for mode in content["modes"]:
        if mode["key"] == kind:
            colors = _colors(mode)
            features = [
                _feature(c["geometry"], c, colors[value])
                for c in cards
                if c[kind] == value and value in colors
            ]
            return {"type": "FeatureCollection", "features": features}
    raise Http404


def _colors(mode) -> dict[str, str]:
    return {item["key"]: item["color"] for item in mode["items"]}


def _feature(geometry, card, color) -> dict:
    name = " ".join(filter(None, (card["code"], card["name"])))
    summary = [[_("Status"), card["badge"]["label"]], [_("Luas"), card["area"]]]
    return {
        "type": "Feature",
        "geometry": geometry,
        "properties": {
            "name": name,
            "title": name,
            "color": color,
            "rows": summary + card["rows"][:3],
        },
    }


def _map_config(base, content, cards, used, *, basemaps, overlays=(), layers=()):
    def url(name):
        return f"{base}?{urlencode({**used, 'isi': 'lapisan', 'lapis': name})}"

    main = content["modes"][0] if content["modes"] else None
    own = []
    if main:
        for item in main["items"]:
            count = sum(1 for c in cards if c[main["key"]] == item["key"])
            hue = STATUS_COLOR_NAMES.get(item["key"])
            label = f"{item['label']}, {hue}" if hue else item["label"]
            if count:
                own.append(
                    {
                        "name": f"{label} ({count})",
                        "url": url(f"{main['key']}:{item['key']}"),
                        "visible": True,
                    }
                )
    own += [
        {
            "name": _("Titik lot, ketuk untuk ringkasan"),
            "url": url("titik"),
            "visible": True,
        },
        {
            "name": _("Zona dan batas wilayah kerja"),
            "url": url("garis"),
            "visible": True,
        },
    ]
    return {
        **_view(cards),
        "basemaps": basemaps,
        "overlays": list(overlays),
        "layers": own + list(layers),
    }


def _options(options, value) -> list[dict]:
    return [{**option, "selected": option["key"] == value} for option in options]


def _basemaps() -> list[dict]:
    """Citra satelit lebih dulu: batas lot paling mudah dikenali di atasnya."""
    from asetlahan.admin_views import _basemaps as basemaps

    maps = basemaps()
    return sorted(maps, key=lambda item: "satelit" not in item["name"].lower())


def _screen_payload(content, *, title, multi, basemaps, layers=()) -> dict:
    total = sum(c["area_m2"] for c in content["cards"])
    return {
        "title": title,
        "subtitle": _summary(len(content["cards"]), total),
        "modes": content["modes"],
        "zones": content["zones"],
        "lots": content["cards"],
        "outlines": content["outlines"],
        "layers": list(layers),
        "basemaps": basemaps,
        "multi": multi,
    }


def _summary(count, area) -> str:
    return _("%(count)d lot, %(area)s") % {"count": count, "area": hektare(area)}


def _page(request, template, content, *, title, config, screen=None, extra=None):
    cards, used = _filtered(content, request.GET)
    mode = content["modes"][0] if content["modes"] else {"items": [], "label": ""}
    return render(
        request,
        template,
        {
            "title": title,
            "summary": _summary(len(cards), sum(c["area_m2"] for c in cards)),
            "mode": mode,
            "filters": [
                {
                    "name": m["key"],
                    "label": m["label"],
                    "options": _options(m["items"], used.get(m["key"])),
                }
                for m in content["modes"]
            ]
            + [
                {
                    "name": "zone",
                    "label": _("Zona"),
                    "options": _options(content["zones"], used.get("zone")),
                }
            ],
            "q": used.get("q", ""),
            "cards": cards[:LIST_LIMIT],
            "more": max(len(cards) - LIST_LIMIT, 0),
            "map_config": config(cards, used),
            "native_screen": screen,
            **(extra or {}),
        },
    )


def _find(content, code):
    return next((c for c in content["cards"] if c["code"] == code), None)


def _screen(base, focus) -> dict:
    return {"name": "kawasan-map", "data": f"{base}?isi=layar", "focus": focus}


def _may_request(user) -> bool:
    """LoI diajukan tamu atau akun pemohon; akun petugas ditolak formulirnya."""
    return not user.is_authenticated or getattr(user, "pemohon", None) is not None


def _for_staff(content, user) -> None:
    """Petugas yang membuka peta publik: tanpa tombol LoI yang pasti ditolak, dan
    langsung ke pengelolaan lot bila berhak."""
    manages = services.can_view(user)
    for card in content["cards"]:
        card["links"]["request"] = ""
        if manages:
            query = urlencode({"lot": card["code"], "kelola": 1})
            card["links"]["manage"] = f"{reverse('kawasan-map')}?{query}"


def public_page(request):
    """/portal/kawasan/peta/ di aplikasi."""
    base = reverse("kawasan-public-map")
    content = _public_content()
    may_request = _may_request(request.user)
    if not may_request:
        _for_staff(content, request.user)
    part = request.GET.get("isi")
    if part == "layar":
        return JsonResponse(
            _screen_payload(
                content,
                title=_("Peta kawasan"),
                multi={
                    "request": (
                        f"{reverse('portal:investment_request_create')}?lahan="
                        if may_request
                        else ""
                    ),
                    "kml": f"{reverse('kawasan-lots-kml')}?lahan=",
                    "max": MAX_PLOTS_PER_REQUEST,
                },
                basemaps=_basemaps(),
            )
        )
    if part == "lapisan":
        cards, _used = _filtered(content, request.GET)
        return JsonResponse(_layer(content, cards, request.GET.get("lapis", "")))
    lot = _find(content, request.GET.get("lot", ""))

    def config(cards, used):
        return _map_config(
            base, content, [lot] if lot else cards, used, basemaps=_basemaps()
        )

    return _page(
        request,
        "kawasan/native/peta.html",
        content,
        title=lot["code"] if lot else _("Peta kawasan"),
        config=config,
        screen=_screen(base, lot["code"] if lot else ""),
        extra={"lot": lot},
    )


def _staff_layers(user) -> list[dict]:
    from kawasan.views import _overlays_for

    return [
        {
            "name": f"{overlay.name} ({overlay.get_kind_display()})",
            "url": reverse("kawasan-overlay", args=[overlay.pk]),
            "visible": False,
        }
        for overlay in _overlays_for(user).order_by("kind", "name")
    ]


def staff_page(request):
    """/admin/kawasan/peta/ di aplikasi (hak akses diperiksa pemanggilnya)."""
    from asetlahan.admin_views import _overlays

    user = request.user
    base = reverse("kawasan-map")
    code = request.GET.get("lot", "")
    if code and request.GET.get("kelola"):
        return lot_page(request, code)
    content = _staff_content()
    part = request.GET.get("isi")
    if part == "layar":
        return JsonResponse(
            _screen_payload(
                content,
                title=_("Ruang kerja kawasan"),
                multi={
                    "request": "",
                    "kml": f"{reverse('kawasan-lots-kml')}?lahan=",
                },
                basemaps=_basemaps(),
                layers=_staff_layers(user),
            )
        )
    if part == "lapisan":
        cards, _used = _filtered(content, request.GET)
        return JsonResponse(_layer(content, cards, request.GET.get("lapis", "")))
    lot = _find(content, code)

    def config(cards, used):
        return _map_config(
            base,
            content,
            [lot] if lot else cards,
            used,
            basemaps=_basemaps(),
            overlays=_overlays(user),
            layers=_staff_layers(user),
        )

    return _page(
        request,
        "kawasan/native/ruang_kerja.html",
        content,
        title=lot["code"] if lot else _("Ruang kerja kawasan"),
        config=config,
        screen=_screen(base, lot["code"] if lot else ""),
        extra={"lot": lot},
    )


# --------------------------------------------------------------------------
# Mengelola satu lot (petugas)
# --------------------------------------------------------------------------


def manage_url(lot) -> str:
    query = urlencode({"lot": lot.code, "kelola": 1})
    return f"{reverse('kawasan-map')}?{query}"


def lot_page(request, code, *, edit_form=None, letter_form=None):
    """Rincian lot dan semua tindakannya sebagai formulir biasa."""
    from kawasan.forms import LetterForm, LotEditForm
    from kawasan.models import Stage
    from kawasan.views import _lot_detail, _lot_queryset

    user = request.user
    if not services.can_view(user):
        raise PermissionDenied
    lot = _lot_queryset().filter(plot__code=code).first()
    if lot is None:
        raise Http404
    detail = _lot_detail(lot, user)
    if detail["can_edit"] and edit_form is None:
        edit_form = LotEditForm(instance=lot)
    if detail["can_letter"] and letter_form is None:
        letter_form = LetterForm()
    tracks = [
        ("hpl", _("HPL"), enums.HPL_STEPS, lot.hpl_step),
        ("pl", _("PL otoritas kawasan"), enums.PL_STEPS, lot.pl_step),
        ("cc", _("Clean & Clear"), enums.CC_STEPS, lot.cc_step),
    ]
    return render(
        request,
        "kawasan/native/lot.html",
        {
            "title": lot.code,
            "lot": lot,
            "d": detail,
            "area": hektare(detail["area_m2"]),
            "rows": _rows(
                [
                    (_("Nama"), detail["name"]),
                    (_("Tahap"), detail["stage"] or _("Belum diisi")),
                    (_("Status di portal"), detail["status_label"]),
                    (_("Peruntukan"), detail["use"]),
                    (_("Wilayah"), detail["region"]),
                    (_("Zona"), detail["zone"]),
                    (_("Perusahaan"), detail["investor"]),
                    (_("PIC internal"), detail["pic_internal"]),
                    (_("PIC investor"), detail["pic_investor"]),
                    (_("Kontak"), detail["contact"]),
                    (_("Catatan internal"), detail["note"]),
                ]
            ),
            "stages": Stage.objects.all(),
            "tracks": [
                {
                    "key": key,
                    "label": label,
                    "current": steps[index],
                    "steps": [
                        {"value": n, "label": step, "selected": n == index}
                        for n, step in enumerate(steps)
                    ],
                }
                for key, label, steps, index in tracks
            ],
            "edit_form": edit_form,
            "letter_form": letter_form,
        },
    )
