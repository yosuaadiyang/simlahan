"""Pustaka kategori, jenis surat, dan template bawaan persuratan.

Dipasang otomatis oleh migrasi ``0002_seed_bawaan`` (data murni, aman untuk
model historis) dan dapat dipasang ulang per jenis dari panel admin
(aksi **Pasang ulang dari bawaan**) atau ``python manage.py persuratan_bawaan``.
"""

GENERAL_TEMPLATE = (
    "<p>Dengan hormat,</p>\n"
    "{{ surat.isi }}\n"
    "<p>Demikian kami sampaikan. Atas perhatian dan kerja samanya, kami ucapkan "
    "terima kasih.</p>"
)

CATEGORIES = (
    ("A", "Surat dinas umum", 1),
    ("B", "Keputusan, edaran & naskah internal", 2),
    ("C", "Keuangan & komersial", 3),
    ("D", "Pertanahan & lapangan", 4),
)

ITEMS = {
    "key": "rincian",
    "label": "Rincian item",
    "type": "tabel_item",
    "required": True,
}


def _field(key, label, kind="teks", required=False, options=None, hint=""):
    return {
        "key": key,
        "label": label,
        "type": kind,
        "required": required,
        "options": list(options or []),
        "hint": hint,
    }


MEETING_FIELDS = [
    _field("hari_tanggal", "Hari/tanggal", "tanggal", True),
    _field("waktu", "Waktu", required=True, hint="Mis. 09.00 WIB – selesai"),
    _field("tempat", "Tempat", required=True),
    _field("acara", "Acara", "daftar_bernomor", True, hint="Satu acara per baris"),
]

MEETING_TEMPLATE = (
    "<p>Dengan hormat,</p>\n{{ surat.isi }}\n"
    '<table><tr><td width="25%">Hari/tanggal</td><td>: {{ isian.hari_tanggal }}</td></tr>'
    "<tr><td>Waktu</td><td>: {{ isian.waktu }}</td></tr>"
    "<tr><td>Tempat</td><td>: {{ isian.tempat }}</td></tr></table>\n"
    "<p>Acara:</p>{{ isian.acara }}\n"
    "<p>Mengingat pentingnya acara tersebut, kami mohon kehadiran Bapak/Ibu tepat "
    "waktu. Atas perhatiannya kami ucapkan terima kasih.</p>"
)

DECREE_TEMPLATE = (
    '<p style="text-align: center"><strong>TENTANG</strong><br>'
    "<strong>{{ surat.hal }}</strong></p>\n"
    "<p><strong>Menimbang:</strong></p>{{ isian.menimbang }}\n"
    "<p><strong>Mengingat:</strong></p>{{ isian.mengingat }}\n"
    '<p style="text-align: center"><strong>MEMUTUSKAN</strong></p>\n'
    "{{ surat.isi }}"
)

ASSIGNMENT_TEMPLATE = (
    "<p>Yang bertanda tangan di bawah ini memberi tugas kepada:</p>\n"
    "{{ isian.petugas }}\n"
    "<p>Untuk:</p>{{ surat.isi }}\n"
    '<table><tr><td width="25%">Lokasi</td><td>: {{ isian.lokasi }}</td></tr>'
    "<tr><td>Mulai</td><td>: {{ isian.mulai }}</td></tr>"
    "<tr><td>Selesai</td><td>: {{ isian.selesai }}</td></tr></table>\n"
    "<p>Demikian surat tugas ini dibuat untuk dilaksanakan dengan penuh "
    "tanggung jawab.</p>"
)

OFFER_TEMPLATE = (
    "<p>Dengan hormat,</p>\n{{ surat.isi }}\n{{ isian.rincian }}\n"
    "<p>Terbilang: <em>{{ isian.rincian_terbilang }}</em></p>\n"
    "<p>Penawaran berlaku sampai {{ isian.berlaku_sampai }}. "
    "Ketentuan: {{ isian.ketentuan }}</p>"
)

INVOICE_TEMPLATE = (
    "<p>Dengan hormat,</p>\n{{ surat.isi }}\n{{ isian.rincian }}\n"
    "<p>Terbilang: <em>{{ isian.rincian_terbilang }}</em></p>\n"
    "<p>Mohon pembayaran paling lambat {{ isian.jatuh_tempo }} ke rekening "
    "{{ kop.bank }} a.n. {{ kop.nama_rekening }} nomor {{ kop.no_rekening }} "
    "(NPWP {{ kop.npwp }}).</p>"
)

HANDOVER_TEMPLATE = (
    "<p>Pada hari ini {{ isian.tanggal_serah }}, bertempat di {{ isian.tempat }}, "
    "telah dilakukan serah terima sebagai berikut:</p>\n"
    "<p><strong>Pihak yang menyerahkan:</strong> {{ isian.pihak_pertama }}<br>"
    "<strong>Pihak yang menerima:</strong> {{ isian.pihak_kedua }}</p>\n"
    "{{ isian.rincian }}\n{{ surat.isi }}"
)

INSPECTION_TEMPLATE = (
    "<p>Pada {{ isian.tanggal_tinjau }} telah dilakukan peninjauan lapangan di "
    "{{ isian.lokasi }} dengan hasil sebagai berikut:</p>\n{{ surat.isi }}\n"
    "<p><strong>Peserta peninjauan:</strong></p>{{ isian.peserta }}\n"
    "<p><strong>Dokumentasi:</strong></p>{{ isian.foto }}"
)

MEASUREMENT_TEMPLATE = (
    "<p>Dengan hormat,</p>\n<p>Bersama ini kami beritahukan bahwa akan dilakukan "
    "pengukuran bidang tanah pada:</p>\n"
    '<table><tr><td width="25%">Tanggal</td><td>: {{ isian.tanggal_ukur }}</td></tr>'
    "<tr><td>Lokasi</td><td>: {{ isian.lokasi }}</td></tr>"
    "<tr><td>Bidang</td><td>: {{ isian.bidang }}</td></tr></table>\n"
    "{{ surat.isi }}\n<p>Kami mohon pemilik/penggarap bidang hadir atau menunjuk "
    "wakilnya untuk menunjukkan batas bidang.</p>"
)

# (kunci, kategori, kode, nama, tata letak, pilihan hal, template, isian)
TYPES = (
    (
        "surat-biasa",
        "A",
        "A.1.1",
        "Surat biasa",
        "surat",
        ["Pemberitahuan", "Permohonan informasi", "Tanggapan surat"],
        "",
        [],
    ),
    (
        "undangan",
        "A",
        "A.1.2",
        "Surat undangan",
        "surat",
        ["Undangan rapat koordinasi", "Undangan sosialisasi"],
        MEETING_TEMPLATE,
        MEETING_FIELDS,
    ),
    (
        "pemberitahuan",
        "A",
        "A.1.3",
        "Surat pemberitahuan",
        "surat",
        ["Pemberitahuan jadwal", "Pemberitahuan perubahan"],
        "",
        [],
    ),
    (
        "permohonan",
        "A",
        "A.1.4",
        "Surat permohonan",
        "surat",
        ["Permohonan data", "Permohonan izin", "Permohonan dukungan"],
        "",
        [],
    ),
    (
        "pengantar",
        "A",
        "A.1.5",
        "Surat pengantar",
        "surat",
        ["Pengantar dokumen", "Pengantar berkas permohonan"],
        "",
        [],
    ),
    (
        "keterangan",
        "A",
        "A.2.1",
        "Surat keterangan",
        "naskah",
        ["Keterangan bekerja", "Keterangan penguasaan lahan"],
        "<p>Yang bertanda tangan di bawah ini menerangkan bahwa:</p>\n"
        "{{ isian.identitas }}\n{{ surat.isi }}\n<p>Demikian surat keterangan ini "
        "dibuat untuk dipergunakan sebagaimana mestinya.</p>",
        [_field("identitas", "Identitas yang diterangkan", "paragraf", True)],
    ),
    (
        "kuasa",
        "A",
        "A.2.2",
        "Surat kuasa",
        "naskah",
        ["Kuasa pengurusan"],
        "<p>Yang bertanda tangan di bawah ini, {{ ttd.nama }} ({{ ttd.jabatan }}) "
        "bertindak untuk dan atas nama {{ kop.nama }}, memberi kuasa kepada:</p>\n"
        "{{ isian.penerima_kuasa }}\n<p>Untuk:</p>{{ surat.isi }}",
        [_field("penerima_kuasa", "Penerima kuasa", "paragraf", True)],
    ),
    (
        "tugas",
        "A",
        "A.2.3",
        "Surat tugas",
        "naskah",
        ["Tugas peninjauan lapangan", "Tugas pengukuran"],
        ASSIGNMENT_TEMPLATE,
        [
            _field(
                "petugas", "Petugas", "daftar_bernomor", True, hint="Nama — jabatan"
            ),
            _field("lokasi", "Lokasi", required=True),
            _field("mulai", "Mulai", "tanggal", True),
            _field("selesai", "Selesai", "tanggal"),
        ],
    ),
    (
        "keputusan",
        "B",
        "B.1.1",
        "Surat keputusan",
        "naskah",
        ["Penetapan tim", "Penetapan tarif"],
        DECREE_TEMPLATE,
        [
            _field("menimbang", "Menimbang", "daftar_bernomor", True),
            _field("mengingat", "Mengingat", "daftar_bernomor", True),
        ],
    ),
    (
        "edaran",
        "B",
        "B.1.2",
        "Surat edaran",
        "naskah",
        ["Edaran internal"],
        "{{ surat.isi }}\n<p>Demikian surat edaran ini untuk dilaksanakan.</p>",
        [],
    ),
    (
        "memo",
        "B",
        "B.1.3",
        "Memo internal",
        "surat",
        ["Memo internal"],
        "{{ surat.isi }}",
        [],
    ),
    (
        "penawaran",
        "C",
        "C.1.1",
        "Surat penawaran harga",
        "surat",
        ["Penawaran harga sewa lahan", "Penawaran jasa"],
        OFFER_TEMPLATE,
        [
            ITEMS,
            _field("berlaku_sampai", "Berlaku sampai", "tanggal", True),
            _field("ketentuan", "Ketentuan", "paragraf"),
        ],
    ),
    (
        "tagihan",
        "C",
        "C.1.2",
        "Surat tagihan",
        "surat",
        ["Tagihan sewa lahan", "Tagihan uang wajib tahunan"],
        INVOICE_TEMPLATE,
        [ITEMS, _field("jatuh_tempo", "Jatuh tempo", "tanggal", True)],
    ),
    (
        "bast",
        "C",
        "C.1.3",
        "Berita acara serah terima",
        "naskah",
        ["Serah terima lahan", "Serah terima dokumen"],
        HANDOVER_TEMPLATE,
        [
            _field("tanggal_serah", "Tanggal serah terima", "tanggal", True),
            _field("tempat", "Tempat", required=True),
            _field("pihak_pertama", "Pihak yang menyerahkan", required=True),
            _field("pihak_kedua", "Pihak yang menerima", required=True),
            {**ITEMS, "required": False},
        ],
    ),
    (
        "pengukuran",
        "D",
        "D.1.1",
        "Pemberitahuan pengukuran",
        "surat",
        ["Pemberitahuan pengukuran bidang tanah"],
        MEASUREMENT_TEMPLATE,
        [
            _field("tanggal_ukur", "Tanggal pengukuran", "tanggal", True),
            _field("lokasi", "Lokasi", required=True),
            _field("bidang", "Bidang / persil"),
        ],
    ),
    (
        "musyawarah",
        "D",
        "D.1.2",
        "Undangan musyawarah",
        "surat",
        ["Undangan musyawarah bentuk ganti kerugian"],
        MEETING_TEMPLATE,
        MEETING_FIELDS,
    ),
    (
        "peninjauan",
        "D",
        "D.1.3",
        "Berita acara peninjauan lapangan",
        "naskah",
        ["Peninjauan lapangan"],
        INSPECTION_TEMPLATE,
        [
            _field("tanggal_tinjau", "Tanggal peninjauan", "tanggal", True),
            _field("lokasi", "Lokasi", required=True),
            _field("peserta", "Peserta", "daftar_bernomor"),
            _field("foto", "Foto dokumentasi", "gambar"),
        ],
    ),
)


def type_rows():
    for key, category, code, name, layout, subjects, template, schema in TYPES:
        yield {
            "builtin_key": key,
            "category": category,
            "code": code,
            "name": name,
            "layout": layout,
            "subjects": "\n".join(subjects),
            "template_body": template,
            "fields": schema,
        }


def install(category_model, type_model, settings_model, *, only=None) -> int:
    """Pasang kategori & jenis bawaan. Jenis yang sudah ada tidak ditimpa,
    kecuali ``only`` berisi kunci bawaannya (pasang ulang template & isian)."""
    categories = {}
    for code, name, order in CATEGORIES:
        categories[code], _created = category_model.objects.get_or_create(
            code=code, defaults={"name": name, "order": order}
        )
    changed = 0
    for row in type_rows():
        if only is not None and row["builtin_key"] not in only:
            continue
        defaults = {**row, "category": categories[row.pop("category")]}
        existing = type_model.objects.filter(code=row["code"]).first()
        if existing is None:
            type_model.objects.create(**defaults)
            changed += 1
        elif only is not None:
            for name in ("template_body", "fields", "layout", "subjects"):
                setattr(existing, name, defaults[name])
            existing.builtin_key = row["builtin_key"]
            existing.template_name = ""
            existing.template_version = (existing.template_version or 0) + 1
            existing.save()
            changed += 1
    config, _created = settings_model.objects.get_or_create(pk=1)
    if not config.general_template:
        config.general_template = GENERAL_TEMPLATE
        config.save(update_fields=["general_template"])
    return changed
