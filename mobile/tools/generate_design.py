#!/usr/bin/env python3
"""Buat ikon dan logo aplikasi native dari sumber yang sama dengan web.

Sumber:
- ikon garis: SVG 24x24 yang sama dengan pusat komando dan aplikasi utama;
- logo: backend/utils/static/simlahan/logo-mark.svg.

Keluaran (jangan disunting tangan):
- android/app/src/main/java/id/web/ptijs/simlahan/SlGenerated.kt (ikon garis dan logo)
- android/app/src/main/res/drawable/ic_launcher_foreground.xml + values/ic_launcher_background.xml
- ios/SimLahan/SlGenerated.swift (logo; ikon di iOS memakai SF Symbols)

Warna ditulis tangan di SlTheme.kt / SlTheme.swift: warna sistem yang ikut mode terang/gelap, dengan
biru dan kuning merek. Huruf memakai huruf sistem (SF Pro / Roboto), bukan huruf web.

`--cek` hanya memeriksa bahwa keluaran Kotlin/Swift/ikon peluncur sudah sesuai sumber
(dipakai CI agar aset aplikasi tidak menyimpang dari web).
"""
from __future__ import annotations

import argparse
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MOBILE = ROOT / "mobile"
LOGO = ROOT / "backend/utils/static/simlahan/logo-mark.svg"
ANDROID_PKG = MOBILE / "android/app/src/main/java/id/web/ptijs/simlahan"
ANDROID_RES = MOBILE / "android/app/src/main/res"
IOS_APP = MOBILE / "ios/SimLahan"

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


def color_hex(value: str | None) -> str | None:
    if not value or value == "none":
        return None
    value = value.strip()
    if value in ("#fff", "#ffffff"):
        return "FFFFFF"
    if re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        return value[1:].upper()
    raise SystemExit(f"Warna tidak dikenal: {value}")


HEADER = "Dibuat oleh mobile/tools/generate_design.py dari ikon dan logo web. Jangan disunting tangan."


def kotlin_source() -> str:
    lines = [f"// {HEADER}", "package id.web.ptijs.simlahan", "",
             ""]
    lines.append("/** Ikon garis 24x24: setiap bagian = data jalur + apakah diisi (titik pusat). */")
    lines.append("val SlIconPaths: Map<String, List<Pair<String, Boolean>>> = mapOf(")
    for name, markup in ICONS.items():
        parts = ", ".join(f'"{path_string(p["commands"])}" to {"true" if p["fill"] else "false"}' for p in svg_to_paths(markup))
        lines.append(f'    "{name}" to listOf({parts}),')
    lines.append(")")
    lines.append("")
    lines.append("/** Logo (32x32): jalur, warna isi, warna garis, tebal garis. */")
    lines.append("data class SlVectorLayer(val path: String, val fill: Long?, val stroke: Long?, val width: Float)")
    lines.append("val SlLogoLayers = listOf(")
    for layer in logo_layers():
        fill, stroke = color_hex(layer["fill"]), color_hex(layer["stroke"])
        lines.append(f'    SlVectorLayer("{path_string(layer["commands"])}", {("0xFF" + fill) if fill else "null"}, {("0xFF" + stroke) if stroke else "null"}, {layer["width"]}f),')
    lines.append(")")
    lines.append("")
    return "\n".join(lines)


def swift_source() -> str:
    lines = [f"// {HEADER}", "import SwiftUI", ""]
    to_color = lambda h: f"Color(red: {int(h[0:2], 16)}/255, green: {int(h[2:4], 16)}/255, blue: {int(h[4:6], 16)}/255)"
    lines.append("struct SlVectorLayer { let path: Path; let fill: Color?; let stroke: Color?; let width: CGFloat }")
    lines.append("")
    lines.append("/// Logo (32x32) dari logo-mark.svg.")
    lines.append("let slLogoLayers: [SlVectorLayer] = [")
    for layer in logo_layers():
        fill, stroke = color_hex(layer["fill"]), color_hex(layer["stroke"])
        lines.append("    SlVectorLayer(path: Path { p in")
        lines.append(swift_path(layer["commands"], indent="        "))
        lines.append(f"    }}, fill: {to_color(fill) if fill else 'nil'}, stroke: {to_color(stroke) if stroke else 'nil'}, width: {layer['width']}),")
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
    return {
        ANDROID_PKG / "SlGenerated.kt": kotlin_source(),
        IOS_APP / "SlGenerated.swift": swift_source(),
        ANDROID_RES / "drawable/ic_launcher_foreground.xml": launcher_foreground(),
        ANDROID_RES / "values/ic_launcher_background.xml": launcher_background(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cek", action="store_true", help="hanya periksa keluaran")
    args = parser.parse_args()
    stale = []
    for path, content in outputs().items():
        if args.cek:
            if not path.exists() or path.read_text(encoding="utf-8") != content:
                stale.append(path.relative_to(ROOT))
        else:
            path.write_text(content, encoding="utf-8")
    if stale:
        print("Aset desain native belum sesuai web. Jalankan: python3 mobile/tools/generate_design.py", file=sys.stderr)
        for path in stale:
            print(f"  {path}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
