"""Laporan pentest temuan 1: panel /admin/ dapat dibatasi ke jaringan tertentu."""

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpResponse
from django.test import RequestFactory, override_settings

from utils.middleware import AdminNetworkMiddleware

PROXY = {"TRUST_PROXY_HEADERS": True, "TRUSTED_PROXY_COUNT": 2}


def _call(path, remote="127.0.0.1", forwarded=None, **settings):
    request = RequestFactory().get(path, REMOTE_ADDR=remote)
    if forwarded:
        request.META["HTTP_X_FORWARDED_FOR"] = forwarded
    with override_settings(**settings):
        middleware = AdminNetworkMiddleware(lambda r: HttpResponse("ok"))
        return middleware(request)


def test_open_when_not_configured():
    assert _call("/admin/login/", remote="198.51.100.7").status_code == 200


@pytest.mark.parametrize("path", ["/admin", "/admin/", "/admin/login/"])
def test_outside_network_gets_404(path):
    from django.http import Http404

    with pytest.raises(Http404):
        _call(path, remote="198.51.100.7", ADMIN_ALLOWED_NETWORKS=["203.0.113.0/24"])


def test_allowed_network_and_other_paths_pass():
    allowed = {"ADMIN_ALLOWED_NETWORKS": ["203.0.113.0/24", "10.8.0.1"]}
    assert _call("/admin/", remote="203.0.113.9", **allowed).status_code == 200
    assert _call("/admin/", remote="10.8.0.1", **allowed).status_code == 200
    # Portal, komando, dan API tidak dibatasi.
    for path in ("/portal/", "/komando/", "/v1/", "/administrasi/"):
        assert _call(path, remote="198.51.100.7", **allowed).status_code == 200


def test_client_address_comes_from_trusted_proxy_hop():
    from django.http import Http404

    allowed = dict(PROXY, ADMIN_ALLOWED_NETWORKS=["203.0.113.0/24"])
    # Host nginx + nginx kontainer: alamat klien ada di posisi ke-2 dari belakang.
    ok = _call(
        "/admin/", remote="172.18.0.5", forwarded="203.0.113.9, 172.18.0.1", **allowed
    )
    assert ok.status_code == 200
    # Entri paling kiri dikirim klien sendiri dan tidak dipercaya.
    with pytest.raises(Http404):
        _call(
            "/admin/",
            remote="172.18.0.5",
            forwarded="203.0.113.9, 198.51.100.7, 172.18.0.1",
            **allowed,
        )


def test_invalid_network_fails_loudly():
    with pytest.raises(ImproperlyConfigured):
        _call("/admin/", ADMIN_ALLOWED_NETWORKS=["kantor"])
