#!/usr/bin/env python3
"""Buat gambar Bab 19 (aplikasi HP) dari tangkapan layar aplikasi Android.

Sumber (UI asli dengan data contoh fiktif, 1080 x 1920):
- STORE: mobile/store/screenshots/android-phone/*.png, sama dengan gambar toko;
- LAIN: sumber-aplikasi-hp/*.png, layar yang tidak ada di toko.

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
LAIN = Path(__file__).resolve().parent / "sumber-aplikasi-hp"
OUT = Path(__file__).resolve().parent.parent / "gambar/aplikasi-hp"
RED = (225, 29, 72)
FONT_FILES = (
    "/usr/share/fonts/opentype/inter/Inter-Bold.otf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
)

# Koordinat kotak (x1, y1, x2, y2) pada gambar asli 1080 x 1920; nomor urut dari 1.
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
        STORE / "01-beranda.png",
        [
            (4, 508, 1076, 634),
            (42, 1024, 1038, 1170),
            (42, 1223, 1038, 1412),
            (950, 140, 1062, 248),
            (4, 1660, 1076, 1840),
        ],
    ),
    "aset-lahan": (
        STORE / "05-aset-lahan.png",
        [
            (42, 663, 1038, 809),
            (42, 927, 1038, 1158),
            (717, 1458, 1038, 1606),
            (28, 146, 122, 240),
        ],
    ),
    "detail-aset": (
        LAIN / "detail-aset.png",
        [
            (42, 642, 1038, 1420),
            (28, 1442, 1052, 1846),
            (766, 146, 934, 242),
            (962, 146, 1052, 242),
            (28, 146, 122, 242),
        ],
    ),
    "pusat-komando": (
        STORE / "04-pusat-komando.png",
        [
            (42, 780, 1038, 1033),
            (42, 1281, 1038, 1450),
            (42, 1466, 1038, 1612),
            (4, 1660, 1076, 1840),
        ],
    ),
    "laporan-kegiatan": (
        LAIN / "laporan-kegiatan.png",
        [
            (42, 452, 1038, 602),
            (42, 1688, 1038, 1828),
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
        STORE / "07-grafik-wilayah.png",
        [
            (42, 445, 1038, 1132),
            (60, 1160, 1038, 1280),
            (60, 1295, 1038, 1550),
        ],
    ),
    "permohonan": (
        STORE / "08-portal-pemohon.png",
        [
            (42, 663, 1038, 809),
            (42, 927, 1038, 1113),
            (717, 1458, 1038, 1606),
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
            (28, 430, 1052, 552),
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
    badge = font(40)
    for number, (x1, y1, x2, y2) in enumerate(marks, 1):
        draw.rounded_rectangle((x1, y1, x2, y2), radius=22, outline=RED, width=9)
        r = 34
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
