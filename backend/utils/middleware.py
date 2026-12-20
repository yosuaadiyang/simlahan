import ipaddress

from auditlog.context import set_actor
from auditlog.middleware import AuditlogMiddleware
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.http import Http404, HttpResponseBadRequest
from django.http.multipartparser import MultiPartParserError
from django.middleware.gzip import GZipMiddleware
from django.utils.functional import SimpleLazyObject
from django.utils.translation import gettext as _
from rest_framework.views import APIView

from utils.client_ip import client_ip


def admin_networks():
    """Jaringan yang boleh membuka /admin/ (kosong = semua)."""
    networks = []
    for raw in getattr(settings, "ADMIN_ALLOWED_NETWORKS", []) or []:
        value = raw.strip()
        if not value:
            continue
        try:
            networks.append(ipaddress.ip_network(value, strict=False))
        except ValueError as error:
            raise ImproperlyConfigured(
                f"ADMIN_ALLOWED_NETWORKS berisi nilai tidak sah: {value!r}"
            ) from error
    return networks


class AdminNetworkMiddleware:
    """Panel /admin/ hanya untuk jaringan di ADMIN_ALLOWED_NETWORKS.

    Klien dari luar mendapat 404 agar keberadaan panel tidak terlihat (laporan
    pentest temuan 1). Alamat klien diambil dari hop proxy tepercaya.
    """

    PREFIX = "/admin/"

    def __init__(self, get_response):
        self.get_response = get_response
        self.networks = admin_networks()

    def __call__(self, request):
        if self.networks and (
            request.path == self.PREFIX[:-1] or request.path.startswith(self.PREFIX)
        ):
            try:
                address = ipaddress.ip_address(client_ip(request))
            except ValueError:
                raise Http404
            if address.version == 6 and address.ipv4_mapped:
                address = address.ipv4_mapped
            if not any(address in network for network in self.networks):
                raise Http404
        return self.get_response(request)


class CustomAuditlogMiddleware(AuditlogMiddleware):
    @staticmethod
    def _get_remote_addr(request):
        # Upstream memakai entri X-Forwarded-For paling kiri, yang dikirim
        # klien sendiri; catatan audit memakai hop proxy tepercaya yang sama
        # dengan kuota & catatan unduhan (utils.client_ip).
        if settings.AUDITLOG_DISABLE_REMOTE_ADDR:
            return None
        return client_ip(request) or None

    def __call__(self, request):
        remote_addr = self._get_remote_addr(request)

        user = SimpleLazyObject(lambda: getattr(request, "user", None))

        context = set_actor(actor=user, remote_addr=remote_addr)

        with context:
            return self.get_response(request)


FORM_CONTENT_TYPES = ("application/x-www-form-urlencoded", "multipart/form-data")


def _has_null(querydict) -> bool:
    return any(
        "\x00" in key or any("\x00" in value for value in values)
        for key, values in querydict.lists()
    )


class RejectNullBytesMiddleware:
    """Tolak karakter NUL pada parameter URL, isian formulir, dan JSON.

    PostgreSQL tidak dapat menyimpan atau mencari teks ber-NUL, sehingga nilai
    seperti ``?q=%00`` yang diteruskan ke kueri menghasilkan galat 500. Nilai
    ini tidak pernah sah, jadi ditolak dengan 400 sebelum mencapai view.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        if self._contains_null(request, view_func):
            return HttpResponseBadRequest(
                _("Permintaan memuat karakter yang tidak sah."),
                content_type="text/plain; charset=utf-8",
            )
        return None

    def _contains_null(self, request, view_func) -> bool:
        if _has_null(request.GET):
            return True
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return False
        content_type = request.content_type or ""
        if content_type == "multipart/form-data" and _is_drf_view(view_func):
            # Membaca request.POST di sini menghabiskan stream sehingga parser
            # multipart DRF (isian "data" berisi JSON) tidak lagi berjalan.
            # Serializer DRF sudah menolak NUL lewat validator CharField.
            return False
        if content_type in FORM_CONTENT_TYPES:
            try:
                return _has_null(request.POST)
            except MultiPartParserError:
                # Biarkan view/parser yang melaporkan badan permintaan rusak.
                return False
        if content_type.endswith("json"):
            return _json_body_has_null(request)
        return False


def _json_body_has_null(request) -> bool:
    # Hanya badan kecil; unggahan besar dibaca view lewat stream.
    try:
        length = int(request.META.get("CONTENT_LENGTH") or 0)
    except ValueError:
        return False
    limit = settings.DATA_UPLOAD_MAX_MEMORY_SIZE or 0
    if 0 < length <= limit:
        return b"\\u0000" in request.body or b"\x00" in request.body
    return False


def _is_drf_view(view_func) -> bool:
    view_class = getattr(view_func, "cls", None)
    return isinstance(view_class, type) and issubclass(view_class, APIView)


class DynamicNoCacheMiddleware:
    """Respons dinamis tanpa ``Cache-Control`` → ``private, no-cache``.

    Data SimLahan berubah terus (layar real time). Tanpa header ini, peramban,
    URLCache aplikasi iOS, atau proxy di depan server boleh menyimpan respons
    JSON/HTML dan menampilkan data lama. ``no-cache`` tetap mengizinkan
    salinan disimpan untuk luring, tetapi wajib dicek ulang ke server setiap
    dipakai. Respons yang sudah menentukan cache sendiri (berkas privat
    ``no-store``, admin ``never_cache``) tidak diubah.
    """

    SKIP_PREFIXES = ("/static/", "/media/")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if not response.has_header("Cache-Control") and not request.path.startswith(
            self.SKIP_PREFIXES
        ):
            response["Cache-Control"] = "private, no-cache"
        return response


class CompressDynamicMiddleware(GZipMiddleware):
    """Kompres gzip untuk HTML/JSON/GeoJSON dinamis (data peta jauh lebih cepat
    sampai di HP: GeoJSON biasanya menyusut 80–90%).

    Memakai GZipMiddleware Django yang menambah panjang acak (mitigasi BREACH),
    tetapi hanya untuk respons teks utuh: unduhan berkas (respons streaming,
    foto, PDF, KMZ) tidak dikompres ulang agar tidak memboroskan CPU dan tetap
    punya Content-Length. Berkas statis dikompres nginx.
    """

    TEXT_TYPES = (
        "text/html",
        "text/plain",
        "text/csv",
        "application/json",
        "application/geo+json",
        "application/javascript",
        "text/javascript",
        "application/manifest+json",
        "application/xml",
    )

    def process_response(self, request, response):
        if response.streaming:
            return response
        content_type = response.get("Content-Type", "").split(";")[0].strip().lower()
        if content_type not in self.TEXT_TYPES:
            return response
        return super().process_response(request, response)
