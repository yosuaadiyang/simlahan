"""Unduhan server-ke-server dari URL Administrator: hanya alamat publik, juga
saat DNS berganti jawaban di antara pemeriksaan dan koneksi (DNS rebinding)."""

import socket
from unittest import mock

import pytest
import requests

from utils import safe_http


def _answers(*addresses):
    """getaddrinfo palsu yang menjawab alamat berikutnya di setiap panggilan."""
    queue = iter(addresses)

    def resolve(host, port, *args, **kwargs):
        value = next(queue)
        family = socket.AF_INET6 if ":" in value else socket.AF_INET
        return [(family, socket.SOCK_STREAM, 6, "", (value, port))]

    return resolve


@pytest.mark.parametrize(
    "address, allowed",
    [
        ("93.184.216.34", True),
        ("2606:2800:220:1:248:1893:25c8:1946", True),
        ("127.0.0.1", False),
        ("10.1.2.3", False),
        ("172.16.0.1", False),
        ("192.168.1.1", False),
        ("169.254.169.254", False),
        ("100.64.0.1", False),
        ("0.0.0.0", False),
        ("::1", False),
        ("fd00::1", False),
        ("fe80::1%eth0", False),
        ("::ffff:127.0.0.1", False),
        ("::ffff:10.0.0.1", False),
        ("224.0.0.1", False),
        ("bukan-ip", False),
    ],
)
def test_public_address(address, allowed):
    assert safe_http.is_public_address(address) is allowed


@pytest.mark.parametrize(
    "url",
    [
        "http://tile.example.com/1.png",
        "ftp://tile.example.com/1.png",
        "https:///tanpa-host",
        "https://tile.example.com:99999/1.png",
    ],
)
def test_public_host_rejects_bad_urls(url, monkeypatch):
    monkeypatch.setattr(safe_http.socket, "getaddrinfo", _answers("93.184.216.34"))
    assert safe_http.public_host(url) is False


def test_public_host_rejects_any_private_answer(monkeypatch):
    def resolve(host, port, *args, **kwargs):
        return [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.5", port)),
        ]

    monkeypatch.setattr(safe_http.socket, "getaddrinfo", resolve)
    assert safe_http.public_host("https://tile.example.com/1.png") is False


def test_public_host_handles_resolution_failure(monkeypatch):
    def resolve(*args, **kwargs):
        raise socket.gaierror("tidak dikenal")

    monkeypatch.setattr(safe_http.socket, "getaddrinfo", resolve)
    assert safe_http.public_host("https://tidak-ada.invalid/1.png") is False


def test_public_get_refuses_rebinding_to_internal_address(monkeypatch):
    # Jawaban pertama (pemeriksaan awal) publik, jawaban saat koneksi internal.
    monkeypatch.setattr(
        safe_http.socket, "getaddrinfo", _answers("93.184.216.34", "127.0.0.1")
    )
    assert safe_http.public_host("https://tile.example.com/1.png")
    with mock.patch.object(safe_http.connection, "create_connection") as connect:
        with pytest.raises(requests.ConnectionError):
            safe_http.public_get("https://tile.example.com/1.png", timeout=5)
    connect.assert_not_called()


def test_public_get_connects_to_the_checked_address(monkeypatch):
    monkeypatch.setattr(safe_http.socket, "getaddrinfo", _answers("93.184.216.34"))
    with mock.patch.object(
        safe_http.connection, "create_connection", side_effect=OSError("uji")
    ) as connect:
        with pytest.raises(requests.ConnectionError):
            safe_http.public_get("https://tile.example.com/1.png", timeout=5)
    # Tersambung ke IP yang diperiksa, bukan ke nama host (resolusi kedua).
    assert connect.call_args.args[0] == ("93.184.216.34", 443)


def test_public_get_ignores_environment_proxy(monkeypatch):
    monkeypatch.setenv("HTTPS_PROXY", "http://10.0.0.9:3128")
    monkeypatch.setattr(safe_http.socket, "getaddrinfo", _answers("93.184.216.34"))
    with mock.patch.object(
        safe_http.connection, "create_connection", side_effect=OSError("uji")
    ) as connect:
        with pytest.raises(requests.ConnectionError):
            safe_http.public_get("https://tile.example.com/1.png", timeout=5)
    assert connect.call_args.args[0] == ("93.184.216.34", 443)


def test_public_get_refuses_plain_http_and_redirects(monkeypatch):
    with pytest.raises(requests.RequestException):
        safe_http.public_get("http://tile.example.com/1.png")
    with mock.patch.object(requests.Session, "get") as get:
        safe_http.public_get(
            "https://tile.example.com/1.png", allow_redirects=True, timeout=5
        )
    assert get.call_args.kwargs["allow_redirects"] is False
