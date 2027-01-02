#!/usr/bin/env python3
"""Buat gambar Bab 19 (aplikasi HP) dari tangkapan layar aplikasi Android.

Sumber (UI asli dengan data contoh fiktif):
- LAYAR: mobile/android/app/build/sl-screens/*.png, dibuat oleh NativeScreenshotTest:
      cd mobile/android && ./gradlew :app:testDebugUnitTest --tests '*NativeScreenshotTest*'
- STORE: mobile/store/screenshots/android-phone/*.png, sama dengan gambar toko
  (dipakai untuk layar peta, karena gambar dari tes tidak memuat peta dasar);
- LAIN: sumber-aplikasi-hp/*.png, dialog yang menutupi layar lain.

Script ini menggambar kotak merah bernomor dengan gaya yang sama seperti
ambil-gambar.js, memperkecil ke lebar 540 px, lalu menyimpan ke
gambar/aplikasi-hp/. Jalankan lagi setelah gambar sumber diperbarui, lalu
periksa apakah kotak masih tepat di atas tombolnya.

    python3 gambar-aplikasi-hp.py      # butuh Pillow; pngquant opsional
"""

import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[3]
STORE = ROOT / "mobile/store/screenshots/android-phone"
LAYAR = ROOT / "mobile/android/app/build/sl-screens"
LAIN = Path(__file__).resolve().parent / "sumber-aplikasi-hp"
OUT = Path(__file__).resolve().parent.parent / "gambar/aplikasi-hp"
RED = (225, 29, 72)
FONT_FILES = (
    "/usr/share/fonts/opentype/inter/Inter-Bold.otf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
)

# Koordinat kotak (x1, y1, x2, y2) pada gambar asli: lebar 786 untuk LAYAR dan
# 1080 untuk STORE dan LAIN; nomor urut dari 1.
SHOTS = {
    "pemberitahuan": (
        LAIN / "pemberitahuan.png",
        [
            (165, 885, 915, 1605),
            (270, 1682, 565, 1778),
            (605, 1682, 885, 1778),
        ],
    ),
    "beranda": (
        LAYAR / "03-beranda.png",
        [
            (4, 128, 782, 224),
            (32, 364, 754, 592),
            (236, 1398, 550, 1468),
            (4, 1546, 782, 1700),
        ],
    ),
    "aset-lahan": (
        LAYAR / "06-daftar.png",
        [
            (32, 254, 754, 366),
            (32, 392, 754, 466),
            (694, 28, 764, 98),
            (32, 819, 754, 1036),
            (506, 1400, 754, 1512),
            (22, 28, 92, 98),
        ],
    ),
    "detail-aset": (
        LAYAR / "07-rincian.png",
        [
            (32, 502, 754, 590),
            (32, 647, 754, 1101),
            (598, 28, 668, 98),
            (696, 28, 766, 98),
        ],
    ),
    "formulir-aset": (
        LAYAR / "08-formulir.png",
        [
            (32, 866, 754, 1006),
            (638, 32, 774, 96),
            (22, 28, 92, 98),
        ],
    ),
    "lapangan": (
        LAYAR / "09-lapangan.png",
        [
            (32, 250, 754, 442),
            (32, 468, 754, 640),
            (32, 648, 754, 828),
            (32, 850, 754, 956),
            (600, 28, 766, 98),
            (32, 1076, 754, 1534),
        ],
    ),
    "laporan-kegiatan": (
        LAYAR / "15-laporan.png",
        [
            (32, 292, 754, 406),
            (32, 1574, 754, 1680),
        ],
    ),
    "peta": (
        STORE / "06-peta-bidang.png",
        [
            (785, 1688, 890, 1792),
            (905, 1685, 1022, 1796),
            (28, 146, 122, 240),
        ],
    ),
    "grafik-wilayah": (
        LAYAR / "45-wilayah-grafik.png",
        [
            (50, 740, 734, 1146),
            (50, 634, 690, 734),
            (32, 1304, 754, 1512),
        ],
    ),
    "permohonan": (
        LAYAR / "13-permohonan.png",
        [
            (30, 418, 134, 478),
            (26, 666, 268, 770),
        ],
    ),
    "peta-kawasan": (
        STORE / "02-peta-kawasan.png",
        [
            (146, 112, 923, 273),
            (28, 438, 1066, 532),
            (950, 140, 1062, 248),
            (52, 1508, 1030, 1638),
            (805, 1684, 1012, 1832),
        ],
    ),
    "loi-langkah": (
        STORE / "03-loi-langkah.png",
        [
            (28, 417, 1052, 538),
            (42, 1688, 1038, 1828),
        ],
    ),
}


def font(size):
    for path in FONT_FILES:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def draw_marks(image, marks):
    draw = ImageDraw.Draw(image)
    scale = image.width / 1080
    badge = font(round(40 * scale))
    for number, (x1, y1, x2, y2) in enumerate(marks, 1):
        draw.rounded_rectangle((x1, y1, x2, y2), radius=round(22 * scale), outline=RED, width=round(9 * scale))
        r = round(34 * scale)
        cx, cy = min(max(x2 - 8, r + 4), image.width - r - 4), max(y1 + 6, r + 4)
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=RED)
        draw.text((cx, cy + 1), str(number), fill="white", font=badge, anchor="mm")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (source, marks) in SHOTS.items():
        image = Image.open(source).convert("RGB")
        draw_marks(image, marks)
        image = image.resize((540, round(image.height * 540 / image.width)), Image.LANCZOS)
        target = OUT / f"{name}.png"
        image.save(target)
        if shutil.which("pngquant"):
            subprocess.run(
                ["pngquant", "--force", "--skip-if-larger", "--strip", "--quality", "70-95", "--ext", ".png", str(target)],
                check=False,
            )
        print("ok", target.relative_to(ROOT))


if __name__ == "__main__":
    main()
