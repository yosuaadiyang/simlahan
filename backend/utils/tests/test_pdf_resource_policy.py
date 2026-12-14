"""Audit OBS-05: PDF tidak boleh mengambil sumber daya jaringan/berkas lokal."""

import io
from unittest import mock

import pytest

from alokasi.documents import qr_data_uri
from utils.pdf import PDF_RESOURCE_POLICY, create_pdf


def test_policy_denies_network_and_local_files():
    assert PDF_RESOURCE_POLICY.allow_remote is False
    assert PDF_RESOURCE_POLICY.base_dir is None


@pytest.mark.parametrize(
    "src",
    [
        "http://169.254.169.254/latest/meta-data/",
        "https://contoh.invalid/gambar.png",
        "file:///etc/passwd",
        "/etc/hostname",
        "../../manage.py",
    ],
)
def test_external_resources_are_not_fetched(src):
    output = io.BytesIO()
    with mock.patch("urllib.request.urlopen") as urlopen, mock.patch(
        "http.client.HTTPConnection.request"
    ) as http_request, mock.patch(
        "builtins.open", side_effect=AssertionError("berkas lokal dibaca")
    ):
        result = create_pdf(f'<p>Uji</p><img src="{src}">', output)
    assert not result.err
    urlopen.assert_not_called()
    http_request.assert_not_called()
    assert output.getvalue().startswith(b"%PDF")


def test_data_uri_images_still_render():
    output = io.BytesIO()
    result = create_pdf(
        f'<p>QR</p><img src="{qr_data_uri("https://contoh.invalid/v/1")}">', output
    )
    assert not result.err
    assert b"/Image" in output.getvalue()
