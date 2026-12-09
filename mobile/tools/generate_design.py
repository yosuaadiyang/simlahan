#!/usr/bin/env python3
"""Buat aset desain aplikasi native dari sumber yang sama dengan web.

Sumber:
- warna: backend/utils/static/simlahan/tokens.css (blok sl-tokens);
- ikon garis: SVG 24x24 yang sama dengan pusat komando dan aplikasi utama;
- logo: backend/utils/static/simlahan/logo-mark.svg;
- pola persil: token --sl-parcels;
- huruf: Plus Jakarta Sans (mobile/design/fonts, OFL), versi yang sama dengan web;
- label ringkasan Pusat komando: mobile/contracts/summary-labels.json.

Keluaran (jangan disunting tangan):
- android/app/src/main/java/id/web/ptijs/simlahan/SlGenerated.kt
- android/app/src/main/res/font/plus_jakarta_sans_w*.ttf
- android/app/src/main/res/drawable/ic_launcher_foreground.xml + values/ic_launcher_background.xml
- ios/SimLahan/SlGenerated.swift
- ios/SimLahan/Fonts/PlusJakartaSans-W*.ttf

`--cek` hanya memeriksa bahwa keluaran Kotlin/Swift/ikon peluncur sudah sesuai sumber
(dipakai CI agar tampilan aplikasi tidak menyimpang dari web).
Huruf dibuat dengan fontTools (pip install fonttools) dan tidak ikut diperiksa.
"""
from __future__ import annotations

import argparse
import math
import re
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MOBILE = ROOT / "mobile"
TOKENS = ROOT / "backend/utils/static/simlahan/tokens.css"
LOGO = ROOT / "backend/utils/static/simlahan/logo-mark.svg"
ANDROID_PKG = MOBILE / "android/app/src/main/java/id/web/ptijs/simlahan"
ANDROID_RES = MOBILE / "android/app/src/main/res"
IOS_APP = MOBILE / "ios/SimLahan"
FONT_SOURCE = MOBILE / "design/fonts/PlusJakartaSans[wght].ttf"
SUMMARY_LABELS = MOBILE / "contracts/summary-labels.json"
FONT_WEIGHTS = [400, 500, 600, 650, 700, 750, 800]

# Ikon garis 24x24 (stroke 1.8, ujung dan sambungan bulat), sama dengan web:
# pusat komando (komando.html) dan bilah atas aplikasi utama (TopNavigation.tsx).
# Ikon tanpa padanan di web digambar dengan gaya yang sama.
ICONS = {
    # Pusat komando: bilah tab
    "map": '<path d="M9 4 3 6v14l6-2 6 2 6-2V4l-6 2-6-2z"/><path d="M9 4v14M15 6v14"/>',
    "clock": '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
    "clipboard": '<path d="M9 3.5h6v3H9z"/><path d="M15 5h3v15.5H6V5h3"/><path d="M9 11.5h6M9 15.5h4"/>',
    "users": '<circle cx="9" cy="8" r="3.2"/><path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6"/><path d="M16 5.2a3 3 0 0 1 0 5.6M18 14.4c1.8.8 3 2.6 3 4.6"/>',
    "task": '<rect x="4" y="4" width="16" height="16" rx="3"/><path d="m8.5 12 2.5 2.5 5-5"/>',
    "trend": '<path d="M4 19.5h16"/><path d="m5 15 4.5-4.5 3.5 3.5L19 7.5"/><path d="M15 7.5h4v4"/>',
    "chat": '<path d="M5 5h14a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1h-8l-5 4v-4H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1z"/>',
    "menu": '<path d="M4 7h16M4 12h16M4 17h16"/>',
    # Pusat komando: alat peta
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "minus": '<path d="M5 12h14"/>',
    "locate": '<circle cx="12" cy="12" r="6"/><path d="M12 2.5v4M12 17.5v4M2.5 12h4M17.5 12h4"/><circle cx="12" cy="12" r="1.6" fill="currentColor"/>',
    "layers": '<path d="m12 4 9 5-9 5-9-5z"/><path d="m3 14 9 5 9-5"/>',
    "search": '<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/>',
    "mic": '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21"/>',
    "print": '<path d="M7 9V4h10v5"/><rect x="4" y="9" width="16" height="7" rx="1.5"/><path d="M7 14h10v6H7z"/>',
    # Aplikasi utama: tombol pindah aplikasi
    "command": '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="2.5"/><path d="M12 1.5v4M12 18.5v4M1.5 12h4M18.5 12h4"/>',
    "admin": '<path d="M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M20 18h0"/><circle cx="16" cy="6" r="2"/><circle cx="10" cy="12" r="2"/><circle cx="18" cy="18" r="2"/>',
    "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
    "logout": '<path d="M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3M10 17l5-5-5-5M15 12H3"/>',
    "chevron_down": '<path d="m6 9 6 6 6-6"/>',
    # Gaya yang sama untuk kebutuhan aplikasi native
    "home": '<path d="M4 10.5 12 4l8 6.5V20H4z"/><path d="M9.5 20v-5.5h5V20"/>',
    "grid": '<rect x="4" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.5"/>',
    "pin": '<path d="M12 21s-6.5-5.8-6.5-11a6.5 6.5 0 0 1 13 0c0 5.2-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.4"/>',
    "user": '<circle cx="12" cy="8" r="3.6"/><path d="M5 20c0-3.9 3.1-7 7-7s7 3.1 7 7"/>',
    "back": '<path d="M19 12H5M11 6l-6 6 6 6"/>',
    "chevron_right": '<path d="m9 6 6 6-6 6"/>',
    "close": '<path d="M6 6l12 12M18 6 6 18"/>',
    "folder": '<path d="M3.5 7A1.5 1.5 0 0 1 5 5.5h4l2 2h8A1.5 1.5 0 0 1 20.5 9v8.5A1.5 1.5 0 0 1 19 19H5a1.5 1.5 0 0 1-1.5-1.5z"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5"/><circle cx="12" cy="7.8" r="1.1" fill="currentColor"/>',
    "external": '<path d="M14 4h6v6M20 4l-9 9"/><path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
    "paperclip": '<path d="m20 11.5-8.2 8.2a5 5 0 0 1-7.1-7.1l8.5-8.5a3.3 3.3 0 0 1 4.7 4.7l-8.5 8.5a1.7 1.7 0 0 1-2.4-2.4l7.8-7.8"/>',
    "camera": '<path d="M4 8a1.5 1.5 0 0 1 1.5-1.5h2.7L9.8 4.5h4.4l1.6 2h2.7A1.5 1.5 0 0 1 20 8v10a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 18z"/><circle cx="12" cy="12.8" r="3.6"/>',
    "check": '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
    "save": '<path d="M5 4h11l3 3v12a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1z"/><path d="M8 4v5h7V4M8 20v-6h8v6"/>',
    "download": '<path d="M12 4v11M7 10.5l5 5 5-5M5 20h14"/>',
    "trash": '<path d="M4.5 7h15M9.5 7V4.5h5V7M6.5 7l1 13h9l1-13"/><path d="M10 11v5.5M14 11v5.5"/>',
    "refresh": '<path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3"/><path d="M19.5 4.5v4.5H15"/>',
    "calendar": '<rect x="4" y="5.5" width="16" height="14.5" rx="2"/><path d="M4 10h16M8.5 3.5v4M15.5 3.5v4"/>',
    "send": '<path d="m4 12 16-8-6 16-2.5-6.5z"/><path d="m11.5 13.5 8.5-9.5"/>',
    "pen": '<path d="m15.5 4.5 4 4L9 19H5v-4z"/><path d="m13 7 4 4"/>',
    "sos": '<path d="M12 3.5 21 19.5H3z"/><path d="M12 10v4.5"/><circle cx="12" cy="17" r="1" fill="currentColor"/>',
    "image": '<rect x="4" y="5" width="16" height="14" rx="2"/><circle cx="9" cy="10" r="1.8"/><path d="m4.5 17 5-4.5 3.5 3 2.5-2 4 3.5"/>',
    "panorama": '<path d="M3.5 7.5c5.5 1.6 11.5 1.6 17 0v9c-5.5-1.6-11.5-1.6-17 0z"/><path d="M8 13.5l2.5-2.5 2 2 1.5-1.5 2.5 2.5"/>',
    "lock": '<rect x="5" y="10.5" width="14" height="9.5" rx="2"/><path d="M8 10.5V8a4 4 0 0 1 8 0v2.5"/>',
    "server": '<rect x="4" y="4.5" width="16" height="6" rx="1.5"/><rect x="4" y="13.5" width="16" height="6" rx="1.5"/><path d="M7.5 7.5h.01M7.5 16.5h.01"/>',
}

# Warna token yang dipakai aplikasi native (nama token tanpa awalan --sl-).
COLOR_TOKENS = [
    "brand-50", "brand-100", "brand-200", "brand-600", "brand-700", "brand-800", "brand-900",
    "accent-100", "accent-400", "accent-500", "accent-600",
    "gray-0", "gray-25", "gray-50", "gray-100", "gray-200", "gray-300", "gray-400", "gray-500",
    "gray-600", "gray-700", "gray-800", "gray-900", "gray-950",
    "success-50", "success-100", "success-600", "success-700",
    "warning-50", "warning-100", "warning-600", "warning-700",
    "danger-50", "danger-100", "danger-600", "danger-700",
    "info-50", "info-100", "info-600", "info-700",
    "bg", "surface", "surface-muted", "border", "border-strong", "text", "text-muted", "text-subtle",
    "primary", "primary-fill", "primary-hover", "primary-strong", "primary-soft", "primary-fg", "link",
    "chrome", "chrome-raised", "chrome-fg", "chrome-muted",
]
NUMBER_TOKENS = ["radius-xs", "radius-sm", "radius", "radius-lg", "radius-xl"]


def camel(name: str) -> str:
    parts = name.split("-")
    return parts[0] + "".join(p[:1].upper() + p[1:] for p in parts[1:])


def read_tokens() -> dict[str, str]:
    css = TOKENS.read_text(encoding="utf-8")
    block = css.split("/* sl-tokens:start */", 1)[1].split("/* sl-tokens:end */", 1)[0]
    return dict(re.findall(r"--sl-([a-z0-9-]+):\s*([^;]+);", block))


def hex_argb(value: str) -> str:
    value = value.strip()
    match = re.fullmatch(r"#([0-9a-fA-F]{6})", value)
    if not match:
        raise SystemExit(f"Token warna bukan heksadesimal 6 digit: {value}")
    return match.group(1).upper()


def rgba(value: str) -> tuple[int, int, int, float]:
    match = re.fullmatch(r"rgba\((\d+),\s*(\d+),\s*(\d+),\s*([0-9.]+)\)", value.strip())
    if not match:
        raise SystemExit(f"Token bukan rgba(): {value}")
    r, g, b, a = match.groups()
    return int(r), int(g), int(b), float(a)


# ----------------------------------------------------------------- Geometri SVG
def svg_to_paths(markup: str) -> list[dict]:
    """Ubah elemen SVG (path, circle, rect) menjadi perintah absolut M/L/C/Z."""
    from svgelements import SVG, Close, CubicBezier, Line, Move, Path as SvgPath, QuadraticBezier, Shape

    document = SVG.parse_svg_string if hasattr(SVG, "parse_svg_string") else None  # noqa: F841
    import io

    svg = SVG.parse(io.StringIO(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">{markup}</svg>'), reify=True)
    import re

    # Isian ditentukan dari atribut elemen itu sendiri; bawaan SVG (hitam) tidak dihitung.
    tags = re.findall(r"<(?:path|circle|rect|line|polyline|polygon|ellipse)\b[^>]*>", markup)
    fills = [bool(re.search(r'fill="(?!none")[^"]+"', tag)) for tag in tags]
    shapes = [element for element in svg.elements() if isinstance(element, Shape)]
    if len(shapes) != len(fills):
        raise SystemExit(f"Jumlah bentuk ikon tidak cocok: {markup}")
    result = []
    for element, filled in zip(shapes, fills):
        path = SvgPath(element)
        path.approximate_arcs_with_cubics()
        commands = []
        for segment in path:
            if isinstance(segment, Move):
                commands.append(("M", [segment.end]))
            elif isinstance(segment, Close):
                commands.append(("Z", []))
            elif isinstance(segment, Line):
                commands.append(("L", [segment.end]))
            elif isinstance(segment, QuadraticBezier):
                s, c, e = segment.start, segment.control, segment.end
                c1 = (s[0] + 2 / 3 * (c[0] - s[0]), s[1] + 2 / 3 * (c[1] - s[1]))
                c2 = (e[0] + 2 / 3 * (c[0] - e[0]), e[1] + 2 / 3 * (c[1] - e[1]))
                commands.append(("C", [c1, c2, e]))
            elif isinstance(segment, CubicBezier):
                commands.append(("C", [segment.control1, segment.control2, segment.end]))
            else:
                raise SystemExit(f"Segmen SVG tidak didukung: {segment!r}")
        result.append({"commands": commands, "fill": filled})
    return result


def num(value: float) -> str:
    rounded = round(float(value), 3)
    if rounded == int(rounded):
        return str(int(rounded))
    return f"{rounded:.3f}".rstrip("0").rstrip(".")


def path_string(commands) -> str:
    out = []
    for op, points in commands:
        out.append(op + " ".join(f"{num(p[0])},{num(p[1])}" for p in points))
    return " ".join(out)


def swift_path(commands, indent="        ") -> str:
    lines = []
    for op, points in commands:
        pt = [f"CGPoint(x: {num(p[0])}, y: {num(p[1])})" for p in points]
        if op == "M":
            lines.append(f"p.move(to: {pt[0]})")
        elif op == "L":
            lines.append(f"p.addLine(to: {pt[0]})")
        elif op == "C":
            lines.append(f"p.addCurve(to: {pt[2]}, control1: {pt[0]}, control2: {pt[1]})")
        elif op == "Z":
            lines.append("p.closeSubpath()")
    return "\n".join(indent + line for line in lines)


# ------------------------------------------------------- Logo dan pola persil
def logo_layers() -> list[dict]:
    """Lapisan logo-mark.svg (32x32): bentuk, isi, garis, tebal garis."""
    svg = LOGO.read_text(encoding="utf-8")
    layers = []
    for tag in re.findall(r"<(rect|path|circle)\b([^>]*)/>", svg):
        kind, attrs = tag
        values = dict(re.findall(r'([a-z-]+)="([^"]*)"', attrs))
        if kind == "rect":
            markup = f'<rect x="0" y="0" width="{values["width"]}" height="{values["height"]}" rx="{values.get("rx", "0")}"/>'
        elif kind == "path":
            markup = f'<path d="{values["d"]}"/>'
        else:
            markup = f'<circle cx="{values["cx"]}" cy="{values["cy"]}" r="{values["r"]}"/>'
        commands = svg_to_paths(markup)[0]["commands"]
        layers.append({
            "commands": commands,
            "fill": values.get("fill", "none"),
            "stroke": values.get("stroke"),
            "width": float(values.get("stroke-width", "0") or 0),
        })
    return layers


def parcel_layers(tokens: dict[str, str]) -> tuple[tuple[float, float], list[dict]]:
    """Gambar persil/kontur dari token --sl-parcels (viewBox 640x360)."""
    raw = tokens["parcels"]
    data = urllib.parse.unquote(re.search(r"url\(\"data:image/svg\+xml,(.*)\"\)", raw).group(1))
    view = [float(v) for v in re.search(r"viewBox='([^']+)'", data).group(1).split()]
    layers = []
    for group_attrs, body in re.findall(r"<g([^>]*)>(.*?)</g>", data):
        group = dict(re.findall(r"([a-z-]+)='([^']*)'", group_attrs))
        for kind, attrs in re.findall(r"<(path|circle)\b([^>]*)/>", body):
            values = {**group, **dict(re.findall(r"([a-z-]+)='([^']*)'", attrs))}
            if kind == "path":
                markup = f'<path d="{values["d"]}"/>'
            else:
                markup = f'<circle cx="{values["cx"]}" cy="{values["cy"]}" r="{values["r"]}"/>'
            commands = svg_to_paths(markup)[0]["commands"]
            dash = [float(v) for v in values["stroke-dasharray"].split()] if "stroke-dasharray" in values else []
            layers.append({
                "commands": commands,
                "fill": values.get("fill", "none"),
                "stroke": values.get("stroke"),
                "opacity": float(values.get("stroke-opacity", "1")),
                "width": float(values.get("stroke-width", "1")),
                "dash": dash,
            })
    return (view[2], view[3]), layers


def color_hex(value: str | None) -> str | None:
    if not value or value == "none":
        return None
    value = value.strip()
    if value in ("#fff", "#ffffff"):
        return "FFFFFF"
    if re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        return value[1:].upper()
    raise SystemExit(f"Warna tidak dikenal: {value}")


def neatline(tokens: dict[str, str]) -> tuple[float, str, str]:
    """Garis tepi peta: ukuran segmen dan dua warnanya, dari --sl-neatline."""
    match = re.search(r"#([0-9a-fA-F]{6}) 0 (\d+)px, #([0-9a-fA-F]{6}) \d+px (\d+)px", tokens["neatline"])
    light = re.search(r"#([0-9a-fA-F]{6}) 0 (\d+)px, #([0-9a-fA-F]{6})", tokens["neatline-on-light"])
    return float(match.group(2)), match.group(1).upper(), match.group(3).upper(), light.group(3).upper()


# --------------------------------------------------------------- Kotlin & Swift
HEADER = "Dibuat oleh mobile/tools/generate_design.py dari token dan ikon web. Jangan disunting tangan."


def summary_labels() -> tuple[list[str], dict[str, str]]:
    import json

    data = json.loads(SUMMARY_LABELS.read_text(encoding="utf-8"))
    return sorted(data["hidden"]), dict(sorted(data["labels"].items()))


def quoted(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def kotlin_source(tokens) -> str:
    lines = [f"// {HEADER}", "package id.web.ptijs.simlahan", "",
             "import androidx.compose.ui.graphics.Color", "", "object SlColor {"]
    for token in COLOR_TOKENS:
        lines.append(f"    val {camel(token)} = Color(0xFF{hex_argb(tokens[token])})")
    r, g, b, a = rgba(tokens["chrome-line"])
    lines.append(f"    val chromeLine = Color({r}, {g}, {b}, {round(a * 255)})")
    lines.append("}")
    lines.append("")
    lines.append("object SlSize {")
    for token in NUMBER_TOKENS:
        lines.append(f"    const val {camel(token)} = {float(tokens[token].replace('px', ''))}f")
    segment, first, second, on_light = neatline(tokens)
    lines.append(f"    const val neatlineSegment = {segment}f")
    lines.append("}")
    lines.append("")
    lines.append(f"val SlNeatlineColors = listOf(Color(0xFF{first}), Color(0xFF{second}))")
    lines.append(f"val SlNeatlineOnLightColors = listOf(Color(0xFF{first}), Color(0xFF{on_light}))")
    lines.append("")
    lines.append("/** Ikon garis 24x24: setiap bagian = data jalur + apakah diisi (titik pusat). */")
    lines.append("val SlIconPaths: Map<String, List<Pair<String, Boolean>>> = mapOf(")
    for name, markup in ICONS.items():
        parts = ", ".join(f'"{path_string(p["commands"])}" to {"true" if p["fill"] else "false"}' for p in svg_to_paths(markup))
        lines.append(f'    "{name}" to listOf({parts}),')
    lines.append(")")
    lines.append("")
    lines.append("/** Logo (32x32): jalur, warna isi, warna garis, tebal garis. */")
    lines.append("data class SlVectorLayer(val path: String, val fill: Long?, val stroke: Long?, val width: Float, val opacity: Float = 1f, val dash: List<Float> = emptyList())")
    lines.append("val SlLogoLayers = listOf(")
    for layer in logo_layers():
        fill, stroke = color_hex(layer["fill"]), color_hex(layer["stroke"])
        lines.append(f'    SlVectorLayer("{path_string(layer["commands"])}", {("0xFF" + fill) if fill else "null"}, {("0xFF" + stroke) if stroke else "null"}, {layer["width"]}f),')
    lines.append(")")
    (pw, ph), parcels = parcel_layers(tokens)
    lines.append("")
    lines.append(f"/** Pola persil dan kontur dari --sl-parcels (viewBox {num(pw)}x{num(ph)}). */")
    lines.append(f"const val SlParcelsWidth = {pw}f")
    lines.append(f"const val SlParcelsHeight = {ph}f")
    lines.append("val SlParcelLayers = listOf(")
    for layer in parcels:
        fill, stroke = color_hex(layer["fill"]), color_hex(layer["stroke"])
        dash = ", ".join(f"{d}f" for d in layer["dash"])
        lines.append(f'    SlVectorLayer("{path_string(layer["commands"])}", {("0xFF" + fill) if fill else "null"}, {("0xFF" + stroke) if stroke else "null"}, {layer["width"]}f, {layer["opacity"]}f, listOf({dash})),')
    lines.append(")")
    hidden, labels = summary_labels()
    lines.append("")
    lines.append("/** Ringkasan Pusat komando: kunci yang tidak ditampilkan dan label Indonesia (summary-labels.json). */")
    lines.append("val SlSummaryHidden = setOf(" + ", ".join(quoted(k) for k in hidden) + ")")
    lines.append("val SlSummaryLabels = mapOf(")
    for key, label in labels.items():
        lines.append(f"    {quoted(key)} to {quoted(label)},")
    lines.append(")")
    lines.append("")
    return "\n".join(lines)


def swift_color(value: str) -> str:
    v = hex_argb(value)
    r, g, b = int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16)
    return f"Color(red: {r}/255, green: {g}/255, blue: {b}/255)"


def swift_source(tokens) -> str:
    lines = [f"// {HEADER}", "import SwiftUI", "", "enum SlColor {"]
    for token in COLOR_TOKENS:
        lines.append(f"    static let {camel(token)} = {swift_color(tokens[token])}")
    r, g, b, a = rgba(tokens["chrome-line"])
    lines.append(f"    static let chromeLine = Color(red: {r}/255, green: {g}/255, blue: {b}/255, opacity: {a})")
    lines.append("}")
    lines.append("")
    lines.append("enum SlSize {")
    for token in NUMBER_TOKENS:
        lines.append(f"    static let {camel(token)}: CGFloat = {float(tokens[token].replace('px', ''))}")
    segment, first, second, on_light = neatline(tokens)
    lines.append(f"    static let neatlineSegment: CGFloat = {segment}")
    lines.append("}")
    lines.append("")
    to_color = lambda h: f"Color(red: {int(h[0:2], 16)}/255, green: {int(h[2:4], 16)}/255, blue: {int(h[4:6], 16)}/255)"
    lines.append(f"let slNeatlineColors: [Color] = [{to_color(first)}, {to_color(second)}]")
    lines.append(f"let slNeatlineOnLightColors: [Color] = [{to_color(first)}, {to_color(on_light)}]")
    lines.append("")
    lines.append("/// Ikon garis 24x24, sama dengan web. Bagian `filled` diisi (titik pusat).")
    lines.append("enum SlIconName: String, CaseIterable { " + "; ".join(f"case {camel(n.replace('_', '-'))} = \"{n}\"" for n in ICONS) + " }")
    lines.append("")
    lines.append("extension SlIconName {")
    lines.append("    /// Bagian ikon dalam koordinat 24x24: (jalur, diisi).")
    lines.append("    var parts: [(Path, Bool)] {")
    lines.append("        switch self {")
    for name, markup in ICONS.items():
        lines.append(f"        case .{camel(name.replace('_', '-'))}:")
        lines.append("            return [")
        for part in svg_to_paths(markup):
            lines.append("                (Path { p in")
            lines.append(swift_path(part["commands"], indent="                    "))
            lines.append(f"                }}, {'true' if part['fill'] else 'false'}),")
        lines.append("            ]")
    lines.append("        }")
    lines.append("    }")
    lines.append("}")
    lines.append("")
    lines.append("struct SlVectorLayer { let path: Path; let fill: Color?; let stroke: Color?; let width: CGFloat; var opacity: Double = 1; var dash: [CGFloat] = [] }")
    lines.append("")
    lines.append("/// Logo (32x32) dari logo-mark.svg.")
    lines.append("let slLogoLayers: [SlVectorLayer] = [")
    for layer in logo_layers():
        fill, stroke = color_hex(layer["fill"]), color_hex(layer["stroke"])
        lines.append("    SlVectorLayer(path: Path { p in")
        lines.append(swift_path(layer["commands"], indent="        "))
        lines.append(f"    }}, fill: {to_color(fill) if fill else 'nil'}, stroke: {to_color(stroke) if stroke else 'nil'}, width: {layer['width']}),")
    lines.append("]")
    (pw, ph), parcels = parcel_layers(tokens)
    lines.append("")
    lines.append(f"/// Pola persil dan kontur dari --sl-parcels (viewBox {num(pw)}x{num(ph)}).")
    lines.append(f"let slParcelsSize = CGSize(width: {num(pw)}, height: {num(ph)})")
    lines.append("let slParcelLayers: [SlVectorLayer] = [")
    for layer in parcels:
        fill, stroke = color_hex(layer["fill"]), color_hex(layer["stroke"])
        dash = ", ".join(num(d) for d in layer["dash"])
        lines.append("    SlVectorLayer(path: Path { p in")
        lines.append(swift_path(layer["commands"], indent="        "))
        lines.append(f"    }}, fill: {to_color(fill) if fill else 'nil'}, stroke: {to_color(stroke) if stroke else 'nil'}, width: {layer['width']}, opacity: {layer['opacity']}, dash: [{dash}]),")
    lines.append("]")
    hidden, labels = summary_labels()
    lines.append("")
    lines.append("/// Ringkasan Pusat komando: kunci yang tidak ditampilkan dan label Indonesia (summary-labels.json).")
    lines.append("let slSummaryHidden: Set<String> = [" + ", ".join(quoted(k) for k in hidden) + "]")
    lines.append("let slSummaryLabels: [String: String] = [")
    for key, label in labels.items():
        lines.append(f"    {quoted(key)}: {quoted(label)},")
    lines.append("]")
    lines.append("")
    return "\n".join(lines)


def launcher_foreground() -> str:
    """Ikon peluncur adaptif Android: logo tanpa latar, di zona aman 66dp."""
    # Logo 32x32 -> zona aman 108dp (pusat 54, lebar 66 -> skala 66/32 ... dikecilkan sedikit agar sudut tidak terpotong).
    scale = 60 / 32
    offset = (108 - 32 * scale) / 2
    lines = ['<?xml version="1.0" encoding="utf-8"?>',
             f"<!-- {HEADER} Sama dengan logo-mark.svg web. -->",
             '<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="108dp" android:height="108dp" android:viewportWidth="108" android:viewportHeight="108">',
             f'    <group android:translateX="{num(offset)}" android:translateY="{num(offset)}" android:scaleX="{num(scale)}" android:scaleY="{num(scale)}">']
    for index, layer in enumerate(logo_layers()):
        if index == 0:
            continue  # latar biru = ic_launcher_background
        attrs = [f'android:pathData="{path_string(layer["commands"])}"']
        fill, stroke = color_hex(layer["fill"]), color_hex(layer["stroke"])
        attrs.append(f'android:fillColor="#{fill}"' if fill else 'android:fillColor="#00000000"')
        if stroke:
            attrs += [f'android:strokeColor="#{stroke}"', f'android:strokeWidth="{num(layer["width"])}"',
                      'android:strokeLineCap="round"', 'android:strokeLineJoin="round"']
        lines.append("        <path " + " ".join(attrs) + " />")
    lines += ["    </group>", "</vector>", ""]
    return "\n".join(lines)


def launcher_background() -> str:
    background = color_hex(logo_layers()[0]["fill"])
    return ('<?xml version="1.0" encoding="utf-8"?>\n<resources>\n'
            f'    <color name="ic_launcher_background">#{background}</color>\n</resources>\n')


def outputs() -> dict[Path, str]:
    tokens = read_tokens()
    return {
        ANDROID_PKG / "SlGenerated.kt": kotlin_source(tokens),
        IOS_APP / "SlGenerated.swift": swift_source(tokens),
        ANDROID_RES / "drawable/ic_launcher_foreground.xml": launcher_foreground(),
        ANDROID_RES / "values/ic_launcher_background.xml": launcher_background(),
    }


def build_fonts() -> None:
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer

    names = {400: "Regular", 500: "Medium", 600: "SemiBold", 650: "SemiBold650", 700: "Bold", 750: "Bold750", 800: "ExtraBold"}
    (IOS_APP / "Fonts").mkdir(exist_ok=True)
    (ANDROID_RES / "font").mkdir(exist_ok=True)
    for weight in FONT_WEIGHTS:
        font = TTFont(FONT_SOURCE)
        static = instancer.instantiateVariableFont(font, {"wght": weight})
        name = static["name"]
        style = names[weight]
        family = "Plus Jakarta Sans SL"
        postscript = f"PlusJakartaSansSL-W{weight}"
        for record_id, value in [(1, family), (2, "Regular"), (4, f"{family} W{weight}"), (6, postscript),
                                 (16, family), (17, style), (3, f"{postscript};SimLahan")]:
            name.setName(value, record_id, 3, 1, 0x409)
            name.setName(value, record_id, 1, 0, 0)
        static["OS/2"].usWeightClass = weight
        static.save(IOS_APP / "Fonts" / f"PlusJakartaSans-W{weight}.ttf")
        static.save(ANDROID_RES / "font" / f"plus_jakarta_sans_w{weight}.ttf")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cek", action="store_true", help="hanya periksa keluaran")
    parser.add_argument("--huruf", action="store_true", help="buat ulang berkas huruf statis")
    args = parser.parse_args()
    stale = []
    for path, content in outputs().items():
        if args.cek:
            if not path.exists() or path.read_text(encoding="utf-8") != content:
                stale.append(path.relative_to(ROOT))
        else:
            path.write_text(content, encoding="utf-8")
    if args.huruf:
        build_fonts()
    if stale:
        print("Aset desain native belum sesuai web. Jalankan: python3 mobile/tools/generate_design.py", file=sys.stderr)
        for path in stale:
            print(f"  {path}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
