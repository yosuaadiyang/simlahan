"""Command center answers as the same semantic blocks the service pages use.

The command center API returns plain data for its own web map. The native apps
ask for ``blok=1`` and get ``blocks`` next to that data: cards, figures, charts
and steps they draw with their own components. Older apps never ask for it and
keep reading the plain data.

Links may carry three extra targets besides the ones of a service page:
``read`` (another command center answer), ``command`` (a form, whole) and
``panorama`` (a 360 degree photo).
"""

from datetime import date, datetime

from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime

from users.mobile_blocks import tone_of
from users.mobile_labels import HIDDEN, LABELS

STAGE_TONES = {
    "ditugaskan": "neutral",
    "dikerjakan": "info",
    "dilaporkan": "info",
    "terkendala": "warning",
    "revisi": "warning",
    "selesai": "success",
    "dibatalkan": "danger",
}
TICKET_TONES = {
    "baru": "info",
    "diproses": "warning",
    "selesai": "success",
    "ditolak": "danger",
}
LEVEL_TONES = {"kritis": "danger", "tinggi": "danger", "sedang": "warning"}
FEED_ICONS = {"sos": "sos", "tugas": "centang", "laporan": "surat"}
MAP_POINTS = 500
MAX_ROWS = 300
STANCES = (
    ("mendukung", "Mendukung", "#1a7f37"),
    ("netral", "Netral", "#bf8700"),
    ("menolak", "Menolak", "#cf222e"),
    ("belum", "Belum diketahui", "#8c959f"),
)


# ---------------------------------------------------------------- Writing values
def label_of(key):
    return LABELS.get(key) or key.replace("_", " ").capitalize()


def number(value):
    """1234.5 becomes "1.234,5"; whole numbers lose their decimals."""
    places = 0 if float(value) == int(value) else 2 if abs(value) < 10 else 1
    text = f"{value:,.{places}f}"
    if places:
        text = text.rstrip("0").rstrip(".")
    return text.replace(",", "_").replace(".", ",").replace("_", ".")


def _moment(value):
    if isinstance(value, datetime):
        return timezone.localtime(value).strftime("%d-%m-%Y %H:%M")
    return value.strftime("%d-%m-%Y")


def written(value):
    """Any JSON value the way a reader expects it; empty for nothing."""
    if value is None or value == "":
        return ""
    if isinstance(value, bool):
        return "Ya" if value else "Tidak"
    if isinstance(value, (int, float)):
        return number(value)
    if isinstance(value, (datetime, date)):
        return _moment(value)
    text = str(value)
    if len(text) == 10 and text[4:5] == "-":
        day = parse_date(text)
        return _moment(day) if day else text
    if len(text) > 15 and text[10:11] == "T":
        moment = parse_datetime(text)
        return _moment(moment) if moment and timezone.is_aware(moment) else text
    return text


def percent(value):
    return "" if value is None else f"{number(value)}%"


def facts_of(pairs):
    """``[(label, value)]`` without the empty ones."""
    return [
        {"label": label, "value": text}
        for label, value in pairs
        if (text := written(value))
    ]


def badge(text, tone=None, key=""):
    if not text:
        return None
    return {"text": str(text), "tone": tone or tone_of(key, text)}


def item(title, **parts):
    """One list entry; empty parts are left out."""
    entry = {"title": str(title or "")}
    entry.update({key: value for key, value in parts.items() if value})
    return entry


def listing(items, empty="Belum ada data.", limit=0):
    block = {"type": "list", "items": items[:MAX_ROWS], "empty": empty}
    if limit and len(items) > limit:
        block["limit"] = limit
    return block


def section(title, *blocks, **parts):
    return {
        "type": "section",
        "title": title,
        "blocks": [block for block in blocks if block],
        **{key: value for key, value in parts.items() if value},
    }


def stats(pairs):
    items = [
        {"label": label, "value": written(value) if value != 0 else "0"}
        for label, value in pairs
        if value is not None and value != ""
    ]
    return {"type": "stats", "items": items} if items else None


def bars(rows):
    """``[(label, count, color)]`` as shares of the total."""
    total = sum(count or 0 for _, count, _ in rows)
    if not total:
        return None
    return {
        "type": "bars",
        "items": [
            {
                "label": label,
                "value": number(count or 0),
                "percent": round((count or 0) * 100 / total),
                **({"color": color} if color else {}),
            }
            for label, count, color in rows
        ],
    }


def chart(title, unit, rows, series, label="date", line=False, full=None):
    """A chart block, or ``None`` while there is nothing to draw.

    ``series`` is ``[(key, label)]`` or ``[(key, label, color)]``.
    """
    points = [
        {
            "label": written(row.get(label)),
            "series": name,
            "value": row[key],
            **({"color": color[0]} if color else {}),
        }
        for row in rows
        for key, name, *color in series
        if row.get(key) is not None
    ]
    if not points or not any(point["value"] for point in points):
        return None
    block = {"type": "chart", "title": title, "unit": unit, "points": points}
    if line:
        block["line"] = True
    if full:
        block["full"] = full
    return block


# ---------------------------------------------------------------- Links
def file_link(path, label):
    return {"label": label, "path": path, "download": True}


def form_links(row):
    """The actions the server allows on this row."""
    links = []
    for form in row.get("native_actions", []):
        title = form["title"]
        tone = tone_of("", title)
        link = {"label": title, "command": form}
        if tone == "danger":
            link["style"] = "danger"
        elif not links:
            link["style"] = "primary"
        links.append(link)
    return links


def read_of(row):
    """Where a row opens: its own command center page."""
    details = row.get("native_details") or []
    return details[0]["path"] if details else ""


def _feature(row, title, color):
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [row["lng"], row["lat"]]},
        "properties": {"title": str(title), "color": color or "#1d82f5"},
    }


def map_of(rows, title, label="Lihat di peta", color=None):
    """One map with every row that has a position."""
    points = [
        _feature(row, title(row), row.get("color") or color)
        for row in rows
        if row.get("lat") is not None and row.get("lng") is not None
    ][:MAP_POINTS]
    if not points:
        return None
    geometry = {"type": "FeatureCollection", "features": points}
    return {"type": "map", "label": label, "geometry": geometry}


def _photos(urls):
    return [
        {"type": "image", "path": url, "label": f"Foto {index}"}
        for index, url in enumerate(urls, 1)
    ]


# ---------------------------------------------------------------- Daily work
def _shift(row):
    """One attendance day as facts."""
    return facts_of(
        [
            ("Masuk", _clock(row.get("check_in_at"))),
            ("Pulang", _clock(row.get("check_out_at"))),
            ("Lama", _duration(row.get("worked_minutes"))),
        ]
    )


def _clock(value):
    moment = parse_datetime(value) if value else None
    return timezone.localtime(moment).strftime("%H:%M") if moment else ""


def _duration(minutes):
    if not minutes:
        return ""
    hours, rest = divmod(int(minutes), 60)
    return f"{hours} jam {rest} menit" if hours else f"{rest} menit"


def _attendance_item(row):
    notes = [row.get("note")]
    if row.get("check_in_in_area") is False:
        notes.append("Absen masuk di luar wilayah kerja")
    if row.get("missing_checkout"):
        notes.append("Belum absen pulang")
    return item(
        written(row["date"]),
        subtitle=" · ".join(note for note in notes if note),
        badge=badge(row.get("status_label"), key=row.get("status")),
        facts=_shift(row),
    )


def attendance(data):
    today = data.get("today")
    blocks = []
    if today:
        blocks.append(section("Hari ini", listing([_attendance_item(today)])))
    elif "today" in data:
        text = "Anda belum absen hari ini."
        blocks.append({"type": "notice", "tone": "warning", "text": text})
    elif "id" in data:
        return [listing([_attendance_item(data)])]
    history = [_attendance_item(row) for row in data.get("history", [])]
    empty = "Riwayat absensi tampil di sini setelah absen pertama."
    return [*blocks, section("Riwayat", listing(history, empty))]


def task_item(row):
    late = row.get("overdue")
    return item(
        row["title"],
        overline=row.get("number"),
        subtitle=row.get("description", "")[:160],
        badge=badge(row.get("stage_label"), STAGE_TONES.get(row.get("stage"))),
        facts=facts_of(
            [
                ("Tenggat", row.get("due_date")),
                ("Prioritas", row.get("priority_label")),
                ("Korwil", row.get("korwil")),
                ("Petugas", row.get("assignee")),
                ("Poin", row.get("points") or None),
            ]
        ),
        chips=[{"text": "Lewat tenggat", "tone": "danger"}] if late else [],
        percent=row.get("progress"),
        read=read_of(row),
        actions=[] if read_of(row) else form_links(row),
    )


def tasks(data):
    rows = data["results"]
    mine = [row for row in rows if row.get("mine")]
    others = [row for row in rows if not row.get("mine")]
    empty = "Tidak ada tugas terbuka."
    if not mine:
        return [listing([task_item(row) for row in rows], empty)]
    blocks = [section("Tugas saya", listing([task_item(row) for row in mine]))]
    if others:
        blocks.append(
            section("Tugas lainnya", listing([task_item(row) for row in others]))
        )
    return blocks


def _events(rows):
    """A history as a timeline."""
    steps = []
    for row in rows:
        who = " · ".join(
            part for part in (row.get("by"), written(row.get("at"))) if part
        )
        to = f"kepada {row['to']}" if row.get("to") else ""
        text = "\n".join(part for part in (who, to, row.get("note")) if part)
        steps.append({"title": row.get("label") or "", "text": text})
    if not steps:
        return None
    return section("Riwayat", {"type": "steps", "variant": "timeline", "items": steps})


def _actions(row):
    links = form_links(row)
    if row.get("native_open"):
        links.append({"label": "Buka data lengkap", "open": row["native_open"]})
    return {"type": "actions", "items": links} if links else None


def _facts(pairs):
    items = facts_of(pairs)
    return {"type": "facts", "items": items} if items else None


def _states(*states):
    """The first block of one record: the screen already shows its title."""
    items = [state for state in states if state]
    return {"type": "chips", "items": items} if items else None


def _progress(value):
    return {"type": "progress", "percent": value} if value else None


def task(data):
    blocks = [
        _states(
            badge(data.get("stage_label"), STAGE_TONES.get(data.get("stage"))),
            badge("Lewat tenggat", "danger") if data.get("overdue") else None,
        ),
        {"type": "text", "text": data["description"]} if data["description"] else None,
        _progress(data.get("progress")),
        _actions(data),
        _facts(
            [
                ("Nomor", data.get("number")),
                ("Tenggat", data.get("due_date")),
                ("Prioritas", data.get("priority_label")),
                ("Korwil", data.get("korwil")),
                ("Petugas", data.get("assignee")),
                ("Poin", data.get("points") or None),
                ("Pemberi tugas", data.get("giver")),
                ("Jenis kegiatan", data.get("activity_label")),
                ("Kontributor", ", ".join(data.get("contributors", []))),
            ]
        ),
    ]
    awarded = [
        item(row["name"], subtitle=row["role"], badge=badge(row["points"], "info"))
        for row in data.get("points_awarded", [])
    ]
    if awarded:
        blocks.append(section("Poin", listing(awarded)))
    blocks.append(_events(data.get("events", [])))
    photos = [row["photo"] for row in data.get("events", []) if row.get("photo")]
    return [*blocks, *_photos(photos)]


def activity_item(row):
    chips = (
        [{"text": "Terverifikasi", "tone": "success"}] if row.get("verified") else []
    )
    if row.get("impact_pending"):
        chips.append({"text": "Dampak belum dikonfirmasi", "tone": "warning"})
    files = [
        file_link(url, f"Foto {index}")
        for index, url in enumerate(row.get("photos", []), 1)
    ]
    if row.get("voice"):
        files.append(file_link(row["voice"], "Catatan suara"))
    return item(
        row["title"],
        overline=" · ".join(
            part for part in (row.get("type_label"), row.get("number")) if part
        ),
        subtitle=row.get("description", "")[:200],
        facts=facts_of(
            [
                ("", row.get("started_at") or row.get("at")),
                ("Oleh", row.get("reporter") or row.get("by")),
                ("Korwil", row.get("korwil")),
                ("Poin", row.get("points")),
                ("Warga", row.get("residents") or None),
                ("Dampak", row.get("impact_label")),
            ]
        ),
        chips=chips,
        actions=[*form_links(row), *files],
    )


def activities(data):
    rows = data["results"]
    return [
        map_of(rows, lambda row: row["title"], "Lokasi kegiatan", "#1a7f37"),
        listing(
            [activity_item(row) for row in rows],
            "Kegiatan yang Anda laporkan tampil di sini.",
        ),
    ]


def report_item(row):
    return item(
        row.get("author") or row.get("number"),
        overline=written(row.get("date")),
        subtitle=row.get("excerpt", "")[:160],
        badge=badge(row.get("status_label"), key=row.get("status")),
        facts=facts_of(
            [("Korwil", row.get("korwil")), ("Dikembalikan", row.get("return_note"))]
        ),
        read=read_of(row),
    )


def daily_reports(data):
    boss = data.get("supervisor") or {}
    blocks = [_facts([("Atasan", boss.get("name")), ("Jabatan", data.get("position"))])]
    groups = (
        ("revisions", "Perlu diperbaiki"),
        ("inbox", "Kotak masuk"),
        ("sent", "Terkirim"),
    )
    for key, title in groups:
        rows = [report_item(row) for row in data.get(key, [])]
        if rows:
            blocks.append(section(title, listing(rows)))
    waiting = [activity_item(row) for row in data.get("activities", [])]
    title = "Kegiatan yang belum dilaporkan"
    empty = "Semua kegiatan sudah masuk laporan harian."
    return [*blocks, section(title, listing(waiting, empty, limit=5))]


def daily_report(data):
    blocks = [
        _states(badge(data.get("status_label"), key=data.get("status"))),
        {"type": "text", "text": data["content"]} if data.get("content") else None,
        _actions(data),
        _facts(
            [
                ("Dikembalikan", data.get("return_note")),
                ("Tanggal", data.get("date")),
                ("Nomor", data.get("number")),
                ("Korwil", data.get("korwil")),
                ("Penerima", data.get("recipient")),
                ("Posisi", data.get("position")),
                ("Dikirim", data.get("sent_at")),
                ("Disusun dengan bantuan AI", data.get("ai_generated") or None),
            ]
        ),
    ]
    files = [file_link(f["url"], f["name"]) for f in data.get("attachments", [])]
    if files:
        blocks.append(section("Lampiran", {"type": "links", "items": files}))
    work = [activity_item(row) for row in data.get("activities", [])]
    if work:
        blocks.append(section("Kegiatan", listing(work, limit=5)))
    sources = [report_item(row) for row in data.get("sources", [])]
    if sources:
        blocks.append(section("Disusun dari laporan", listing(sources, limit=5)))
    return [*blocks, _events(data.get("events", []))]


def report_trace(data):
    rows = [
        item(
            row["author"],
            overline=f"{written(row['date'])} · {row['number']}",
            subtitle=" → ".join(row["steps"]),
            badge=badge(row["position"], "success" if row["done"] else "info"),
        )
        for row in data["results"]
    ]
    return [listing(rows, "Belum ada laporan harian dalam 14 hari terakhir.")]


def _approval_item(row):
    return item(
        row["title"],
        overline=row.get("kind_label"),
        subtitle=row.get("sub"),
        facts=facts_of([("", row.get("at"))]),
        read=read_of(row),
        actions=form_links(row),
    )


def approvals(data):
    waiting = [_approval_item(row) for row in data.get("pending", [])]
    done = [_approval_item(row) for row in data.get("history", [])]
    blocks = [listing(waiting, "Tidak ada yang menunggu persetujuan Anda.")]
    if done:
        blocks.append(section("Sudah diputuskan", listing(done, limit=5)))
    return blocks


def leave_requests(data):
    rows = [
        item(
            row.get("user"),
            overline=written(row["date"]),
            subtitle=row.get("note"),
            badge=badge(row.get("status_label"), key=row.get("approval")),
            facts=facts_of([("", row.get("korwil"))]),
            actions=[
                *form_links(row),
                *(
                    [file_link(row["attachment"], "Lampiran")]
                    if row.get("attachment")
                    else []
                ),
            ],
        )
        for row in data.get("results", [data])
    ]
    return [listing(rows, "Tidak ada izin yang menunggu persetujuan.")]


# ---------------------------------------------------------------- Area
RESIDENT_CHOICES = {
    "stance": "stance",
    "land": "land_status",
    "rtrw": "rtrw_status",
    "zone": "rtrw_zone",
    "relocation": "relocation_choice",
    "gender": "gender",
    "residency": "residency_status",
    "cultivation": "cultivation_status",
}


def _choice_labels():
    """``{"stance": {"netral": "Netral"}}`` from the resident model."""
    from operasi.models import Resident

    return {
        key: {
            str(value): str(text)
            for value, text in Resident._meta.get_field(column).choices
        }
        for key, column in RESIDENT_CHOICES.items()
    }


def _stance(row, labels):
    text = str(labels.get("stance", {}).get(row.get("stance"), ""))
    return badge(text, _stance_tone(row.get("stance")))


def _address(row):
    return ", ".join(part for part in (row.get("address"), row.get("village")) if part)


def _resident_item(row, labels):
    return item(
        row["name"],
        overline=row.get("number"),
        subtitle=_address(row),
        badge=_stance(row, labels),
        facts=facts_of(
            [
                ("Korwil", row.get("korwil")),
                ("Anggota", row.get("members")),
                ("Dikunjungi", row.get("last_visited")),
            ]
        ),
        read=read_of(row),
    )


def _stance_tone(value):
    return {"mendukung": "success", "menolak": "danger", "netral": "warning"}.get(
        value, "neutral"
    )


def residents(data):
    rows = data["results"]
    labels = _choice_labels()
    return [
        map_of(rows, lambda row: row["name"], "Peta warga", "#0b5fcc"),
        listing(
            [_resident_item(row, labels) for row in rows],
            "Belum ada data warga di wilayah Anda.",
        ),
    ]


RESIDENT_FACTS = (
    "phone",
    "members",
    "gender",
    "age",
    "occupation",
    "origin",
    "years_living",
    "residency",
    "spouse_name",
    "spouse_occupation",
    "child_count",
    "children_detail",
)
LAND_FACTS = (
    "land",
    "land_area_m2",
    "cultivation",
    "land_condition",
    "rtrw",
    "zone",
    "relocation",
)


def resident(data):
    labels = _choice_labels()

    def pairs(names):
        for name in names:
            value = data.get(name)
            yield label_of(name), labels.get(name, {}).get(str(value), value)

    blocks = [_states(_stance(data, labels)), _actions(data)]
    if data.get("note"):
        blocks.append({"type": "text", "text": data["note"], "style": "muted"})
    blocks += [
        _facts(
            [
                ("Nomor", data.get("number")),
                ("Alamat", _address(data)),
                ("Korwil", data.get("korwil")),
                ("Dikunjungi", data.get("last_visited")),
            ]
        ),
        map_of([data], lambda row: row["name"], "Lokasi rumah", "#0b5fcc"),
    ]
    people, land = _facts(pairs(RESIDENT_FACTS)), _facts(pairs(LAND_FACTS))
    blocks += [
        section("Keluarga", people) if people else None,
        section("Lahan & relokasi", land) if land else None,
    ]
    changes = [
        {"label": f"{row['from']} → {row['to']}", "by": row["by"], "at": row["at"]}
        for row in data.get("history", [])
    ]
    work = [activity_item(row) for row in data.get("activities", [])]
    if work:
        blocks.append(section("Kegiatan", listing(work, limit=5)))
    return [*blocks, _events(changes)]


def _shares(data):
    """Support of the residents, with one colour per stance everywhere."""
    return bars([(name, data.get(key), color) for key, name, color in STANCES])


def _support_trend(rows):
    keys = ("pro_pct", "neutral_pct", "contra_pct")
    series = [(key, *stance[1:]) for key, stance in zip(keys, STANCES)]
    return chart("Tren dukungan", "%", rows, series, line=True, full=100)


def _area_figures(counts, **extra):
    return stats(
        [
            ("Warga terdata", counts.get("total")),
            ("Mendukung", percent(counts.get("pro_pct"))),
            ("Sesuai RTRW", percent(counts.get("rtrw_pct"))),
            ("Lahan sudah dilepas", percent(counts.get("released_pct"))),
            *extra.items(),
        ]
    )


def _korwil_item(row):
    visited = (
        f"{number(row.get('residents') or 0)} dari {number(row.get('target') or 0)}"
    )
    return item(
        f"Korwil {row['code']} · {row['name']}",
        color=row.get("color"),
        subtitle=row.get("coordinator"),
        facts=facts_of(
            [
                ("Warga", visited),
                ("Mendukung", percent(row.get("pro_pct"))),
                ("Kegiatan 7 hari", row.get("activities_week") or None),
            ]
        ),
        percent=row.get("target_pct"),
        read=read_of(row),
    )


def area_summary(data):
    soil = [(row["label"], row["count"], None) for row in data.get("soil", [])]
    blocks = [_area_figures(data["counts"])]
    shares = _shares(data.get("stances", {}))
    if shares:
        blocks.append(section("Sikap warga", shares, _support_trend(data["trend"])))
    rows = [_korwil_item(row) for row in data.get("korwils", [])]
    blocks.append(section("Per Korwil", listing(rows, limit=6)))
    if bars(soil):
        blocks.append(section("Hasil uji tanah", bars(soil)))
    return blocks


def korwil(data):
    blocks = [
        _area_figures(
            data["counts"], **{"Kegiatan bulan ini": data.get("activities_month")}
        ),
        _facts(
            [("Koordinator", data.get("coordinator")), ("Kampung", data["villages"])]
        ),
    ]
    shares = _shares(data.get("stances", {}))
    if shares:
        blocks.append(section("Sikap warga", shares, _support_trend(data["trend"])))
    people = [
        item(
            row["name"],
            subtitle=row.get("position") or row.get("role"),
            badge=badge(f"Nilai {row['grade']}", "info") if row.get("grade") else None,
            facts=facts_of(
                [
                    ("Skor", row.get("score")),
                    ("Kehadiran", percent(row.get("attendance_pct"))),
                    ("Warga dikunjungi", row.get("residents_visited")),
                ]
            ),
        )
        for row in data.get("members", [])
    ]
    blocks.append(section("Anggota", listing(people, limit=5)))
    for key, name, color in STANCES:
        rows = data.get("residents", {}).get(key, [])
        entries = [
            item(
                row["name"],
                color=color,
                subtitle=row.get("village"),
                facts=facts_of([("Dikunjungi", row.get("last_visited"))]),
                read=read_of(row),
            )
            for row in rows
        ]
        if entries:
            title = f"{name} ({len(entries)})"
            blocks.append(
                {"type": "disclosure", "title": title, "blocks": [listing(entries)]}
            )
    recent = [activity_item(row) for row in data.get("recent", [])]
    return [*blocks, section("Kegiatan terbaru", listing(recent, limit=5))]


def geotech_item(row):
    return item(
        row["code"],
        overline=" · ".join(
            part for part in (row.get("method_label"), row.get("area")) if part
        ),
        subtitle=row.get("obstacle"),
        badge=badge(row.get("status_label"), _work_tone(row.get("status"))),
        facts=facts_of(
            [
                ("Korwil", row.get("korwil")),
                ("Batch", row.get("batch")),
                ("Survei", row.get("survey_label")),
                ("Sosial", row.get("social_label")),
            ]
        ),
        percent=row.get("progress"),
        read=read_of(row),
    )


def _work_tone(value):
    return {"selesai": "success", "proses": "info", "terhenti": "danger"}.get(
        value, "neutral"
    )


def geotech(data):
    summary = data["summary"]
    shares = [(s["label"], s["count"], s["color"]) for s in summary["status"]]
    rows = data["rows"]
    return [
        stats(
            [
                ("Titik uji", summary["total"]),
                ("Selesai", percent(summary["done_pct"])),
                ("Sudah disurvei", summary["surveyed"]),
                ("Isu sosial", summary["social_issue"]),
            ]
        ),
        bars(shares),
        map_of(rows, lambda row: row["code"], "Peta titik uji"),
        section(
            "Titik uji",
            listing([geotech_item(row) for row in rows], "Belum ada titik uji."),
        ),
    ]


def geotech_point(data):
    names = ("segment_label", "zone", "landowner", "access", "started_on")
    more = ("finished_on", "survey_note", "work_note", "recommendation")
    changes = [
        {
            "label": f"{row['field']}: {written(row['new']) or 'dikosongkan'}",
            "by": row["by"],
            "at": row["at"],
            "note": row["note"],
        }
        for row in data.get("history", [])
    ]
    return [
        _states(badge(data.get("status_label"), _work_tone(data.get("status")))),
        _progress(data.get("progress")),
        _actions(data),
        _facts(
            [
                ("Kendala", data.get("obstacle")),
                ("Metode", data.get("method_label")),
                ("Area", data.get("area")),
                ("Korwil", data.get("korwil")),
                ("Batch", data.get("batch")),
                ("Survei", data.get("survey_label")),
                ("Sosial", data.get("social_label")),
                *((label_of(name), data.get(name)) for name in (*names, *more)),
            ]
        ),
        map_of([data], lambda row: row["code"], "Lokasi titik"),
        *_photos([row["url"] for row in data.get("photos", [])]),
        _events(changes),
    ]


def site_photos(data):
    rows = [
        item(
            row["title"],
            overline=written(row.get("captured_on")),
            subtitle=row.get("note"),
            icon="foto",
            facts=facts_of(
                [("Korwil", row.get("korwil")), ("Oleh", row.get("uploaded_by"))]
            ),
            panorama=row.get("url"),
        )
        for row in data["photos"]
    ]
    return [
        map_of(data["photos"], lambda row: row["title"], "Lokasi foto", "#0ea5e9"),
        listing(rows, "Belum ada foto 360°."),
    ]


def rtrw_audit(data):
    counts, labels = data["counts"], data["labels"]
    tones = {"sesuai": "success", "beda": "danger"}
    groups = []
    for key, label in labels.items():
        rows = [row for row in data["rows"] if row["category"] == key]
        entries = [
            item(
                row["name"],
                overline=row["number"],
                facts=facts_of(
                    [
                        ("Korwil", row["korwil"]),
                        ("Tercatat", row["recorded"]),
                        ("Terdeteksi", row["detected"]),
                    ]
                ),
                badge=badge(label, tones.get(key, "neutral")),
            )
            for row in rows
        ]
        if entries:
            title = f"{label} ({len(entries)})"
            groups.append(
                {"type": "disclosure", "title": title, "blocks": [listing(entries)]}
            )
    shares = [(label, counts.get(key), None) for key, label in labels.items()]
    source = ", ".join(data.get("layers", []))
    note = f"Dibandingkan dengan lapisan: {source}." if source else ""
    return [
        {"type": "text", "text": note, "style": "muted"} if note else None,
        bars(shares),
        *groups,
    ]


def overlap(data):
    if "pairs" not in data:
        rows = [item(row["name"]) for row in data.get("sources", [])]
        return [listing(rows, "Belum ada lapisan untuk dibandingkan.")]
    shapes = [
        {
            "type": "Feature",
            "geometry": row["geometry"],
            "properties": {"title": f"{row['a']} / {row['b']}", "color": "#cf222e"},
        }
        for row in data["pairs"]
    ]
    rows = [
        item(
            row["a"],
            subtitle=f"Bertampalan dengan {row['b']}",
            badge=badge(f"{number(row['area_ha'])} ha", "danger"),
        )
        for row in data["pairs"]
    ]
    first, second = data["a"], data["b"]
    return [
        stats(
            [
                ("Luas bertampalan", f"{number(data['overlap_ha'])} ha"),
                (first["name"], f"{number(first['area_ha'])} ha"),
                (second["name"], f"{number(second['area_ha'])} ha"),
            ]
        ),
        (
            {
                "type": "map",
                "label": "Lihat bagian yang bertampalan",
                "geometry": {"type": "FeatureCollection", "features": shapes},
                "tone": "danger",
            }
            if shapes
            else None
        ),
        listing(rows, "Kedua lapisan tidak bertampalan."),
    ]


def anomalies(data):
    blocks = []
    for row in data["anomalies"]:
        entries = [
            item(entry["label"], subtitle=entry.get("detail")) for entry in row["items"]
        ]
        level = badge(row["level"].capitalize(), LEVEL_TONES.get(row["level"]))
        blocks.append(section(row["title"], listing(entries, limit=3), badge=level))
    if not blocks:
        text = "Tidak ada anomali. Semua Korwil berjalan normal."
        blocks.append({"type": "notice", "tone": "success", "text": text})
    risks = [
        item(
            f"Korwil {row['code']} · {row['name']}",
            subtitle=f"{percent(row['contra_pct']) or '0%'} menolak "
            f"dari {number(row['known'])} warga yang bersikap",
            badge=badge(
                f"Risiko {row['level']}", LEVEL_TONES.get(row["level"], "success")
            ),
        )
        for row in data.get("risks", [])
    ]
    if risks:
        blocks.append(section("Risiko per Korwil", listing(risks, limit=6)))
    checked = f"Diperiksa {written(data['checked_at'])}."
    return [*blocks, {"type": "text", "text": checked, "style": "muted"}]


# ---------------------------------------------------------------- Team
def performance(data):
    me, detail = data.get("me") or data, data.get("detail") or {}
    blocks = [
        stats(
            [
                ("Skor", me.get("score")),
                ("Nilai", me.get("grade")),
                ("Kehadiran", percent(me.get("attendance_pct"))),
                ("Tepat waktu", percent(me.get("on_time_pct"))),
                ("Kegiatan", me.get("activity_count")),
                ("Warga dikunjungi", me.get("residents_visited")),
                ("Tugas selesai", me.get("tasks_completed")),
                ("Tugas terlambat", me.get("tasks_overdue")),
            ]
        )
    ]
    daily = detail.get("daily", [])
    short = len(daily) <= 62
    rows, label = (daily, "date") if short else (detail.get("weekly", []), "start")
    blocks += [
        chart("Kegiatan", "kegiatan", rows, [("activities", "Kegiatan")], label),
        chart("Poin usaha", "poin", rows, [("points", "Poin")], label),
    ]
    profile = [
        {
            "label": row["label"],
            "value": percent(row["value"]),
            "percent": min(round(row["value"] or 0), 100),
        }
        for row in detail.get("radar", [])
    ]
    if profile:
        blocks.append(section("Profil kinerja", {"type": "bars", "items": profile}))
    team = [_rank_item(row) for row in data.get("team", [])]
    if len(team) > 1:
        blocks.append(section("Tim", listing(team, limit=10)))
    recent = [activity_item(row) for row in detail.get("recent", [])]
    if recent:
        blocks.append(section("Kegiatan terakhir", listing(recent, limit=5)))
    return blocks


def _rank_item(row, badges=None):
    earned = [(badges or {}).get(key) for key in row.get("badges", [])]
    return item(
        f"{row['rank']}. {row['user']}" if row.get("rank") else row["user"],
        subtitle=row.get("tier_label"),
        badge=badge(f"Nilai {row['grade']}", "info") if row.get("grade") else None,
        facts=facts_of(
            [
                ("Skor", row.get("score")),
                ("Kehadiran", percent(row.get("attendance_pct"))),
                ("Kegiatan", row.get("activity_count")),
                ("Warga", row.get("residents_visited")),
            ]
        ),
        chips=[
            {"text": f"{one['icon']} {one['label']}", "tone": "success"}
            for one in earned
            if one
        ],
    )


def leaderboard(data):
    rows = [_rank_item(row, data.get("badges")) for row in data["results"]]
    period = f"{written(data['start'])} sampai {written(data['end'])}"
    return [
        {"type": "text", "text": period, "style": "muted"},
        stats([("Peserta", data["count"]), ("Rata-rata skor", data["average"])]),
        listing(rows, "Belum ada penilaian pada periode ini."),
    ]


def structure(data):
    rows = []
    for row in data["results"]:
        names = ", ".join(member["name"] for member in row["members"])
        rows.append(
            item(
                f"Korwil {row['code']} · {row['name']}",
                color=row.get("color"),
                subtitle=f"Anggota: {names}" if names else "Belum ada anggota",
                facts=facts_of([("Koordinator", row.get("coordinator"))]),
                read=read_of(row),
            )
        )
    return [listing(rows, "Belum ada Korwil aktif.")]


def feed(data):
    rows = [
        item(
            row["title"],
            icon=FEED_ICONS.get(row["kind"], "orang"),
            subtitle=row.get("by"),
            facts=facts_of([("", row.get("at")), ("Korwil", row.get("korwil"))]),
        )
        for row in data["results"]
    ]
    return [listing(rows, "Belum ada aktivitas tim.")]


def sos(data):
    rows = data.get("results", [data])
    entries = [
        item(
            row.get("message") or "Butuh bantuan",
            overline=row.get("number"),
            icon="sos",
            badge=badge(
                row.get("status_label"),
                {"aktif": "danger", "ditangani": "warning"}.get(row.get("status")),
                row.get("status"),
            ),
            facts=facts_of(
                [
                    ("Dari", row.get("by")),
                    ("", row.get("at")),
                    ("Korwil", row.get("korwil")),
                    ("Ditangani", row.get("handler")),
                ]
            ),
            actions=form_links(row),
        )
        for row in rows
    ]
    return [
        map_of(rows, lambda row: row.get("by"), "Lokasi SOS", "#cf222e"),
        listing(entries, "Tidak ada SOS aktif."),
    ]


def history(data):
    stance, land = data["stance"], data["land"]
    people = [
        item(
            row["user"],
            facts=facts_of(
                [
                    ("Komsos", row["activities"]),
                    ("Warga baru", row["new"]),
                    ("Berulang", row["repeat"]),
                ]
            ),
        )
        for row in data.get("komsos", [])
    ]
    moves = [
        item(
            row["resident"],
            subtitle=f"{row['old_label']} → {row['new_label']}",
            badge=badge(
                row["direction"].capitalize(),
                {"membaik": "success", "memburuk": "danger"}.get(row["direction"]),
            ),
            facts=facts_of([("", row["at"]), ("Oleh", row["by"])]),
        )
        for row in stance["items"]
    ]
    areas = [
        item(
            row["resident"],
            subtitle=f"{written(row['old']) or '0'} → {written(row['new']) or '0'} m²",
            facts=facts_of([("", row["at"]), ("Oleh", row["by"])]),
        )
        for row in land["items"]
    ]
    period = f"{written(data['start'])} sampai {written(data['end'])}"
    totals = stance["totals"]
    return [
        {"type": "text", "text": period, "style": "muted"},
        stats(
            [
                ("Sikap membaik", totals["membaik"]),
                ("Sikap memburuk", totals["memburuk"]),
                ("Baru teridentifikasi", totals["teridentifikasi"]),
                ("Perubahan luas lahan", f"{number(land['net_m2'])} m²"),
            ]
        ),
        section(
            "Perubahan sikap", listing(moves, "Tidak ada perubahan sikap.", limit=5)
        ),
        section(
            "Perubahan luas lahan",
            listing(areas, "Tidak ada perubahan luas.", limit=5),
        ),
        section("Komsos per petugas", listing(people, "Belum ada komsos.", limit=5)),
    ]


def ticket_item(row):
    return item(
        row["title"],
        overline=" · ".join((row["number"], row["category_label"])),
        subtitle=row.get("description", "")[:200],
        badge=badge(row["status_label"], TICKET_TONES.get(row["status"])),
        facts=facts_of(
            [
                ("Prioritas", row.get("priority_label")),
                ("Dari", row.get("sender")),
                ("", row.get("created_at")),
                ("Tanggapan", row.get("note")),
            ]
        ),
        actions=[
            *form_links(row),
            *(
                [file_link(row["attachment"], "Lampiran")]
                if row.get("attachment")
                else []
            ),
        ],
    )


def tickets(data):
    if "rows" not in data:
        return [listing([ticket_item(data)])]
    shares = [(s["label"], s["count"], s["color"]) for s in data["summary"]["status"]]
    best = [
        item(
            row["name"],
            facts=facts_of(
                [
                    ("Poin", row["points"]),
                    ("Terkirim", row["sent"]),
                    ("Selesai", row["done"]),
                ]
            ),
        )
        for row in data.get("leaderboard", [])
    ]
    rows = [ticket_item(row) for row in data["rows"]]
    blocks = [
        bars(shares),
        section("Tiket", listing(rows, "Belum ada tiket.")),
    ]
    if best:
        blocks.append(section("Pengirim teratas", listing(best, limit=5)))
    return blocks


# ---------------------------------------------------------------- Tools
def answer(data):
    return [{"type": "text", "text": data["answer"]}]


def ocr(data):
    fields = [
        (row.get("label") or row.get("name"), row.get("value"))
        for row in data.get("fields", [])
        if isinstance(row, dict)
    ]
    text = data.get("text") or "Tidak ada teks yang terbaca."
    return [
        _facts([("Jenis dokumen", data.get("type")), *fields]),
        section("Teks", {"type": "text", "text": text}),
    ]


def photo_report(data):
    found = [
        item(
            row["label"],
            color=row["color"],
            subtitle=row.get("note"),
            badge=badge(f"Keyakinan {row['confidence']}", "neutral"),
        )
        for row in data.get("findings", [])
    ]
    advice = [{"text": text} for text in data.get("recommendations", [])]
    return [
        {"type": "text", "text": data["summary"]} if data.get("summary") else None,
        section("Temuan", listing(found, "Tidak ada temuan pada foto ini.")),
        (
            section("Rekomendasi", {"type": "bullets", "items": advice})
            if advice
            else None
        ),
    ]


def satellite(data):
    return [
        (
            {"type": "image", "path": data["image"], "label": "Citra wilayah"}
            if data.get("image")
            else None
        ),
        (
            {"type": "notice", "tone": "warning", "text": data["error"]}
            if data.get("error")
            else None
        ),
        *generic({key: data.get(key) for key in ("summary", "ai")}),
    ]


def import_preview(data):
    """What an import file would change, before anything is saved."""
    rows = data.get("rows") or data.get("items")
    if rows is None:
        return generic(data)
    labels = data.get("labels", {})
    counts = [
        (labels.get(key) or label_of(key), value)
        for key, value in data.get("counts", {}).items()
    ]
    entries = [
        item(
            row.get("name") or row.get("code") or f"Baris {row.get('index', 0) + 1}",
            subtitle=", ".join(str(text) for text in row.get("errors") or []),
            badge=badge(
                labels.get(row.get("action")) or row.get("match_label"),
                "danger" if row.get("errors") else "info",
            ),
            facts=facts_of(
                [
                    ("Pemilik", row.get("owner")),
                    ("Luas (ha)", row.get("area_ha")),
                    ("Korwil", row.get("korwil")),
                ]
            ),
        )
        for row in rows
    ]
    notes = [
        {"type": "notice", "tone": "warning", "text": str(text)}
        for text in data.get("warnings", [])
    ]
    return [
        stats(counts),
        *notes,
        _actions(data),
        listing(entries, "Berkas tidak berisi baris yang bisa dibaca.", limit=20),
    ]


# ---------------------------------------------------------------- Anything else
TITLE_KEYS = ("title", "name", "label", "number", "code", "user", "author", "date")


def _shown(key):
    return not (key in HIDDEN or key.startswith("can_") or key.endswith("_id"))


def _simple(value):
    return not isinstance(value, (dict, list))


def _generic_item(row):
    title_key = next((key for key in TITLE_KEYS if row.get(key)), "")
    pairs = [
        (label_of(key), value)
        for key, value in row.items()
        if key != title_key and _simple(value) and _shown(key)
    ]
    return item(written(row.get(title_key)), facts=facts_of(pairs))


def _generic_list(key, value):
    if all(_simple(entry) for entry in value):
        texts = [{"text": written(entry)} for entry in value if written(entry)]
        return {"type": "bullets", "items": texts} if texts else None
    rows = [_generic_item(row) for row in value if isinstance(row, dict)]
    return listing(rows, limit=10) if rows else None


def generic(data, depth=0):
    """Readable blocks for an answer without a layout of its own."""
    simple = {k: v for k, v in data.items() if _simple(v) and _shown(k)}
    long = {k: v for k, v in simple.items() if len(str(v or "")) > 120}
    blocks = [_facts([(label_of(k), v) for k, v in simple.items() if k not in long])]
    for key, value in long.items():
        blocks.append(section(label_of(key), {"type": "text", "text": str(value)}))
    for key, value in data.items():
        if _simple(value) or not _shown(key) or not value or depth > 3:
            continue
        if isinstance(value, dict):
            inner = [block for block in generic(value, depth + 1) if block]
        else:
            inner = [_generic_list(key, value)]
        if any(inner):
            blocks.append(section(label_of(key), *inner))
    return blocks


LAYOUTS = {
    "operasi-attendance": attendance,
    "operasi-tasks": tasks,
    "operasi-task": task,
    "operasi-activities": activities,
    "operasi-daily-reports": daily_reports,
    "operasi-daily-report": daily_report,
    "operasi-daily-report-action": daily_report,
    "operasi-daily-report-trace": report_trace,
    "operasi-approvals": approvals,
    "operasi-leave-requests": leave_requests,
    "operasi-residents": residents,
    "operasi-resident": resident,
    "operasi-home": area_summary,
    "operasi-korwil-detail": korwil,
    "operasi-geotech": geotech,
    "operasi-geotech-point": geotech_point,
    "operasi-geotech-action": geotech_point,
    "operasi-geotech-photo": geotech_point,
    "operasi-site-photos": site_photos,
    "operasi-rtrw-audit": rtrw_audit,
    "operasi-overlap": overlap,
    "operasi-anomalies": anomalies,
    "operasi-performance": performance,
    "operasi-leaderboard": leaderboard,
    "operasi-structure": structure,
    "operasi-feed": feed,
    "operasi-sos": sos,
    "operasi-history": history,
    "operasi-tickets": tickets,
    "operasi-ticket-action": tickets,
    "operasi-ai-chat": answer,
    "operasi-ocr": ocr,
    "operasi-field-photo-ai": photo_report,
    "operasi-satellite": satellite,
    "operasi-plot-import": import_preview,
    "operasi-geotech-import": import_preview,
}


# What a form answers with besides "saved": these open as a screen.
ANSWERS = {
    "operasi-ai-chat",
    "operasi-ocr",
    "operasi-document-ai",
    "operasi-field-photo-ai",
    "operasi-satellite",
}
IMPORTS = {"operasi-plot-import", "operasi-geotech-import"}
SAVED = {
    "operasi-activities": "Laporan kegiatan terkirim.",
    "operasi-attendance": "Absensi tersimpan.",
    "operasi-daily-reports": "Laporan harian terkirim.",
    "operasi-residents": "Data warga tersimpan.",
    "operasi-soil": "Laporan uji tanah terkirim.",
    "operasi-sos": "SOS terkirim.",
    "operasi-tasks": "Tugas diberikan.",
    "operasi-threat-zones": "Zona ancaman ditandai.",
    "operasi-tickets": "Tiket terkirim.",
}


def _imported(data):
    counts = [
        f"{number(value)} {label_of(key).lower()}"
        for key, value in data.items()
        if isinstance(value, int) and not isinstance(value, bool)
    ]
    return f"Impor selesai: {', '.join(counts)}." if counts else "Impor selesai."


def confirmation(name, data):
    """One sentence for a form that saved something, or "" for a result."""
    if name in IMPORTS:
        return "" if data.get("rows") or data.get("items") else _imported(data)
    if name in ANSWERS:
        return ""
    return str(data.get("detail") or SAVED.get(name) or "Perubahan tersimpan.")


def present(name, data):
    """The blocks of one answer."""
    layout = LAYOUTS.get(name, generic)
    try:
        blocks = layout(data)
    except (KeyError, TypeError, AttributeError):
        # The write form of the same address answers with another shape.
        blocks = generic(data)
    return [block for block in blocks if block]
