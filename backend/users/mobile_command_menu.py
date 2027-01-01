"""The command center screen of the native apps.

The web map keeps every form and list under its own button. On a phone the
same work is grouped by subject: a list carries its own "add" forms and
exports, and figures that only count open work become badges. So nothing is
offered twice.
"""

from django.utils import timezone

# (read key or form title, label, icon, badge, add forms, other reads)
GROUPS = (
    (
        "Pekerjaan saya",
        (
            (
                "attendance",
                "Absensi",
                "jam",
                "",
                ("Absen masuk", "Absen pulang", "Ajukan izin / sakit / cuti"),
                (),
            ),
            ("tasks", "Tugas", "centang", "tugas", ("Beri tugas",), ()),
            ("activities", "Kegiatan", "berkas", "", ("Laporan kegiatan",), ()),
            (
                "dailyReports",
                "Laporan harian",
                "surat",
                "laporan",
                ("Kirim laporan harian",),
                ("dailyReportTrace",),
            ),
            ("approvals", "Persetujuan", "centang", "persetujuan", (), ()),
            ("leaveRequests", "Persetujuan izin", "centang", "", (), ()),
        ),
    ),
    (
        "Wilayah",
        (
            ("home", "Ringkasan wilayah", "grafik", "", (), ()),
            ("residents", "Data warga", "orang", "", ("Data warga",), ()),
            (
                "geotech",
                "Uji tanah PLTS",
                "lot",
                "",
                ("Pratinjau impor uji PLTS",),
                ("geotechExcel",),
            ),
            ("Laporan uji tanah", "Laporan uji tanah", "lot", "", (), ()),
            (
                "sitePhotos",
                "Foto 360°",
                "foto",
                "",
                ("Foto situs 360°",),
                (),
            ),
            ("anomalies", "Anomali wilayah", "lacak", "", (), ()),
            ("history", "Riwayat wilayah", "grafik", "", (), ()),
            ("rtrwAudit", "Audit RTRW", "papan", "", (), ()),
            ("overlap", "Tumpang tindih bidang", "papan", "", (), ()),
            ("Pratinjau impor bidang", "Impor bidang", "berkas", "", (), ()),
            ("Zona ancaman", "Tandai zona ancaman", "sos", "", (), ()),
        ),
    ),
    (
        "Tim",
        (
            ("sos", "SOS aktif", "sos", "", (), ()),
            ("feed", "Aktivitas tim", "orang", "", (), ()),
            ("structure", "Struktur tim", "orang", "", (), ()),
            ("performance", "Kinerja", "grafik", "", (), ()),
            (
                "leaderboard",
                "Peringkat tim",
                "grafik",
                "",
                (),
                ("leaderboardExcel",),
            ),
            ("Unduh rekap Excel", "Unduh rekap Excel", "berkas", "", (), ()),
        ),
    ),
    (
        "Alat bantu",
        (
            ("Tanya asisten wilayah", "Tanya asisten", "pesan", "", (), ()),
            ("OCR dokumen", "Baca teks dokumen", "berkas", "", (), ()),
            ("Analisis dokumen", "Analisis dokumen", "berkas", "", (), ()),
            ("Analisis foto lapangan", "Analisis foto lapangan", "foto", "", (), ()),
            ("Analisis satelit", "Analisis satelit", "gedung", "", (), ()),
            (
                "tickets",
                "Tiket & masukan",
                "pesan",
                "",
                ("Tiket & masukan",),
                ("ticketsExcel",),
            ),
            ("Nonaktifkan kunci sistem", "Kunci sistem", "papan", "", (), ()),
        ),
    ),
)
SHARE_LABELS = {
    "dailyReportTrace": "Lacak posisi laporan",
    "ticketsExcel": "Unduh Excel",
    "geotechExcel": "Unduh Excel",
    "leaderboardExcel": "Unduh Excel",
}
# Floating button of a list with its own "add" forms.
ADD_LABELS = {
    "attendance": "Absen",
    "tasks": "Beri tugas",
    "activities": "Lapor",
    "dailyReports": "Kirim laporan",
    "residents": "Tambah warga",
    "geotech": "Impor",
    "sitePhotos": "Tambah foto",
    "tickets": "Buat tiket",
}
# Send button of the forms whose title is not an action itself.
BUTTONS = {
    "Ajukan izin / sakit / cuti": "Ajukan",
    "Laporan kegiatan": "Kirim laporan",
    "Laporan uji tanah": "Kirim laporan",
    "Data warga": "Simpan data warga",
    "Tiket & masukan": "Kirim tiket",
    "OCR dokumen": "Baca teks",
    "Analisis dokumen": "Mulai analisis",
    "Analisis foto lapangan": "Mulai analisis",
    "Analisis satelit": "Mulai analisis",
    "Zona ancaman": "Tandai zona",
    "Foto situs 360°": "Unggah foto",
    "Tanya asisten wilayah": "Tanya",
    "Pratinjau impor bidang": "Lihat pratinjau",
    "Pratinjau impor uji PLTS": "Lihat pratinjau",
}


def _entry(row, forms, reads, counts):
    key, label, icon, count, adds, others = row
    entry = {"label": label, "icon": icon}
    if key in reads:
        entry["read"] = key
    elif key in forms:
        entry["form"] = key
    else:
        return None
    if counts.get(count):
        entry["count"] = counts[count]
    add = [title for title in adds if title in forms]
    more = [
        {"label": SHARE_LABELS[name], "read": name} for name in others if name in reads
    ]
    return {
        **entry,
        **({"add": add, "add_label": ADD_LABELS[key]} if add else {}),
        **({"more": more} if more else {}),
    }


def _groups(forms, reads, counts):
    if "approvals" in reads:
        reads = reads - {"leaveRequests"}  # Leave is part of the approvals.
    for title, rows in GROUPS:
        items = [entry for row in rows if (entry := _entry(row, forms, reads, counts))]
        if items:
            yield {"title": title, "items": items}


def _today(user):
    """Attendance of today in a few words, and the form that comes next."""
    from operasi.models import Attendance

    def clock(moment):
        return timezone.localtime(moment).strftime("%H:%M")

    row = Attendance.objects.filter(user=user, date=timezone.localdate()).first()
    if row is None:
        return {"text": "Belum absen hari ini", "form": "Absen masuk"}
    if row.check_in_at and not row.check_out_at:
        text = f"Masuk pukul {clock(row.check_in_at)}"
        return {"text": text, "form": "Absen pulang"}
    if row.check_out_at:
        text = f"Masuk {clock(row.check_in_at)}, pulang {clock(row.check_out_at)}"
        return {"text": text, "form": ""}
    return {"text": str(row.status_text), "form": ""}


def _map(cfg, maps):
    """All layers the user may see on one map, the web map's base layers under it."""
    from operasi import views_spatial

    layers = [
        {"name": row["label"], "url": row["path"], "visible": index == 0}
        for index, row in enumerate(maps)
    ]
    layers += [
        {
            "name": str(row["name"]),
            "url": cfg["urls"]["layer"].replace("__key__", row["key"]),
            "visible": False,
        }
        for row in views_spatial.command_layers()
    ]
    return {
        "basemaps": cfg["basemaps"],
        "layers": layers,
        "center": cfg["center"],
        "zoom": 12,
        "source": "rpc",
    }


def menu(user, cfg, forms, reads, maps):
    from operasi import approvals

    titles = {form["title"] for form in forms}
    keys = {read["key"] for read in reads}
    counts = approvals.counts(user) if "badges" in keys else {}
    result = {
        "groups": list(_groups(titles, keys, counts)),
        "report": "Laporan kegiatan" if "Laporan kegiatan" in titles else "",
    }
    if "Absen masuk" in titles:
        result["today"] = _today(user)
    if maps:
        result["map"] = _map(cfg, maps)
    return result
