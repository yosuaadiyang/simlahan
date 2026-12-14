"""Unduhan server-ke-server dari URL yang diatur Administrator (SSRF).

``public_host`` memeriksa URL sebelum diminta (pesan galat yang jelas), tetapi
pemeriksaan itu saja tidak cukup: ``requests`` me-resolve nama host sekali
lagi saat membuka koneksi, sehingga DNS yang berganti jawaban di antara dua
resolusi (DNS rebinding) dapat mengarahkan koneksi ke alamat internal.

``public_get`` menutup celah itu: alamat diperiksa tepat saat soket dibuka dan
koneksi dibuat ke alamat yang sudah diperiksa itu juga. Nama host tetap dipakai
untuk SNI dan verifikasi sertifikat TLS. Proksi dari variabel lingkungan tidak
dipakai, karena koneksi ke proksi tidak menyentuh alamat tujuan sebenarnya.
"""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlsplit

import requests
from requests.adapters import HTTPAdapter
from urllib3.connection import HTTPSConnection
from urllib3.connectionpool import HTTPSConnectionPool
from urllib3.exceptions import NameResolutionError, NewConnectionError
from urllib3.util import connection


def is_public_address(value: str) -> bool:
    """Alamat IP yang boleh dihubungi: global (internet), bukan multicast."""
    try:
        address = ipaddress.ip_address(value.split("%", 1)[0])
    except ValueError:
        return False
    mapped = getattr(address, "ipv4_mapped", None)
    if mapped is not None:
        address = mapped
    return address.is_global and not address.is_multicast


def _public_addresses(host: str, port: int) -> list[tuple]:
    """Hasil resolusi ``host``; kosong bila ada satu saja alamat non-publik."""
    infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    if not infos or not all(is_public_address(info[4][0]) for info in infos):
        return []
    return infos


def public_host(url: str) -> bool:
    """URL https yang nama host-nya hanya mengarah ke alamat publik."""
    parts = urlsplit(url)
    try:
        port = parts.port or 443
    except ValueError:
        return False
    if parts.scheme != "https" or not parts.hostname:
        return False
    try:
        return bool(_public_addresses(parts.hostname, port))
    except (OSError, UnicodeError, ValueError):
        return False


class PublicHTTPSConnection(HTTPSConnection):
    """Koneksi HTTPS yang hanya tersambung ke alamat publik hasil resolusinya
    sendiri (tidak ada resolusi kedua yang bisa berbeda)."""

    def _new_conn(self) -> socket.socket:
        try:
            infos = _public_addresses(self._dns_host, self.port)
        except socket.gaierror as error:
            raise NameResolutionError(self.host, self, error) from error
        except (UnicodeError, ValueError) as error:
            raise NewConnectionError(self, f"Nama host tidak valid: {error}") from error
        if not infos:
            raise NewConnectionError(
                self, f"{self.host} mengarah ke alamat non-publik; koneksi ditolak."
            )
        last_error: OSError | None = None
        for info in infos:
            address = info[4][0]
            try:
                return connection.create_connection(
                    (address, self.port),
                    self.timeout,
                    source_address=self.source_address,
                    socket_options=self.socket_options,
                )
            except OSError as error:
                last_error = error
        raise NewConnectionError(
            self, f"Gagal tersambung ke {self.host}: {last_error}"
        ) from last_error


class _PublicHTTPSConnectionPool(HTTPSConnectionPool):
    ConnectionCls = PublicHTTPSConnection


class _PublicAdapter(HTTPAdapter):
    def init_poolmanager(self, *args, **kwargs):
        super().init_poolmanager(*args, **kwargs)
        self.poolmanager.pool_classes_by_scheme = {"https": _PublicHTTPSConnectionPool}


def public_get(url: str, **kwargs) -> requests.Response:
    """``requests.get`` khusus https ke alamat publik, tanpa mengikuti pengalihan.

    Melempar ``requests.RequestException`` bila URL/alamat ditolak atau koneksi
    gagal, sama seperti kegagalan jaringan biasa.
    """
    if urlsplit(url).scheme != "https":
        raise requests.exceptions.InvalidURL("Hanya alamat https yang diizinkan.")
    # Tujuan pengalihan tidak akan melewati pemeriksaan pemanggil.
    kwargs["allow_redirects"] = False
    session = requests.Session()
    session.trust_env = False
    session.mount("https://", _PublicAdapter())
    try:
        response = session.get(url, **kwargs)
    except BaseException:
        session.close()
        raise
    if not kwargs.get("stream"):
        # Isi sudah terbaca; dengan stream=True koneksi tetap dipegang respons
        # sampai isinya dibaca pemanggil.
        session.close()
    return response
