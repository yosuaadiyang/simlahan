"""Impor berkas KMZ/KML data spasial Rempang menjadi lapisan peta referensi.

Setiap berkas dikenali dari namanya (atau, bila nama berkas diubah, dari
atribut di dalamnya), lalu disimpan sebagai satu ``MapOverlay`` dengan nama
lapisan, jenis, warna, dan atribut berlabel bahasa Indonesia. Lapisan tata
ruang, kawasan hutan, dan kawasan proyek diberi zona eksplisit (``_zona``)
sehingga audit RTRW, zona bidang, dan skor prioritas di pusat komando memakai
klasifikasi yang benar.

Impor bersifat idempoten: lapisan dicari dari "Sumber data"-nya, dan impor ulang
hanya mengganti objeknya (nama, warna, dan setelan tampil yang diubah di admin
dipertahankan). Nama instansi yang dilarang pada nama/atribut dinetralkan.
"""

import os
import re
import tempfile
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Callable

from django.contrib.gis.gdal.error import GDALException
from django.contrib.gis.geos import GEOSException
from django.db import transaction
from django.utils import timezone

from asetlahan import geo
from asetlahan.enums import OverlayKind
from asetlahan.models import MapOverlay, MapOverlayFeature
from utils.branding import neutralize
from utils.geometry import (
    KML_DRIVERS,
    KML_SYSTEM_FIELDS,
    SpatialFileError,
    description_attributes,
    force_2d,
    kml_attributes,
    kml_from_kmz,
    ogr_feature_geometry,
    ogr_to_geos,
    open_vector_file,
)

MAX_FEATURES = 20000
# Nilai zona disalin dari operasi.enums.RtrwZone (asetlahan tidak bergantung
# pada modul operasi).
ZONE_PROTECTED = "lindung"
ZONE_CULTIVATION = "budi_daya"
ZONE_SPECIAL = "khusus"
ZONE_OTHER = "lainnya"
ZONE_NONE = ""


class PetaRempangError(ValueError):
    pass


# --------------------------------------------------------------------------
# Pembacaan berkas
# --------------------------------------------------------------------------

_GENERIC_LAYER = re.compile(r"^(layer|_?points_?|polygons?|lines?|untitled.*)$", re.I)


def _layer_label(name: str) -> str:
    """Nama kelompok dari nama lapisan KML; "" untuk nama umum ("Layer")."""
    raw = re.sub(r"\s*\(#\d+\)$", "", str(name or "")).strip()
    if _GENERIC_LAYER.match(raw):
        return ""
    label = re.sub(r"^\d{4}-\d{2}-\d{2}\s*", "", raw.replace("_", " "))
    label = re.sub(r"\((gab|gabungan)\)", "", label, flags=re.I)
    return " ".join(label.split())


def _feature_props(feature) -> dict:
    """Atribut placemark; kolom tabel deskripsi (atribut asli ArcGIS)
    diutamakan atas kolom LIBKML karena "Name" di tabel bisa berbeda dari
    label placemark."""
    fields = {name: feature.get(name) for name in feature.fields}
    props = kml_attributes(fields)
    for key, value in description_attributes(fields.get("description")).items():
        if value and key.lower() not in KML_SYSTEM_FIELDS:
            props = {k: v for k, v in props.items() if k.lower() != key.lower()}
            props[key] = value
    return props


def _feature_geometry(ogr_geom, index: int):
    try:
        geom = ogr_to_geos(ogr_geom)
    except (GDALException, GEOSException, ValueError):
        raise SpatialFileError(f"Objek ke-{index}: geometri tidak dapat dibaca.")
    if geom.srid is None:
        geom.srid = 4326
    return force_2d(geom)


def read_layers(data: bytes, filename: str) -> list[tuple[str, dict, object]]:
    """Objek berkas KML/KMZ: (nama kelompok, atribut, geometri WGS 84 2D).

    Nama kelompok = nama folder/lapisan KML; folder bernama umum ("Layer",
    "_Points_") memakai nama kelompok bermakna sebelumnya.
    """
    if filename.lower().endswith(".kmz"):
        data = kml_from_kmz(data)
    rows = []
    with tempfile.TemporaryDirectory() as directory:
        path = os.path.join(directory, "impor.kml")
        with open(path, "wb") as handle:
            handle.write(data)
        try:
            source = open_vector_file(path, KML_DRIVERS)
        except GDALException:
            raise SpatialFileError("Berkas KML tidak dapat dibaca.")
        group = ""
        for layer in source:
            group = _layer_label(layer.name) or group
            for feature in layer:
                ogr_geom = ogr_feature_geometry(feature)
                if ogr_geom is None:
                    continue
                geom = _feature_geometry(ogr_geom, len(rows) + 1)
                rows.append((group, _feature_props(feature), geom))
                if len(rows) > MAX_FEATURES:
                    raise SpatialFileError(
                        f"Maksimal {MAX_FEATURES} objek per berkas; pecah berkasnya."
                    )
    return rows


# --------------------------------------------------------------------------
# Nilai atribut
# --------------------------------------------------------------------------


def _get(props: dict, *keys) -> str:
    lowered = {str(k).lower(): v for k, v in props.items()}
    for key in keys:
        value = lowered.get(key.lower())
        if value not in (None, ""):
            text = " ".join(str(value).split())
            if text and text.lower() not in ("<null>", "null", "00:00:00"):
                return neutralize(text, bare=True)
    return ""


def _decimal(text: str):
    text = (text or "").strip().replace(" ", "")
    if not text:
        return None
    if "," in text and "." in text:
        text = text.replace(".", "").replace(",", ".")
    else:
        text = text.replace(",", ".")
    try:
        value = Decimal(text)
    except InvalidOperation:
        return None
    return value if value.is_finite() else None


def format_ha(value) -> str:
    """Luas hektare format Indonesia, 2 desimal: 1.543,22."""
    text = f"{Decimal(value):,.2f}"
    return text.replace(",", "_").replace(".", ",").replace("_", ".")


def _area(props: dict, geom, *keys) -> str:
    value = _decimal(_get(props, *keys)) if keys else None
    if value is not None and value > 0:
        return format_ha(value)
    if geom.dims == 2:
        area = geo.area_m2(geom)
        if area:
            return format_ha(area / Decimal("10000"))
    return ""


def _props(*pairs, **internal) -> dict:
    """Atribut berlabel tanpa nilai kosong; ``internal`` disimpan dengan awalan _.

    Urutan label disimpan di ``_urutan`` karena kolom JSON basis data (jsonb)
    tidak mempertahankan urutan kunci.
    """
    result = {label: value for label, value in pairs if value not in (None, "")}
    if len(result) > 1:
        result["_urutan"] = list(result)
    for key, value in internal.items():
        if value is not None:
            result[f"_{key}"] = value
    return result


# --------------------------------------------------------------------------
# Klasifikasi zona
# --------------------------------------------------------------------------

PROTECTED_WORDS = (
    "lindung",
    "perlindungan",
    "konservasi",
    "mangrove",
    "taman buru",
    "sempadan",
    "suaka",
    "cagar",
    "ekosistem pesisir",
    "pengelolaan ekosistem",
)
CULTIVATION_WORDS = (
    "hutan produksi",
    "permukiman",
    "perumahan",
    "industri",
    "pariwisata",
    "pertanian",
    "perkebunan",
    "perikanan",
    "budi daya",
    "budidaya",
    "perdagangan",
    "jasa",
    "transportasi",
    "pelabuhan",
    "fasilitas",
    "pertambangan",
    "energi",
)


OTHER_WORDS = (
    "badan air",
    "tubuh air",
    "pemanfaatan lainnya",
    "ketentuan khusus",
    "overlay",
)


def spatial_plan_zone(*texts) -> str:
    """Zona RTRW dari nama pola ruang; teks pertama yang dikenali dipakai.

    Teks berikutnya (mis. pola ruang kota) hanya dipakai bila teks sebelumnya
    kosong atau tidak dikenali.
    """
    for text in texts:
        lowered = (text or "").lower()
        if not lowered:
            continue
        if any(word in lowered for word in OTHER_WORDS):
            return ZONE_OTHER
        if any(word in lowered for word in PROTECTED_WORDS):
            return ZONE_PROTECTED
        if any(word in lowered for word in CULTIVATION_WORDS):
            return ZONE_CULTIVATION
    return ZONE_OTHER


# Fungsi kawasan hutan (kode SK kawasan hutan) -> (label, zona, warna).
FOREST_FUNCTIONS = {
    "HL": ("Hutan Lindung", ZONE_PROTECTED, "#15803d"),
    "TB": ("Taman Buru", ZONE_PROTECTED, "#0f766e"),
    "HK": ("Hutan Konservasi", ZONE_PROTECTED, "#065f46"),
    "HP": ("Hutan Produksi Tetap", ZONE_CULTIVATION, "#65a30d"),
    "HPT": ("Hutan Produksi Terbatas", ZONE_CULTIVATION, "#84cc16"),
    "HPK": (
        "Hutan Produksi yang dapat Dikonversi",
        ZONE_CULTIVATION,
        "#a3a635",
    ),
    "APL": ("Areal Penggunaan Lain", ZONE_NONE, "#d4a373"),
    "AIR": ("Tubuh air", ZONE_NONE, "#0969da"),
}
FOREST_STATUS_COLORS = {
    "hutan lindung": "#15803d",
    "taman buru": "#0f766e",
    "hutan produksi terbatas": "#84cc16",
    "hutan produksi konversi": "#a3a635",
    "hutan produksi": "#65a30d",
    "area penggunaan lain": "#d4a373",
    "areal penggunaan lain": "#d4a373",
}
CONTROL_COLORS = {
    "dibebaskan": "#1a7f37",
    "diserahkan": "#0969da",
    "kerjasama": "#bf8700",
    "kerja sama": "#bf8700",
}


# --------------------------------------------------------------------------
# Pembentuk objek per jenis berkas
# --------------------------------------------------------------------------


def _boundary(group, props, geom):
    title = "Batas Kawasan Rempang (perjanjian)"
    return title, _props(("Luas peta (ha)", _area(props, geom)))


def _admin_status(group, props, geom):
    location = _get(props, "Name", "Nama")
    code = _get(props, "Kode")
    stage = _get(props, "Status_R")
    latest = _get(props, "Status_R2")
    title = f"{location} ({code})" if location and code else location or code
    return title, _props(
        ("Lokasi", location),
        ("Kode", code),
        ("Status", _get(props, "Status")),
        ("Tahapan", stage),
        ("Tahapan terbaru", latest if latest != stage else ""),
        ("Tahun", _get(props, "Tahun")),
        ("Perubahan data", _get(props, "Perubahan")),
        ("Luas (ha)", _area(props, geom, "Luas")),
    )


def _land_control(group, props, geom):
    holder = _get(props, "Nama")
    code = _get(props, "No_Kode", "Kode")
    status = _get(props, "Ket_Lahan")
    title = holder or " ".join(part for part in (group, code) if part)
    return title, _props(
        ("Kelompok", group),
        ("Pihak / pemilik", holder),
        ("Keterangan lahan", status),
        ("Status lahan", _get(props, "Sta_Lahan")),
        ("Status penyerahan", _get(props, "Ket_Status")),
        ("Validasi data", _get(props, "Ket_Lbank")),
        ("Tumpang tindih", _get(props, "Lahan_TT")),
        ("Kode", code),
        ("Luas (ha)", _area(props, geom, "Luas")),
        warna=CONTROL_COLORS.get(status.lower()),
    )


def _spatial_plan(group, props, geom):
    province = _get(props, "RTRW_P")
    city = _get(props, "RTRW_K")
    reclamation = _get(props, "REKLAMASI")
    return province or city or _get(props, "NAMPUL"), _props(
        ("Pola ruang (provinsi)", province),
        ("Pola ruang (kota)", city),
        ("Pulau", _get(props, "NAMPUL")),
        ("Kecamatan", _get(props, "WADKC")),
        ("Kelurahan", _get(props, "WADKL")),
        ("Wilayah", _get(props, "WILAYAH")),
        ("Daratan / laut", _get(props, "TERRAIN")),
        ("Reklamasi", reclamation if reclamation.lower() != "tidak" else ""),
        ("Luas (ha)", _area(props, geom, "Luas")),
        zona=spatial_plan_zone(province, city),
    )


def _survey_point(group, props, geom):
    forest = _get(props, "Sta_Hutan")
    area = _decimal(_get(props, "Luas_Ha"))
    return _get(props, "Name", "Nama"), _props(
        ("Penggarap", _get(props, "Penggarap")),
        ("Persil", _get(props, "Persil")),
        ("Zonasi", _get(props, "Zonasi")),
        ("Status kawasan hutan", forest),
        ("Penggunaan lahan", _get(props, "Landuse")),
        ("Kegiatan", _get(props, "Kegiatan")),
        ("Keterangan", _get(props, "Keterangan")),
        ("Luas (ha)", format_ha(area) if area else ""),
        ("Kelurahan", _get(props, "Kelurahan")),
        ("Kecamatan", _get(props, "Kecamatan")),
        ("Tanggal survei", _get(props, "Tanggal")),
        warna=FOREST_STATUS_COLORS.get(forest.lower()),
    )


def _priority_area(group, props, geom):
    plan = _get(props, "Rencana", "Name")
    return plan, _props(
        ("Rencana", plan),
        ("Luas (ha)", _area(props, geom, "Luas")),
        zona=ZONE_SPECIAL,
    )


def _forest(group, props, geom):
    code = _get(props, "F_Kws").upper()
    label, zone, color = FOREST_FUNCTIONS.get(code, (code, ZONE_NONE, None))
    return f"{label} ({code})" if code and label != code else label, _props(
        ("Fungsi kawasan", label),
        ("Kode fungsi", code),
        ("Kode fungsi 2020", _get(props, "F_2020")),
        ("Kode fungsi 2025", _get(props, "F_2025")),
        ("Perubahan", _get(props, "Tipologi")),
        ("Luas (ha)", _area(props, geom, "Luas_Ha", "Luas")),
        zona=zone,
        warna=color,
    )


def _land_option(group, props, geom):
    use = _get(props, "LOT_REMPAN")
    code = _get(props, "Kode")
    title = f"{use} {code}".strip() or _get(props, "Name")
    return title, _props(
        ("Peruntukan", use),
        ("Kode", code),
        ("Luas (ha)", _area(props, geom, "Luas")),
        zona=ZONE_SPECIAL,
    )


def _lot(group, props, geom):
    use = _get(props, "LOT_REMPAN", "Name")
    sub = _get(props, "SUB_LOT")
    title = f"{use} · sub-lot {sub}" if sub else use
    return title, _props(
        ("Peruntukan", use),
        ("Sub-lot", sub),
        ("Pulau", _get(props, "NAMPUL")),
        ("Wilayah", _get(props, "Wilayah")),
        ("Luas (ha)", _area(props, geom, "Luasarea", "Luas")),
        zona=ZONE_SPECIAL,
    )


def _map_sheet(group, props, geom):
    label = _get(props, "Label") or _get(props, "PageName", "Name")
    return label, _props(
        ("NLP", _get(props, "NLP")),
        ("Lembar", _get(props, "PageName", "Name")),
        ("Persil", _get(props, "Persil")),
        ("Pulau", _get(props, "Nama_Pulau", "PULAU")),
    )


# --------------------------------------------------------------------------
# Daftar lapisan
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class LayerSpec:
    key: str
    name: str
    kind: str
    source: str
    build: Callable
    file_words: tuple[str, ...]  # salah satu kata ada di nama berkas (dinormalkan)
    attributes: frozenset = frozenset()  # semua atribut ini ada di berkas
    without: frozenset = frozenset()  # dan atribut ini tidak ada
    color: str = ""
    show_by_default: bool = False


SOURCE_PREFIX = "KMZ Rempang: "

# Urutan penting: pencocokan nama berkas berhenti di spesifikasi pertama.
LAYERS = (
    LayerSpec(
        "status-administrasi",
        "Status Administrasi Lahan Rempang",
        OverlayKind.CADASTRE,
        SOURCE_PREFIX + "Status Administrasi Lahan",
        _admin_status,
        ("statusadministrasi",),
        frozenset({"status_r"}),
        color="#0969da",
    ),
    LayerSpec(
        "penguasaan",
        "Data Penguasaan Lahan",
        OverlayKind.CADASTRE,
        SOURCE_PREFIX + "Data Penguasaan Lahan",
        _land_control,
        ("penguasaan",),
        frozenset({"ket_lahan"}),
        color="#c026d3",
    ),
    LayerSpec(
        "tata-ruang",
        "Usulan Tata Ruang Rempang (Provinsi)",
        OverlayKind.SPATIAL_PLAN,
        SOURCE_PREFIX + "Usulan Tata Ruang Provinsi",
        _spatial_plan,
        ("tataruang",),
        frozenset({"rtrw_p"}),
    ),
    LayerSpec(
        "kawasan-prioritas",
        "Kawasan Pengembangan Prioritas Rempang",
        OverlayKind.PROJECT,
        SOURCE_PREFIX + "Kawasan Pengembangan Prioritas",
        _priority_area,
        ("prioritas",),
        frozenset({"rencana"}),
        color="#c026d3",
    ),
    LayerSpec(
        "kawasan-hutan",
        "Status Kawasan Hutan (aturan 10778)",
        OverlayKind.FOREST,
        SOURCE_PREFIX + "Kawasan Status Hutan aturan 10778",
        _forest,
        ("statushutan", "kawasanhutan"),
        frozenset({"f_kws"}),
        color="#1a7f37",
    ),
    LayerSpec(
        "opsi-lahan-1500",
        "Opsi Lahan 1.500 ha",
        OverlayKind.PROJECT,
        SOURCE_PREFIX + "Opsi Lahan 1.500 ha",
        _land_option,
        ("1500",),
        frozenset({"lot_rempan", "kode"}),
        frozenset({"sub_lot"}),
        color="#db2777",
    ),
    LayerSpec(
        "nlp",
        "Indeks Lembar Peta (NLP) Rempang",
        OverlayKind.CADASTRE,
        SOURCE_PREFIX + "NLP Rempang",
        _map_sheet,
        ("nlp",),
        frozenset({"pagename", "nlp"}),
        color="#57606a",
    ),
    LayerSpec(
        "survei-persil-2022",
        "Hasil Survei Persil 2022 (titik)",
        OverlayKind.CADASTRE,
        SOURCE_PREFIX + "Hasil Survey 2022 PERSIL",
        _survey_point,
        ("persil",),
        frozenset({"penggarap"}),
        color="#bc4c00",
    ),
    LayerSpec(
        "lot",
        "Lot Rempang",
        OverlayKind.PROJECT,
        SOURCE_PREFIX + "Lot Rempang",
        _lot,
        ("lotrempang",),
        frozenset({"lot_rempan", "sub_lot"}),
        color="#9333ea",
    ),
    LayerSpec(
        "batas-perjanjian",
        "Batas Kawasan Rempang (perjanjian)",
        OverlayKind.ADMINISTRATIVE,
        SOURCE_PREFIX + "Boundary Rempang Perjanjian",
        _boundary,
        ("boundary", "perjanjian"),
        color="#6e40c9",
    ),
)
LAYERS_BY_KEY = {spec.key: spec for spec in LAYERS}


def _normalized(filename: str) -> str:
    return re.sub(r"[^a-z0-9]", "", os.path.basename(filename).lower())


def detect(filename: str, rows) -> LayerSpec:
    """Jenis berkas dari namanya; bila tidak dikenali, dari atributnya."""
    name = _normalized(filename)
    for spec in LAYERS:
        if any(word in name for word in spec.file_words):
            return spec
    keys = {str(k).lower() for _group, props, _geom in rows for k in props}
    for spec in LAYERS:
        if spec.attributes and spec.attributes <= keys and not (spec.without & keys):
            return spec
    raise PetaRempangError(
        f"{neutralize(os.path.basename(filename))}: jenis berkas tidak dikenali. Pakai nama "
        'berkas asli (mis. "Lot Rempang.kmz") atau --jenis.'
    )


# --------------------------------------------------------------------------
# Impor
# --------------------------------------------------------------------------


@dataclass
class LayerResult:
    spec: LayerSpec
    filename: str
    features: list
    created: bool = False
    overlay: MapOverlay | None = None

    @property
    def geometry_types(self) -> Counter:
        return Counter(geom.geom_type for _name, geom, _props in self.features)

    @property
    def zones(self) -> Counter:
        return Counter(
            props["_zona"] or "-" for _n, _g, props in self.features if "_zona" in props
        )


def _clean_geometry(geom):
    if geom.srid != 4326:
        geom = geom.transform(4326, clone=True)
    if geom.dims == 2 and not geom.valid:
        multi = geo.as_multipolygon(geom.buffer(0))
        geom = multi if multi is not None else geom.buffer(0)
    return geom


def build_features(spec: LayerSpec, rows) -> list:
    features = []
    for group, props, geom in rows:
        geom = _clean_geometry(geom)
        if geom.empty:
            continue
        title, attributes = spec.build(group, props, geom)
        features.append((neutralize(title or "", bare=True)[:255], geom, attributes))
    if not features:
        raise PetaRempangError(f"{spec.name}: berkas tidak berisi objek bergeometri.")
    return features


def read_file(path: str, key: str = "") -> LayerResult:
    filename = os.path.basename(path)
    if not filename.lower().endswith((".kmz", ".kml")):
        raise PetaRempangError(f"{neutralize(filename)}: hanya berkas .kmz atau .kml.")
    with open(path, "rb") as handle:
        data = handle.read()
    try:
        rows = read_layers(data, filename)
    except SpatialFileError as error:
        raise PetaRempangError(f"{neutralize(filename)}: {error}")
    if key:
        if key not in LAYERS_BY_KEY:
            raise PetaRempangError(f"Jenis tidak dikenal: {key}.")
        spec = LAYERS_BY_KEY[key]
    else:
        spec = detect(filename, rows)
    return LayerResult(spec, neutralize(filename), build_features(spec, rows))


def save(result: LayerResult) -> LayerResult:
    spec = result.spec
    note = (
        f"Diimpor {timezone.localdate():%d-%m-%Y} dengan perintah impor_peta_rempang "
        f"({len(result.features)} objek)."
    )
    with transaction.atomic():
        overlay = (
            MapOverlay.objects.select_for_update()
            .filter(source=spec.source)
            .order_by("pk")
            .first()
        )
        if overlay is None:
            overlay = MapOverlay.objects.create(
                name=spec.name,
                kind=spec.kind,
                color=spec.color,
                source=spec.source,
                is_active=True,
                show_by_default=spec.show_by_default,
                show_in_command=True,
                note=note,
            )
            result.created = True
        else:
            overlay.note = note
            overlay.save(update_fields=["note", "modified_at"])
            overlay.features.all().delete()
        MapOverlayFeature.objects.bulk_create(
            [
                MapOverlayFeature(
                    overlay=overlay, name=name, geometry=geom, properties=props
                )
                for name, geom, props in result.features
            ],
            batch_size=1000,
        )
    result.overlay = overlay
    return result


def delete_all() -> int:
    """Hapus semua lapisan hasil perintah ini (objeknya ikut terhapus)."""
    overlays = MapOverlay.objects.filter(source__in=[spec.source for spec in LAYERS])
    count = overlays.count()
    overlays.delete()
    return count
