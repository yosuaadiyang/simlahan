"""Utilitas geometri bersama untuk semua impor peta."""

import json
import re

# --------------------------------------------------------------------------
# GeoJSON tanpa anggota ``crs`` mentah
# --------------------------------------------------------------------------

# Anggota ``crs`` GeoJSON diteruskan ke GDAL, yang dapat mengambil definisi CRS
# eksternal (CVE Django/GDAL 2026, SSRF). Hanya nama EPSG/CRS84 yang dikenali
# di sini; anggota itu lalu dibuang sebelum geometri dibaca.
_EPSG_NAME = re.compile(
    r"^(?:EPSG:{1,2}|urn:ogc:def:crs:EPSG:[0-9.]*:)(\d{4,6})$", re.IGNORECASE
)
_CRS84_NAMES = {"crs84", "ogc:crs84", "urn:ogc:def:crs:ogc:1.3:crs84"}
_CRS84_NAMES |= {"urn:ogc:def:crs:ogc::crs84"}


def geojson_crs_srid(crs) -> int | None:
    """SRID dari anggota ``crs`` GeoJSON (bentuk nama EPSG/CRS84 saja).

    None bila tidak ada; ValueError untuk bentuk lain (mis. tautan URL).
    """
    if crs is None:
        return None
    properties = crs.get("properties") if isinstance(crs, dict) else None
    name = properties.get("name") if isinstance(properties, dict) else None
    if not (isinstance(crs, dict) and crs.get("type") == "name") or not isinstance(
        name, str
    ):
        raise ValueError("Sistem koordinat GeoJSON tidak didukung.")
    name = name.strip()
    if name.lower() in _CRS84_NAMES:
        return 4326
    match = _EPSG_NAME.match(name)
    if not match:
        raise ValueError(f"Sistem koordinat GeoJSON tidak didukung: {name[:60]}")
    return int(match.group(1))


def _without_crs(data: dict) -> dict:
    clean = {key: value for key, value in data.items() if key != "crs"}
    if isinstance(clean.get("geometries"), list):
        clean["geometries"] = [
            _without_crs(item) if isinstance(item, dict) else item
            for item in clean["geometries"]
        ]
    return clean


def geos_from_geojson(value, srid: int | None = None):
    """Geometri GEOS dari GeoJSON (teks atau dict) tanpa meneruskan ``crs``.

    SRID: dari ``crs`` bernama EPSG bila ada, selain itu ``srid``, selain itu
    4326 (bawaan GeoJSON). Koordinat dibaca apa adanya dalam SRID tersebut.
    Melempar ValueError/GEOSException/GDALException untuk masukan tidak sah.
    """
    from django.contrib.gis.geos import GEOSGeometry

    data = json.loads(value) if isinstance(value, (str, bytes)) else value
    if not isinstance(data, dict):
        raise ValueError("GeoJSON harus berupa objek geometri.")
    declared = geojson_crs_srid(data.get("crs"))
    geom = GEOSGeometry(json.dumps(_without_crs(data)))
    target = declared or srid
    if target and geom.srid != target:
        geom.srid = target
    return geom


def parse_geometry(text: str, srid: int | None = None):
    """GeoJSON, WKT, atau HEX(E)WKB dari masukan pengguna; GeoJSON lewat
    ``geos_from_geojson`` (tanpa ``crs``)."""
    from django.contrib.gis.geos import GEOSGeometry

    text = (text or "").strip()
    if text.startswith("{"):
        return geos_from_geojson(text, srid=srid)
    return GEOSGeometry(text, srid=srid)


def force_2d(geom):
    """Buang koordinat Z (ketinggian) dari KML/GPS; kolom geometri basis data 2D."""
    if geom is None or not geom.hasz:
        return geom
    srid = geom.srid
    ogr = geom.ogr
    ogr.coord_dim = 2
    flat = ogr_to_geos(ogr)
    flat.srid = srid
    return flat


# --------------------------------------------------------------------------
# KML / KMZ (Google Earth)
# --------------------------------------------------------------------------

KML_EXTENSIONS = (".kml", ".kmz")
MAX_KML_BYTES = 100 * 1024 * 1024


def ogr_feature_geometry(feature):
    """Geometri fitur OGR, atau None bila fitur tidak punya geometri.

    ``Feature.geom`` milik Django melempar GDALException untuk geometri kosong
    (mis. placemark KML tanpa koordinat) alih-alih mengembalikan None.
    """
    from django.contrib.gis.gdal.error import GDALException

    try:
        return feature.geom
    except GDALException:
        return None


def ogr_to_geos(ogr_geom):
    """Geometri GEOS dari geometri OGR.

    Pemeriksa "GeometryCollection bersarang" milik Django membaca WKB biner dan
    bisa salah mengenali koordinat poligon besar sebagai kepala koleksi
    ("WKB contains too many possible GeometryCollections"). Titik, garis,
    poligon, dan Multi* tidak dapat berisi koleksi, jadi pemeriksaan itu hanya
    dipakai untuk GeometryCollection.
    """
    from django.contrib.gis.geos import GEOSGeometry

    if "collection" in ogr_geom.geom_name.lower():
        return ogr_geom.geos
    return GEOSGeometry(
        memoryview(bytes(ogr_geom.wkb)), srid=ogr_geom.srid, max_geom_collections=None
    )


class SpatialFileError(ValueError):
    """Berkas spasial tidak dapat dibaca; pesannya siap ditampilkan ke pengguna."""


# Driver OGR yang boleh membuka berkas unggahan. GDAL memilih driver dari ISI
# berkas, bukan ekstensinya: dokumen OGR VRT yang diberi nama .kml/.gpkg/.shp
# dapat membuka berkas lain di server atau sumber data jaringan. Karena itu
# setiap berkas unggahan dibuka hanya dengan driver yang sesuai formatnya.
KML_DRIVERS = ("LIBKML", "KML")
GPKG_DRIVERS = ("GPKG",)
SHAPEFILE_DRIVERS = ("ESRI Shapefile",)


def open_vector_file(path, drivers):
    """Buka berkas vektor hanya dengan driver OGR pada ``drivers``.

    Melempar GDALException bila berkas tidak dapat dibaca oleh driver tersebut
    (termasuk bila isinya format lain, mis. OGR VRT).
    """
    from ctypes import c_char_p

    from django.contrib.gis.gdal import DataSource, Driver
    from django.contrib.gis.gdal.prototypes import ds as capi
    from django.utils.encoding import force_bytes

    Driver.ensure_registered()
    allowed = (c_char_p * (len(drivers) + 1))(
        *[name.encode() for name in drivers], None
    )
    pointer = capi.open_ds(
        force_bytes(path),
        capi.GDAL_OF_READONLY | capi.GDAL_OF_VECTOR,
        allowed,
        None,
        None,
    )
    return DataSource(pointer, capi.get_dataset_driver(pointer))


def kml_from_kmz(data: bytes) -> bytes:
    """Ambil dokumen KML dari arsip KMZ (doc.kml, atau .kml pertama)."""
    import io
    import os
    import zipfile

    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise SpatialFileError("Berkas KMZ rusak atau bukan arsip KMZ.")
    with archive:
        documents = [
            info
            for info in archive.infolist()
            if not info.is_dir()
            and info.filename.lower().endswith(".kml")
            and not info.filename.startswith("__MACOSX")
        ]
        if not documents:
            raise SpatialFileError("KMZ tidak berisi berkas .kml.")
        # Google Earth menyimpan dokumen utama sebagai doc.kml di akar arsip.
        documents.sort(
            key=lambda info: (
                os.path.basename(info.filename).lower() != "doc.kml",
                info.filename.count("/"),
            )
        )
        document = documents[0]
        if document.file_size > MAX_KML_BYTES:
            raise SpatialFileError("Isi KMZ terlalu besar (maksimal 100 MB).")
        try:
            return archive.read(document)
        except (zipfile.BadZipFile, EOFError, OSError, RuntimeError) as error:
            # CRC salah, arsip terpotong, atau entri terenkripsi: 400, bukan 500.
            raise SpatialFileError("Berkas KMZ rusak atau bukan arsip KMZ.") from error


MAX_KML_FEATURES = 20000


def read_kml_features(
    data: bytes, filename: str, limit: int = MAX_KML_FEATURES
) -> list:
    """Fitur berkas KML/KMZ sebagai daftar (atribut, geometri WGS 84 2D).

    Semua folder/lapisan dibaca. Atribut berisi Name, Description, dan
    ExtendedData. Placemark tanpa geometri dilewati.
    """
    import os
    import tempfile

    from django.contrib.gis.gdal.error import GDALException
    from django.contrib.gis.geos import GEOSException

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
        features = (feature for layer in source for feature in layer)
        for feature in features:
            ogr_geom = ogr_feature_geometry(feature)
            if ogr_geom is None:
                continue
            props = {name: feature.get(name) for name in feature.fields}
            try:
                geom = ogr_to_geos(ogr_geom)
            except (GDALException, GEOSException, ValueError):
                raise SpatialFileError(
                    f"Fitur ke-{len(rows) + 1}: geometri tidak dapat dibaca."
                )
            if geom.srid is None:
                geom.srid = 4326
            rows.append((props, force_2d(geom)))
            if len(rows) > limit:
                raise SpatialFileError(
                    f"Maksimal {limit} fitur per berkas; pecah berkasnya."
                )
    return rows


# --------------------------------------------------------------------------
# Atribut KML dari ArcGIS / QGIS
# --------------------------------------------------------------------------

# Kolom bawaan driver LIBKML dan kolom internal ArcGIS yang tidak bermakna bagi
# pengguna (huruf kecil). Atribut ini dibuang dari objek lapisan hasil impor.
KML_SYSTEM_FIELDS = frozenset(
    {
        "description",
        "timestamp",
        "begin",
        "end",
        "altitudemode",
        "tessellate",
        "extrude",
        "visibility",
        "draworder",
        "icon",
        "snippet",
        "fid",
        "oid_",
        "objectid",
        "shape_leng",
        "shape_length",
        "shape_area",
        "symbolid",
        "altmode",
        "base",
        "clamped",
        "extruded",
        "popupinfo",
        "folderpath",
    }
)
_NULL_TEXT = frozenset({"<null>", "null", "none"})


def _clean_cell(text: str) -> str:
    text = " ".join(text.split())
    return "" if text.lower() in _NULL_TEXT else text


from html.parser import HTMLParser  # noqa: E402


class _DescriptionTables(HTMLParser):
    """Kumpulkan baris dua sel (nama, nilai) dari tabel HTML, termasuk bersarang."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows = []  # baris yang sedang terbuka (bisa bersarang)
        self.cells = []  # sel yang sedang terbuka: [teks, berisi_tabel]
        self.pairs = {}

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.rows.append([])
        elif tag in ("td", "th") and self.rows:
            cell = [[], False]
            self.rows[-1].append(cell)
            self.cells.append(cell)
        elif tag == "table" and self.cells:
            self.cells[-1][1] = True

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cells:
            self.cells.pop()
        elif tag == "tr" and self.rows:
            self._close_row(self.rows.pop())

    def _close_row(self, row):
        if len(row) != 2 or row[0][1] or row[1][1]:
            return
        key = _clean_cell("".join(row[0][0]))[:64]
        if key and key not in self.pairs:
            self.pairs[key] = _clean_cell("".join(row[1][0]))

    def handle_data(self, data):
        if self.cells:
            self.cells[-1][0].append(data)


def description_attributes(description) -> dict:
    """Pasangan atribut dari tabel HTML di deskripsi placemark.

    ArcGIS ("Layer to KML") dan QGIS tidak menyimpan atribut sebagai
    ExtendedData, melainkan sebagai tabel ``<td>nama</td><td>nilai</td>`` di
    deskripsi. Hanya baris dua sel yang dibaca; baris judul diabaikan.
    """
    text = str(description or "")
    lowered = text.lower()
    if "<td" not in lowered and "<th" not in lowered:
        return {}
    parser = _DescriptionTables()
    try:
        parser.feed(text)
        parser.close()
    except Exception:  # noqa: BLE001 - HTML bebas dari berkas unggahan
        return {}
    return parser.pairs


def _plain_text(html: str) -> str:
    import re
    from html import unescape

    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


def kml_attributes(props: dict) -> dict:
    """Atribut placemark yang bermakna: ExtendedData + tabel deskripsi.

    Kolom sistem LIBKML/ArcGIS dibuang. Atribut dari tabel deskripsi tidak
    menimpa atribut ExtendedData bernama sama. Deskripsi tanpa tabel disimpan
    sebagai teks polos.
    """
    result = {}
    description = ""
    for key, value in (props or {}).items():
        lowered = str(key).lower()
        if lowered == "description":
            description = str(value or "")
            continue
        if lowered in KML_SYSTEM_FIELDS or value in (None, ""):
            continue
        result[key] = value
    if description:
        pairs = description_attributes(description)
        if pairs:
            existing = {str(key).lower() for key in result}
            for key, value in pairs.items():
                lowered = key.lower()
                if lowered in KML_SYSTEM_FIELDS or lowered in existing or not value:
                    continue
                result[key] = value
                existing.add(lowered)
        else:
            text = _plain_text(description)
            if text:
                result["description"] = text
    return result
