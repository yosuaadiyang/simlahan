"""Data bawaan Kerja Sama Kawasan: tahap, peruntukan, direktorat, alur.

Dipakai migrasi 0002 dan perintah ``kawasan_bawaan``. Nilai intensitas ruang
bersifat indikatif dan dapat diubah di admin sesuai RDTR/ketentuan kawasan.
"""

STAGE_GROUPS = {
    "available": ("Tersedia", "#C4D0DA"),
    "early": ("Minat & penjajakan", "#F2C230"),
    "evaluation": ("Evaluasi & booking", "#F0873A"),
    "agreement": ("Kesepakatan & otoritas", "#DE4E57"),
    "contract": ("Perjanjian pengelolaan", "#3A78D6"),
    "operation": ("Implementasi", "#1E9E6A"),
}

STAGES = [
    (0, "Tersedia", "Lot terbuka untuk pengajuan LoI.", "available"),
    (1, "LoI", "Letter of Intent diterima dari calon investor.", "early"),
    (2, "NDA", "Perjanjian kerahasiaan ditandatangani.", "early"),
    (3, "Business Proposal", "Proposal bisnis disampaikan investor.", "early"),
    (
        4,
        "Evaluasi Awal Kawasan",
        "Evaluasi tata ruang, lingkungan, sosial (ESG) dan teknis.",
        "evaluation",
    ),
    (5, "Jawaban Pengelola", "Tanggapan resmi pengelola kawasan.", "evaluation"),
    (6, "Booking Fee", "Pembayaran tanda jadi pemesanan lahan.", "evaluation"),
    (
        7,
        "Pengelolaan Data Kawasan",
        "Pengukuran, pemetaan detail, dan kelengkapan data lahan.",
        "evaluation",
    ),
    (
        8,
        "Kesepakatan Para Pihak",
        "PKS / HoA / MoU antara investor dan pengelola.",
        "agreement",
    ),
    (9, "Surat ke Otoritas Kawasan", "Permohonan ke otoritas kawasan.", "agreement"),
    (10, "Audiensi Otoritas Kawasan", "Paparan dan audiensi.", "agreement"),
    (
        11,
        "Perjanjian Pengelolaan Kawasan",
        "Perjanjian pengelolaan/pemanfaatan lahan ditandatangani.",
        "contract",
    ),
    (12, "Implementasi & Operasional", "Pembangunan dan operasional.", "operation"),
]

# Tarif IPL awal yang tampil di simulasi publik (indikatif, bisa diubah petugas
# per peruntukan maupun per lot).
IPL_RATE = 9000

# nama, warna, KDB %, KLB, KDH %, maks lantai, tinggi/lantai m, GSB m,
# lebar & panjang massa 3D, tarif IPL Rp/m²/th, dapat LoI
LAND_USES = [
    ("Industri", "#8E5CC8", 60, 1.8, 10, 4, 6, 10, 80, 50, IPL_RATE, True),
    ("Komersial", "#E5742A", 60, 3.0, 10, 8, 4, 6, 40, 30, IPL_RATE, True),
    ("Pariwisata", "#1FA3A3", 40, 1.2, 30, 4, 4, 10, 40, 25, IPL_RATE, True),
    ("Permukiman", "#E8B21C", 50, 1.5, 20, 3, 4, 5, 15, 12, IPL_RATE, True),
    ("Pelabuhan & Logistik", "#3A78D6", 60, 1.2, 10, 3, 8, 10, 100, 60, IPL_RATE, True),
    ("Energi (PLTS)", "#F2C230", 70, 0.7, 10, 1, 4, 10, 120, 80, IPL_RATE, True),
    ("Campuran", "#C2557A", 60, 3.5, 15, 10, 4, 6, 35, 30, IPL_RATE, True),
    ("Fasilitas Umum", "#6E7781", 40, 1.2, 30, 4, 4, 6, 30, 20, 0, False),
    ("Agrikultur", "#56A04A", 10, 0.1, 70, 1, 4, 10, 30, 15, IPL_RATE, True),
    ("RTH / Konservasi", "#2E7D32", 0, 0, 90, 1, 4, 0, 10, 10, 0, False),
]

DIRECTORATES = [
    (1, "Direktorat Bisnis & Investasi", "DBI"),
    (2, "Direktorat Perencanaan & Teknik", "DPT"),
    (3, "Direktorat Hukum", "DH"),
    (4, "Direksi", "DIR"),
]

ROUTE_STEPS = [
    (
        1,
        "Verifikasi berkas LoI",
        "DBI",
        "Periksa kelengkapan LoI, profil, dan peta area.",
        3,
    ),
    (
        2,
        "Evaluasi teknis & tata ruang",
        "DPT",
        "Cek kesesuaian peruntukan, KDB/KLB, kawasan hutan, dan status lahan.",
        7,
    ),
    (3, "Kajian hukum & NDA", "DH", "Siapkan NDA dan telaah legalitas investor.", 7),
    (
        4,
        "Evaluasi bisnis & ESG",
        "DBI",
        "Nilai proposal bisnis, dampak lingkungan, sosial, dan tata kelola.",
        10,
    ),
    (5, "Keputusan direksi", "DIR", "Putuskan lanjut/tolak dan arahan berikutnya.", 5),
    (
        6,
        "Tindak lanjut kerja sama",
        "DBI",
        "Sampaikan jawaban ke investor dan atur booking fee / kesepakatan.",
        7,
    ),
]


def install(apps, *, reset: bool = False) -> dict:  # noqa: C901
    """Pasang data bawaan; tidak menimpa ubahan petugas kecuali ``reset``."""
    from decimal import Decimal

    Stage = apps.get_model("kawasan", "Stage")
    LandUse = apps.get_model("kawasan", "LandUse")
    Directorate = apps.get_model("kawasan", "Directorate")
    RouteStep = apps.get_model("kawasan", "RouteStep")
    Settings = apps.get_model("kawasan", "KawasanSettings")
    counts = {"stages": 0, "land_uses": 0, "directorates": 0, "steps": 0}
    for order, name, description, group in STAGES:
        group_name, color = STAGE_GROUPS[group]
        values = {
            "name": name,
            "description": description,
            "group_name": group_name,
            "color": color,
        }
        stage, created = Stage.objects.get_or_create(order=order, defaults=values)
        if reset and not created:
            for key, value in values.items():
                setattr(stage, key, value)
            stage.save()
        counts["stages"] += int(created)
    for index, row in enumerate(LAND_USES):
        name, color, kdb, klb, kdh, floors, height, gsb, width, depth, ipl, loi = row
        values = {
            "color": color,
            "kdb": Decimal(str(kdb)),
            "klb": Decimal(str(klb)),
            "kdh": Decimal(str(kdh)),
            "max_floors": floors,
            "floor_height_m": Decimal(str(height)),
            "gsb_m": Decimal(str(gsb)),
            "building_width_m": width,
            "building_depth_m": depth,
            "ipl_rate_per_m2_year": Decimal(str(ipl)),
            "allow_loi": loi,
            "order": index,
        }
        use, created = LandUse.objects.get_or_create(name=name, defaults=values)
        if reset and not created:
            for key, value in values.items():
                setattr(use, key, value)
            use.save()
        counts["land_uses"] += int(created)
    by_short = {}
    for order, name, short in DIRECTORATES:
        directorate, created = Directorate.objects.get_or_create(
            name=name, defaults={"short_name": short, "order": order}
        )
        by_short[short] = directorate
        counts["directorates"] += int(created)
    if reset or not RouteStep.objects.exists():
        if reset:
            RouteStep.objects.filter(routes__isnull=True).delete()
        for order, label, short, action, days in ROUTE_STEPS:
            _step, created = RouteStep.objects.update_or_create(
                order=order,
                defaults={
                    "label": label,
                    "directorate": by_short[short],
                    "action": action,
                    "task_days": days,
                    "is_active": True,
                },
            )
            counts["steps"] += int(created)
    Settings.objects.get_or_create(pk=1)
    return counts
