"""Native operation metadata; the existing command APIs perform all writes."""

import uuid

from django.core.exceptions import PermissionDenied
from django.template.loader import render_to_string
from django.utils import timezone

from operasi import views, views_spatial, views_tools
from operasi.auth_views import has_command_access
from users.mobile_command_menu import BUTTONS, menu
from users.mobile_workflows import PageParser, field_metadata, labels_for

FORM_MAP = [
    ("form-izin", "Ajukan izin / sakit / cuti", "attendance", "absen"),
    ("form-kegiatan", "Laporan kegiatan", "activities", "lapor"),
    ("form-tanah", "Laporan uji tanah", "soil", "tambahTanah"),
    ("form-warga", "Data warga", "residents", "tambahWarga"),
    ("form-tugas-baru", "Beri tugas", "tasks", "buatTugas"),
    ("form-lh", "Kirim laporan harian", "dailyReports", "kirimLaporan"),
    ("form-tiket", "Tiket & masukan", "tickets", "kirimTiket"),
    ("form-ocr", "OCR dokumen", "ocr", None),
    ("form-dokumen", "Analisis dokumen", "documentAi", None),
    ("form-foto-ai", "Analisis foto lapangan", "fieldPhotoAi", None),
    ("form-ancaman", "Zona ancaman", "threatZones", "tambahAncaman"),
    ("form-foto360", "Foto situs 360°", "sitePhotos", "tambahFoto360"),
    ("form-ai", "Tanya asisten wilayah", "aiChat", "kegiatan"),
    ("form-rekap", "Unduh rekap Excel", "recap", "rekap"),
    ("form-impor-bidang", "Pratinjau impor bidang", "plotImport", "tambahBidang"),
    ("form-impor-uji", "Pratinjau impor uji PLTS", "geotechImport", "ubahUjiPlts"),
]
READ_MAP = [
    ("attendance", "Absensi saya", "absen"),
    ("activities", "Kegiatan saya", "kegiatan"),
    ("residents", "Data warga", "warga"),
    ("tasks", "Tugas", "tugas"),
    ("dailyReports", "Laporan harian", "laporanHarian"),
    ("approvals", "Antrean persetujuan", "verifikasi"),
    ("performance", "Kinerja", "kegiatan"),
    ("leaderboard", "Peringkat tim", "kegiatan"),
    ("structure", "Struktur tim", "tim"),
    ("feed", "Aktivitas tim", "kegiatan"),
    ("sos", "SOS aktif", "lihatSos"),
    ("leaveRequests", "Persetujuan izin", "setujuiIzin"),
    ("tickets", "Tiket & masukan", "tiket"),
    ("geotech", "Uji tanah PLTS", "ujiPlts"),
    ("sitePhotos", "Galeri foto 360°", "foto360"),
    ("home", "Ringkasan wilayah", "kegiatan"),
    ("history", "Riwayat wilayah", "historis"),
    ("badges", "Lencana", "kegiatan"),
    ("dailyReportTrace", "Lacak laporan harian", "laporanHarian"),
    ("ticketsExcel", "Ekspor tiket Excel", "tiket"),
    ("geotechExcel", "Ekspor uji PLTS Excel", "ujiPlts"),
    ("leaderboardExcel", "Ekspor peringkat Excel", "kegiatan"),
    ("rtrwAudit", "Audit RTRW", "warga"),
    ("overlap", "Tumpang tindih bidang", "bidang"),
    ("anomalies", "Anomali wilayah", "bidang"),
]
LAYER_LABELS = {
    "sos": "SOS",
    "foto360": "Foto 360°",
    "uji-plts": "Uji tanah PLTS",
    "tanah": "Uji tanah",
    "temuan": "Temuan ilegal",
    "bidang": "Bidang penguasaan",
    "ancaman": "Zona ancaman",
}
CHOICE_MAP = {
    "sikap": "stance",
    "lahan": "land",
    "rtrw": "rtrw",
    "zona": "zone",
    "pilihan": "relocation",
    "penggarapan": "cultivation",
    "status_warga": "residency",
    "gender": "gender",
    "tekstur": "texture",
    "kelayakan": "suitability",
    "prioritas": "priority",
}


def field(name, label, kind="text", value="", required=False, choices=None):
    return {
        "name": name,
        "label": label,
        "type": kind,
        "value": value,
        "required": required,
        "choices": choices or [],
        "help": "",
        "errors": [],
        "disabled": False,
    }


def _choice_key(node, form_id):
    name = node.attrs.get("name")
    if name == "jenis":
        return "leave" if form_id == "form-izin" else "activityType"
    if form_id == "form-tiket":
        return {"kategori": "ticketCategory", "prioritas": "ticketPriority"}.get(name)
    key = CHOICE_MAP.get(name)
    for css in node.attrs.get("class", "").split():
        if css.startswith("pilih-"):
            words = css[6:].split("-")
            css_key = words[0] + "".join(w.title() for w in words[1:])
            key = CHOICE_MAP.get(css_key, css_key)
    return key or {"ti_aktivitas": "illegalKind"}.get(name)


def _controls(node, kind=None):
    if node.attrs.get("data-jenis"):
        kind = node.attrs["data-jenis"]
    if node.tag in {"input", "select", "textarea"}:
        yield node, kind
    for child in node.children:
        if isinstance(child, type(node)):
            yield from _controls(child, kind)


def _command_field(node, labels, cfg, form_id):
    item = field_metadata(node, labels)
    if item is None:
        return None
    choices = cfg["choices"].get(_choice_key(node, form_id))
    if choices is None:
        choices = cfg["choices"].get(CHOICE_MAP.get(item["name"]))
    if choices is not None:
        item.update(choices=choices, type="choice", value="")
    source = {
        "tugas": "tasks",
        "warga": "residents",
        "assignee": "assignees",
        "penerima": "assignees",
        "temuan_id": "findings",
    }.get(item["name"])
    if source:
        item.update(type="choice", lookup="command/?lookup=" + source)
    if item["name"] == "temuan_id":  # A hidden control without its own label.
        item["label"] = "Temuan yang dikunjungi"
    if item["name"] in {"level", "urgensi"}:
        choice = "threat" if item["name"] == "level" else "urgency"
        item.update(type="choice", choices=cfg["choices"].get(choice, []))
    if item["name"] == "korwil":
        item.update(
            choices=[
                {"value": str(k["id"]), "label": k["name"]} for k in cfg["korwils"]
            ],
            value="",
        )
    return item


def _conditional(item, kind):
    item["visible_when"] = {"field": "jenis", "values": [kind]}
    return item


def _object_list(name, label, fields, kind, encoding="json", maximum=50):
    item = field(name, label, "objects", [])
    item.update(fields=fields, encoding=encoding, maximum=maximum)
    return _conditional(item, kind)


def _resident_fields(node, cfg):
    result = []
    for control, _ in _controls(node):
        name = control.attrs.get("data-wb")
        if not name:
            continue
        control.attrs["name"] = name
        item = _command_field(control, labels_for(node), cfg, "new-resident")
        item["required"] = name == "nama"
        result.append(item)
    return result


def _activity_extras(node, cfg):
    c = cfg["choices"]
    new = _object_list(
        "warga_baru",
        "Warga baru ditemui",
        _resident_fields(node, cfg),
        "komsos",
        maximum=10,
    )
    stance = _object_list(
        "sikap",
        "Perubahan sikap warga",
        [
            field("warga", "ID warga", required=True),
            field("sikap", "Sikap", "choice", choices=c["stance"], required=True),
        ],
        "komsos",
        encoding="stance_map",
    )
    routes = _conditional(
        field("tb_rute", "Cakupan patroli", "multiple", [], choices=c["patrolRoute"]),
        "taman_buru",
    )
    routes["encoding"] = "csv"
    findings = _object_list(
        "temuan_patroli",
        "Temuan patroli",
        [
            field(
                "kategori",
                "Kategori",
                "choice",
                choices=c["findingCategory"],
                required=True,
            ),
            field("deskripsi", "Deskripsi", "multiline"),
            field("jumlah", "Jumlah", "number"),
            field("status_hutan", "Status hutan"),
            field(
                "aktivitas_baru",
                "Aktivitas baru",
                "choice",
                choices=[
                    {"value": "ada", "label": "Ada"},
                    {"value": "tidak", "label": "Tidak ada"},
                ],
            ),
            field("keterangan", "Keterangan", "multiline"),
            field("_location", "Lokasi temuan", "geometry"),
        ],
        "taman_buru",
    )
    seeds = _object_list(
        "bibit",
        "Bibit dirawat / diproduksi",
        [
            field(
                "jenis",
                "Jenis",
                "choice",
                choices=[
                    {"value": "dirawat", "label": "Dirawat"},
                    {"value": "diproduksi", "label": "Diproduksi"},
                ],
            ),
            field("nama", "Nama spesies bibit", required=True),
            field("jumlah", "Jumlah", "number"),
        ],
        "taman_buru",
    )
    stance["fields"][0].update(type="choice", lookup="command/?lookup=residents")
    related = field("warga", "Warga terkait", "multiple", [])
    related.update(lookup="command/?lookup=residents", encoding="csv")
    return [
        new,
        stance,
        routes,
        findings,
        seeds,
        _conditional(field("jarak_m", "Jarak patroli (meter)", "number"), "taman_buru"),
        _conditional(
            field("smart", "Impor SMART / CyberTracker (.json)", "file"), "taman_buru"
        ),
        related,
    ]


def _activity_fields(node, cfg, fields):
    for item in fields:
        if item["name"] == "foto":
            item["maximum_files"] = 5
    return fields + _activity_extras(node, cfg)


def _parsed_form(node, title, url, cfg):
    form_id = node.attrs["id"]
    fields, seen = [], set()
    labels = labels_for(node)
    for control, kind in _controls(node):
        item = _command_field(control, labels, cfg, form_id)
        if item is None or item["name"] in seen:
            continue
        seen.add(item["name"])
        fields.append(_conditional(item, kind) if kind else item)
    if form_id in {"form-ancaman", "form-foto360"}:
        fields.append(field("_location", "Lokasi", "geometry", required=True))
    if form_id in {"form-impor-bidang", "form-impor-uji"}:
        choices = (
            [("baru", "Bidang baru"), ("penguasaan", "Hasil penguasaan")]
            if form_id == "form-impor-bidang"
            else [
                ("perbarui", "Perbarui data"),
                ("lengkap", "Perbarui dan tambah titik baru"),
            ]
        )
        fields.append(
            field(
                "mode",
                "Mode impor",
                "choice",
                choices[0][0],
                choices=[{"value": value, "label": label} for value, label in choices],
            )
        )
    if form_id == "form-izin":
        fields.append(field("aksi", "Tindakan", "hidden", "izin"))
    if form_id == "form-kegiatan":
        fields = _activity_fields(node, cfg, fields)
    if form_id in {"form-kegiatan", "form-tanah"}:
        fields.extend(
            [
                field("client_id", "ID laporan", "hidden", str(uuid.uuid4())),
                field("_location", "Lokasi laporan", "geometry"),
            ]
        )
        if "waktu" not in seen:
            fields.append(
                field("waktu", "Waktu laporan", "datetime", timezone.now().isoformat())
            )
    return {
        "title": title,
        "fields": fields,
        "path": url,
        "method": "GET" if form_id == "form-rekap" else "POST",
        "offline_safe": form_id in {"form-kegiatan", "form-tanah"},
    }


def _attendance_forms(cfg):
    return [
        {
            "title": title,
            "path": cfg["urls"]["attendance"],
            "method": "POST",
            "fields": [
                field("aksi", "Tindakan", "hidden", action),
                field("_location", "Lokasi absensi", "geometry", required=True),
                field(
                    "foto",
                    "Foto absensi",
                    "file",
                    required=cfg["settings"]["requirePhoto"],
                ),
                field("note", "Catatan", "multiline"),
            ],
            "offline_safe": False,
        }
        for action, title in [("masuk", "Absen masuk"), ("pulang", "Absen pulang")]
    ]


def config(request):
    if not has_command_access(request.user):
        raise PermissionDenied
    from users.mobile_api import native_request

    raw = native_request(request)
    cfg = views._config(raw)
    parser = PageParser()
    parser.feed(
        render_to_string("operasi/komando.html", {"komando_config": cfg}, request=raw)
    )
    nodes = {n.attrs.get("id"): n for n in parser.root.find("form")}
    forms = [
        _parsed_form(nodes[form_id], title, cfg["urls"][key], cfg)
        for form_id, title, key, permission in FORM_MAP
        if form_id in nodes
        and (not permission or cfg["perms"].get(permission))
        and cfg["urls"].get(key)
    ]
    if cfg["perms"].get("absen"):
        forms = _attendance_forms(cfg) + forms
    if cfg["perms"].get("sos"):
        forms.insert(
            0,
            {
                "title": "Kirim SOS",
                "path": cfg["urls"]["sos"],
                "method": "POST",
                "fields": [
                    field("client_id", "ID SOS", "hidden", str(uuid.uuid4())),
                    field("pesan", "Situasi darurat", "multiline", required=True),
                    field("_location", "Lokasi SOS", "geometry"),
                ],
                "offline_safe": True,
                "emergency": True,
            },
        )
    forms.extend(_extra_forms(cfg))
    for form in forms:
        if form["title"] in BUTTONS:
            form["button"] = BUTTONS[form["title"]]
    reads = [
        _read_entry(key, label, cfg, request.user)
        for key, label, permission in READ_MAP
        if cfg["perms"].get(permission) and cfg["urls"].get(key)
    ]
    layers = {**views.LAYERS, **views_spatial.LAYERS, **views_tools.LAYERS}
    maps = [
        {
            "label": LAYER_LABELS.get(key) or key.replace("-", " ").capitalize(),
            "path": cfg["urls"]["layer"].replace("__key__", key),
        }
        for key, (permission, _) in layers.items()
        if request.user.has_perm(permission)
    ]
    return {
        "menu": menu(request.user, cfg, forms, reads, maps),
        "user": cfg["user"],
        "perms": cfg["perms"],
        "korwils": cfg["korwils"],
        "urls": cfg["urls"],
        "forms": forms,
        "reads": reads,
        "maps": maps,
        "center": cfg["center"],
        "task_actions": _task_actions(cfg),
    }


def _task_actions(cfg):
    from operasi.task_flow import ACTIONS

    return {
        key: {"label": key.replace("_", " ").capitalize(), "required_note": value[3]}
        for key, value in ACTIONS.items()
    }


def _overlap_form(user, label, path):
    """Both layers must be chosen before there is anything to compare."""
    from operasi import spatial

    choices = [
        {"value": str(row["key"]), "label": str(row["name"])}
        for row in spatial.overlap_sources(user)
    ]
    if len(choices) < 2:
        return None
    fields = [
        field(name, title, "choice", choices[index]["value"], True, choices)
        for index, (name, title) in enumerate(
            [("a", "Lapisan pertama"), ("b", "Lapisan kedua")]
        )
    ]
    return {"title": label, "method": "GET", "path": path, "fields": fields}


def _read_entry(key, label, cfg, user):
    path = cfg["urls"][key]
    entry = {"label": label, "path": path, "key": key}
    if key == "overlap" and (form := _overlap_form(user, label, path)):
        entry["form"] = form
    if key not in {"performance", "history", "leaderboard", "leaderboardExcel"}:
        return entry
    periods = [
        ("hari", "Hari ini"),
        ("minggu", "Minggu ini"),
        ("bulan", "Bulan ini"),
        ("bulan-lalu", "Bulan lalu"),
        ("kuartal", "Kuartal ini"),
        ("tahun", "Tahun ini"),
    ]
    fields = [
        field(
            "periode",
            "Periode",
            "choice",
            "bulan",
            choices=[{"value": value, "label": title} for value, title in periods],
        )
    ]
    if key == "performance":
        path += "?rinci=1"
    else:
        fields.append(
            field(
                "korwil",
                "Wilayah",
                "choice",
                choices=[
                    {"value": "", "label": "Semua wilayah yang diizinkan"},
                    *[
                        {"value": str(k["id"]), "label": k["name"]}
                        for k in cfg["korwils"]
                    ],
                ],
            )
        )
    entry["form"] = {"title": label, "method": "GET", "path": path, "fields": fields}
    return entry


def _extra_forms(cfg):
    forms = []
    if cfg["perms"].get("aiSatelit"):
        bbox = field("bbox", "Pilih wilayah analisis", "geometry", required=True)
        bbox.update(
            encoding="bbox",
            geometry_type="Polygon",
            help=(
                "Analisis mencakup kotak batas wilayah yang Anda gambar; "
                "batas luas dan kuota diperiksa server."
            ),
        )
        forms.append(_action_form("Analisis satelit", cfg["urls"]["satellite"], [bbox]))
    if cfg["perms"].get("kunci"):
        forms.append(
            _action_form(
                "Nonaktifkan kunci sistem",
                cfg["urls"]["lock"],
                [field("passcode", "Kode rahasia", "password", required=True)],
            )
        )
    return forms


def lookup(request):
    import json

    from rest_framework_simplejwt.tokens import AccessToken

    from operasi import views_flow
    from users.mobile_api import native_request

    sources = {
        "residents": views.residents,
        "tasks": views_flow.tasks,
        "assignees": views_flow.task_assignees,
        "findings": views.illegal_findings,
    }
    source = sources.get(request.query_params.get("lookup"))
    if source is None:
        from django.http import Http404

        raise Http404
    raw = native_request(request)
    raw.META["HTTP_AUTHORIZATION"] = "Bearer " + str(AccessToken.for_user(request.user))
    response = source(raw)
    if response.status_code != 200:
        return response
    rows = json.loads(response.content).get("results", [])
    query = request.query_params.get("q", "").casefold()[:100]
    choices = [
        {
            "value": str(row["id"]),
            "label": str(
                row.get("name") or row.get("title") or row.get("number") or row["id"]
            ),
        }
        for row in rows
    ]
    return {
        "results": [row for row in choices if query in row["label"].casefold()][:50]
    }


def _action_form(title, path, fields):
    return {
        "title": title,
        "path": path,
        "fields": fields,
        "method": "POST",
        "offline_safe": False,
    }


TASK_ACTIONS = {
    "mulai": "Mulai kerjakan",
    "lapor": "Laporkan selesai",
    "kendala": "Laporkan kendala",
    "lanjut": "Lanjutkan tugas",
    "verifikasi": "Verifikasi tugas",
    "kembalikan": "Kembalikan untuk revisi",
    "batal": "Batalkan tugas",
}


def _task_forms(user, row):
    from django.urls import reverse

    from operasi.task_flow import ACTIONS

    if not user.has_perm("asetlahan.change_task"):
        return []
    path = reverse("operasi-task", args=[row["id"]])
    progress = []
    if row.get("mine") and row.get("stage") not in ("selesai", "dibatalkan"):
        amount = field(
            "progress", "Progres (%)", "number", str(row.get("progress") or 0), True
        )
        progress.append(_action_form("Perbarui progres", path, [amount]))
    return [
        _action_form(
            TASK_ACTIONS.get(action) or action.replace("_", " ").capitalize(),
            path,
            [
                field("aksi", "Tindakan", "hidden", action),
                field("catatan", "Catatan", "multiline", required=ACTIONS[action][3]),
                field("foto", "Foto bukti", "file"),
                field("_location", "Lokasi", "geometry"),
            ],
        )
        for action in row.get("actions", [])
        if action in ACTIONS
    ] + progress


def _ticket_forms(user, row):
    from django.urls import reverse

    from operasi import enums

    if not user.has_perm("operasi.change_ticket"):
        return []
    choices = [
        {"value": str(value), "label": str(label)}
        for value, label in enums.TicketStatus.choices
    ]
    return [
        _action_form(
            "Tanggapi tiket",
            reverse("operasi-ticket-action", args=[row["id"]]),
            [
                field("status", "Status", "choice", row["status"], True, choices),
                field("catatan", "Tanggapan", "multiline", row.get("note", "")),
            ],
        )
    ]


def _geotech_forms(user, row):
    """Progress of one test point; the full form is the record itself."""
    from django.urls import reverse

    forms = []
    if user.has_perm("operasi.change_geotechpoint"):
        titles = [
            ("proses", "Mulai dikerjakan", "proses"),
            ("selesai", "Tandai selesai", "selesai"),
            ("terhenti", "Tandai terhenti", "terhenti"),
        ]
        forms = [
            _action_form(
                title,
                reverse("operasi-geotech-action", args=[row["id"], action]),
                [
                    field(
                        "catatan",
                        "Kendala" if action == "terhenti" else "Catatan",
                        "multiline",
                        required=action == "terhenti",
                    )
                ],
            )
            for action, title, state in titles
            if row.get("status") != state
        ]
    if row.get("can_photo"):
        photo = field("foto", "Foto titik uji", "file", required=True)
        forms.append(
            _action_form(
                "Tambah foto",
                reverse("operasi-geotech-photo", args=[row["id"]]),
                [photo, field("keterangan", "Keterangan foto")],
            )
        )
    return forms


def _activity_forms(user, row):
    """Verify a report and confirm its impact, for who may do either."""
    from django.urls import reverse

    forms = []
    if row.get("can_confirm"):
        forms.append(
            _action_form(
                "Konfirmasi dampak",
                reverse("operasi-activity-impact", args=[row["id"]]),
                [],
            )
        )
    if row.get("can_verify"):
        forms.append(
            _action_form(
                "Verifikasi kegiatan",
                reverse("operasi-activity-verify", args=[row["id"]]),
                [field("verified", "Terverifikasi", "hidden", "1")],
            )
        )
    return forms


def _sos_forms(user, row):
    from django.urls import reverse

    if not (user.has_perm("operasi.change_sosalert") or row.get("mine")):
        return []
    actions = [("selesai", "Tutup SOS selesai"), ("palsu", "Tandai alarm palsu")]
    if user.has_perm("operasi.change_sosalert"):
        actions.insert(0, ("tangani", "Tangani SOS"))
    return [
        _action_form(
            title,
            reverse("operasi-sos-action", args=[row["id"], action]),
            [field("catatan", "Catatan penanganan", "multiline")],
        )
        for action, title in actions
    ]


def _leave_forms(user, row):
    from django.urls import reverse

    if not user.has_perm("operasi.view_attendance"):
        return []
    return [
        _action_form(
            title,
            reverse("operasi-leave-decision", args=[row["id"]]),
            [field("keputusan", "Keputusan", "hidden", action)],
        )
        for action, title in [("setuju", "Setujui izin"), ("tolak", "Tolak izin")]
    ]


def _daily_forms(user, row):
    from django.contrib.auth import get_user_model
    from django.urls import reverse

    from operasi import daily_reports, hierarchy

    if not user.has_perm("operasi.change_dailyreport"):
        return []
    report = daily_reports.visible_reports(user).filter(pk=row["id"]).first()
    if report is None:
        return []
    forms = []
    if report.recipient_id == user.pk and report.in_inbox:
        forms.append(
            _action_form(
                "Kembalikan laporan",
                reverse("operasi-daily-report-action", args=[row["id"], "kembalikan"]),
                [field("catatan", "Alasan pengembalian", "multiline", required=True)],
            )
        )
    if row.get("revision_owner"):
        upload = field("lampiran", "Lampiran revisi", "file")
        upload.update(multiple_upload=True, maximum_files=10)
        forms.append(
            _action_form(
                "Kirim perbaikan",
                reverse("operasi-daily-report-action", args=[row["id"], "perbaiki"]),
                [
                    field(
                        "isi",
                        "Isi laporan",
                        "multiline",
                        row.get("content", ""),
                        required=True,
                    ),
                    upload,
                ],
            )
        )
        choices = [
            {
                "value": str(person.pk),
                "label": person.get_full_name() or person.username,
            }
            for person in get_user_model().objects.filter(
                pk__in=hierarchy.direct_subordinate_ids(user), is_active=True
            )
        ]
        if choices:
            forms.append(
                _action_form(
                    "Teruskan revisi ke bawahan",
                    reverse(
                        "operasi-daily-report-action", args=[row["id"], "teruskan"]
                    ),
                    [
                        field(
                            "bawahan",
                            "Bawahan langsung",
                            "choice",
                            choices=choices,
                            required=True,
                        ),
                        field("catatan", "Alasan revisi", "multiline", required=True),
                    ],
                )
            )
    if row.get("can_close"):
        forms.append(
            _action_form(
                "Tutup laporan",
                reverse("operasi-daily-report-action", args=[row["id"], "tutup"]),
                [],
            )
        )
    return forms


def _detail(row, route, label):
    from django.urls import reverse

    row["native_details"] = [{"path": reverse(route, args=[row["id"]]), "label": label}]


def _approval_actions(user, row):
    from django.urls import reverse

    kind = row.get("kind")
    if kind == "izin":
        row["native_actions"] = _leave_forms(user, row)
    elif kind == "dampak":
        row["native_actions"] = [
            _action_form(
                "Konfirmasi dampak",
                reverse("operasi-activity-impact", args=[row["id"]]),
                [],
            )
        ]
    elif kind == "tugas":
        _detail(row, "operasi-task", "Buka tugas dan tindakan")
    elif kind in {"laporan", "revisi"}:
        _detail(row, "operasi-daily-report", "Buka laporan dan tindakan")


def _daily_list(data):
    rows = []
    seen = set()
    for key in ("inbox", "revisions", "sent"):
        for row in data.get(key, []):
            if row["id"] in seen:
                continue
            seen.add(row["id"])
            _detail(row, "operasi-daily-report", "Baca laporan lengkap")
            rows.append(row)
    data["results"] = rows


def _import_rows(data):
    """Plot previews call their lines ``rows``, test point previews ``items``."""
    return data.get("rows") or data.get("items") or []


def _import_confirmation(request, data, path):
    # Preserve only known import fields from the outer native API request.
    params = request.data
    fields = [
        field(key, key.replace("_", " "), "hidden", params.get(key, ""))
        for key in ("mode", "korwil", "urgensi", "tanggal", "tim")
        if key in params
    ]
    fields.append(field("tahap", "Tahap impor", "hidden", "terapkan"))
    choices = [
        {
            "value": str(row["index"]),
            "label": f"{row['index'] + 1}. "
            + " · ".join(
                str(row.get(key, ""))
                for key in ("name", "code", "match_label", "action", "area_ha")
                if row.get(key) is not None and row.get(key) != ""
            ),
        }
        for row in _import_rows(data)
        if row.get("action") in (None, "ubah", "baru") or "match" in row
    ]
    selected = field(
        "pilih",
        "Pilih hasil pratinjau untuk diterapkan",
        "multiple",
        [],
        required=True,
        choices=choices,
    )
    selected["encoding"] = "csv"
    upload = field("berkas", "Berkas pratinjau yang sama", "file", required=True)
    upload.update(
        disabled=True,
        help=(
            "Berkas pratinjau dipertahankan selama layar ini terbuka. "
            "Untuk mengganti berkas, lakukan pratinjau ulang."
        ),
    )
    fields.extend([selected, upload])
    form = _action_form("Terapkan baris yang dipilih", path, fields)
    form["reuse_files"] = True
    data["native_actions"] = [form]


HANDLERS = {
    "operasi-tasks": _task_forms,
    "operasi-task": _task_forms,
    "operasi-sos": _sos_forms,
    "operasi-leave-requests": _leave_forms,
    "operasi-daily-report": _daily_forms,
    "operasi-daily-report-action": _daily_forms,
    "operasi-tickets": _ticket_forms,
    "operasi-ticket-action": _ticket_forms,
    "operasi-geotech": _geotech_forms,
    "operasi-geotech-point": _geotech_forms,
    "operasi-geotech-action": _geotech_forms,
    "operasi-geotech-photo": _geotech_forms,
}
SPECIAL = {
    "operasi-daily-reports",
    "operasi-approvals",
    "operasi-activities",
    "operasi-plot-import",
    "operasi-geotech-import",
}
# Rows that open a page of their own, and the record behind such a page.
ROW_PAGES = {
    "operasi-tasks": ("results", "operasi-task"),
    "operasi-residents": ("results", "operasi-resident"),
    "operasi-structure": ("results", "operasi-korwil-detail"),
    "operasi-home": ("korwils", "operasi-korwil-detail"),
    "operasi-geotech": ("rows", "operasi-geotech-point"),
}
RECORDS = {
    "operasi-task": "admin:asetlahan_task_change",
    "operasi-resident": "admin:operasi_resident_change",
    "operasi-geotech-point": "admin:operasi_geotechpoint_change",
}


def _rows(data):
    rows = data.get("results", data.get("rows"))
    return rows if isinstance(rows, list) else [data]


def decorate(request, response, name, target, blocks=False):
    import json

    from django.http import JsonResponse

    handled = name in HANDLERS or name in SPECIAL
    if response.status_code not in (200, 201) or not (handled or blocks):
        return response
    data = json.loads(response.content)
    if not isinstance(data, dict):
        return response
    if name in SPECIAL:
        _decorate_special(request, data, name, target)
    elif name in HANDLERS:
        for row in _rows(data):
            if isinstance(row, dict) and "id" in row:
                row["native_actions"] = HANDLERS[name](request.user, row)
    if blocks and "features" not in data:
        data = _as_blocks(request, data, name)
    return JsonResponse(data, status=response.status_code)


def _as_blocks(request, data, name):
    """The answer as a native screen, or one sentence when a form was saved."""
    from django.urls import reverse

    from users.mobile_results import confirmation, present
    from users.mobile_targets import native_target, reachable

    if request.method == "POST" and (text := confirmation(name, data)):
        return {"detail": text}
    if name in ROW_PAGES:
        key, route = ROW_PAGES[name]
        for row in data.get(key, []):
            _detail(row, route, "Buka")
    if name == "operasi-korwil-detail" and request.user.has_perm(
        "operasi.view_resident"
    ):
        for rows in data.get("residents", {}).values():
            for row in rows:
                _detail(row, "operasi-resident", "Buka")
    if name in RECORDS and "id" in data:
        path = reverse(RECORDS[name], args=[data["id"]])
        if reachable(request, path):
            data["native_open"] = native_target(request, path)
    return {"blocks": present(name, data)}


def _decorate_special(request, data, name, target):
    if name in {"operasi-plot-import", "operasi-geotech-import"}:
        if _import_rows(data) and request.data.get("tahap") != "terapkan":
            _import_confirmation(request, data, target)
    elif name == "operasi-daily-reports":
        _daily_list(data)
    elif name == "operasi-approvals":
        for row in data.get("pending", []):
            _approval_actions(request.user, row)
        data["results"] = data.get("pending", []) + data.get("history", [])
    elif name == "operasi-activities":
        leads = _led_korwils(request.user)
        for row in data.get("results", []):
            row["can_verify"] = not row.get("verified") and (
                leads is None or row.get("korwil") in leads
            )
            row["native_actions"] = _activity_forms(request.user, row)


def _led_korwils(user):
    """Korwil codes whose reports this user verifies; ``None`` for all."""
    from asetlahan import scope
    from operasi.models import Korwil

    if not user.has_perm("operasi.change_activity"):
        return set()
    if scope.sees_all(user):
        return None
    return set(Korwil.objects.filter(coordinator=user).values_list("code", flat=True))
