"""Berkas unggahan (peta, Word, foto, tanda tangan) dibaca dengan aman.

- Berkas peta dibuka hanya dengan driver GDAL sesuai ekstensinya. Tanpa ini
  berkas .kml/.gpkg/.shp yang isinya XML VRT dapat membuat GDAL membaca berkas
  lain di server (mis. CSV/konfigurasi) dan mengembalikannya sebagai fitur.
- Jumlah fitur dibatasi sambil membaca, bukan setelah semua dimuat.
- DOCX dan gambar yang membengkak saat didekode ditolak sebelum didekode.
"""

import base64
import io
import zipfile

import pytest
from django.core.exceptions import ValidationError as DjangoValidationError
from PIL import Image
from rest_framework.exceptions import ValidationError as DRFValidationError

from asetlahan import importers as aset_importers
from asetlahan import ocr
from utils.geometry import SpatialFileError, read_kml_features

SECRET_MARK = "RAHASIA-SERVER-UJI"


def _vrt(tmp_path) -> bytes:
    target = tmp_path / "rahasia.csv"
    target.write_text(f"hdr\n{SECRET_MARK}\n")
    return (
        '<OGRVRTDataSource><OGRVRTLayer name="out">'
        f"<SrcDataSource>CSV:{target}</SrcDataSource><SrcLayer>rahasia</SrcLayer>"
        '<SrcSQL dialect="sqlite">SELECT hdr AS name, '
        "'POLYGON((100 0,100.1 0,100.1 0.1,100 0.1,100 0))' AS g "
        'FROM "rahasia"</SrcSQL><GeometryField encoding="WKT" field="g"/>'
        "</OGRVRTLayer></OGRVRTDataSource>"
    ).encode()


def _kml(count: int) -> bytes:
    placemarks = "".join(
        f"<Placemark><name>P{i}</name><Point><coordinates>104.1,0.8"
        "</coordinates></Point></Placemark>"
        for i in range(count)
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>'
        f"{placemarks}</Document></kml>"
    ).encode()


def test_vrt_disguised_as_kml_is_not_followed(tmp_path):
    with pytest.raises(SpatialFileError):
        read_kml_features(_vrt(tmp_path), "peta.kml")


@pytest.mark.parametrize("filename", ["peta.kml", "peta.gpkg"])
def test_vrt_disguised_as_asset_file_is_not_followed(tmp_path, filename):
    with pytest.raises(aset_importers.AssetImportError) as error:
        aset_importers.read_overlay_features(_vrt(tmp_path), filename)
    assert SECRET_MARK not in str(error.value)


def test_vrt_disguised_as_shapefile_in_zip_is_not_followed(tmp_path):
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr("peta.shp", _vrt(tmp_path))
        handle.writestr("peta.prj", "GEOGCS[]")
    with pytest.raises(aset_importers.AssetImportError):
        aset_importers.read_overlay_features(archive.getvalue(), "peta.zip")

    from pengadaan.importers import ImportError_, _iter_shapefile_zip

    path = tmp_path / "peta.zip"
    path.write_bytes(archive.getvalue())
    with pytest.raises(ImportError_):
        list(_iter_shapefile_zip(str(path)))


def test_genuine_kml_still_reads_and_feature_cap_applies_while_reading():
    rows = read_kml_features(_kml(3), "peta.kml")
    assert [props["Name"] for props, _geom in rows] == ["P0", "P1", "P2"]
    with pytest.raises(SpatialFileError):
        read_kml_features(_kml(3), "peta.kml", limit=2)

    assert len(aset_importers.read_overlay_features(_kml(3), "peta.kml")) == 3
    with pytest.raises(aset_importers.AssetImportError):
        aset_importers._read_features(_kml(3), "peta.kml", limit=2)


def test_docx_that_expands_too_much_is_rejected_before_parsing():
    import docx

    document = io.BytesIO()
    docx.Document().save(document)
    source = zipfile.ZipFile(io.BytesIO(document.getvalue()))
    bomb = io.BytesIO()
    with zipfile.ZipFile(bomb, "w", zipfile.ZIP_DEFLATED) as archive:
        for info in source.infolist():
            archive.writestr(info, source.read(info.filename))
        archive.writestr(
            "word/media/besar.bin", b"\0" * (ocr.MAX_DOCX_UNCOMPRESSED + 1)
        )
    assert len(bomb.getvalue()) < 1024 * 1024
    with pytest.raises(ocr.DocumentTooLarge):
        ocr.read_text("surat.docx", bomb.getvalue())
    # DOCX biasa tetap terbaca.
    assert ocr.read_text("surat.docx", document.getvalue()) == ""


def _png(width, height) -> bytes:
    out = io.BytesIO()
    Image.new("1", (width, height)).save(out, "PNG")
    return out.getvalue()


def test_huge_png_is_rejected_from_header_and_jpeg_is_downscaled():
    big = _png(8000, 6000)  # 48 MP, berkas kecil
    with Image.open(io.BytesIO(big)) as image:
        with pytest.raises(ocr.DocumentTooLarge):
            ocr.bounded_image(image, 4472)

    from operasi.tools import prepare_image

    with pytest.raises((DjangoValidationError, DRFValidationError)):
        prepare_image(big)

    photo = io.BytesIO()
    Image.new("RGB", (3000, 2000), (10, 20, 30)).save(photo, "JPEG")
    data, media_type = prepare_image(photo.getvalue())
    assert media_type == "image/jpeg"
    with Image.open(io.BytesIO(data)) as result:
        assert max(result.size) <= 1568


def test_oversized_signature_png_is_rejected_before_decoding(monkeypatch):
    from dokumen import signing

    def _never(self):  # pragma: no cover - dipanggil hanya bila pemeriksaan lolos
        raise AssertionError("raster tidak boleh didekode")

    uri = "data:image/png;base64," + base64.b64encode(_png(5000, 5000)).decode()
    monkeypatch.setattr(Image.Image, "load", _never)
    monkeypatch.setattr("PIL.ImageFile.ImageFile.load", _never)
    with pytest.raises((DjangoValidationError, DRFValidationError)):
        signing.clean_signature(uri)
