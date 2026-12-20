#!/usr/bin/env python3
"""Buat gambar Bab 19 (aplikasi HP) dari screenshot store Android.

Sumber: mobile/store/screenshots/android-phone/*.png (UI asli dengan data
contoh fiktif, 1080 x 1920). Script ini menggambar kotak merah bernomor dengan
gaya yang sama seperti ambil-gambar.js, memperkecil ke lebar 540 px, lalu
menyimpan ke gambar/aplikasi-hp/. Jalankan lagi setelah screenshot store
diperbarui, lalu periksa apakah kotak masih tepat di atas tombolnya.

    python3 gambar-aplikasi-hp.py      # butuh Pillow; pngquant opsional
"""

import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "mobile/store/screenshots/android-phone"
OUT = Path(__file__).resolve().parent.parent / "gambar/aplikasi-hp"
RED = (225, 29, 72)
FONT_FILES = (
    "/usr/share/fonts/opentype/inter/Inter-Bold.otf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
)

# Koordinat kotak (x1, y1, x2, y2) pada gambar asli 1080 x 1920.
SHOTS = {
    "pemberitahuan": (
        "01-beranda.png",
        [
            ((180, 880, 900, 1610), "1"),
            ((195, 1665, 500, 1790), "2"),
            ((530, 1665, 900, 1790), "3"),
        ],
    ),
    "aset-lahan": (
        "02-aset-lahan.png",
        [
            ((0, 270, 1080, 360), "1"),
            ((45, 585, 1035, 700), "2"),
            ((45, 875, 1035, 1085), "3"),
            ((890, 1510, 1040, 1660), "4"),
            ((945, 130, 1060, 245), "5"),
        ],
    ),
    "detail-aset": (
        "03-detail-aset.png",
        [
            ((45, 595, 1035, 1230), "1"),
            ((45, 1270, 1035, 1665), "2"),
        ],
    ),
    "pusat-komando": (
        "04-pusat-komando.png",
        [
            ((45, 695, 1035, 1005), "1"),
            ((45, 1040, 1035, 1160), "2"),
            ((45, 1290, 1035, 1415), "3"),
            ((45, 1440, 1035, 1565), "4"),
            ((0, 1705, 1080, 1845), "5"),
        ],
    ),
    "laporan-kegiatan": (
        "05-laporan-kegiatan.png",
        [
            ((45, 585, 1035, 700), "1"),
            ((45, 875, 1035, 1145), "2"),
        ],
    ),
    "peta": (
        "06-peta-bidang.png",
        [
            ((60, 415, 330, 490), "1"),
            ((350, 415, 610, 490), "2"),
            ((45, 1730, 200, 1800), "3"),
        ],
    ),
    "grafik-wilayah": (
        "07-grafik-wilayah.png",
        [
            ((45, 520, 1035, 1150), "1"),
            ((45, 1180, 1035, 1500), "2"),
        ],
    ),
    "permohonan": (
        "08-portal-pemohon.png",
        [
            ((45, 585, 1035, 700), "1"),
            ((45, 875, 1035, 1040), "2"),
            ((890, 1510, 1040, 1660), "3"),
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
    badge = font(40)
    for (x1, y1, x2, y2), label in marks:
        draw.rounded_rectangle((x1, y1, x2, y2), radius=22, outline=RED, width=9)
        r = 34
        cx, cy = min(max(x2 - 8, r + 4), image.width - r - 4), max(y1 + 6, r + 4)
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=RED)
        draw.text((cx, cy + 1), label, fill="white", font=badge, anchor="mm")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (source, marks) in SHOTS.items():
        image = Image.open(SRC / source).convert("RGB")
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
