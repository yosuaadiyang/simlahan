import json

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import DataError, IntegrityError, transaction
from django.http import Http404
from django.utils.translation import gettext_lazy as _
from rest_framework import parsers, status, viewsets
from rest_framework.exceptions import ParseError, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.serializers import as_serializer_error
from rest_framework.views import exception_handler


class AtomicTransactionMixin:
    @transaction.atomic
    def dispatch(self, request, *args, **kwargs):
        return super().dispatch(request, *args, **kwargs)

    def handle_exception(self, exc):
        response = super().handle_exception(exc)
        # DRF mengubah galat menjadi respons 4xx, sehingga atomic() mengira
        # semuanya berhasil dan menyimpan data yang baru sebagian tertulis.
        transaction.set_rollback(True)
        return response


class AtomicTransactionModelViewSet(AtomicTransactionMixin, viewsets.ModelViewSet):
    """Viewset that combines AtomicTransactionMixin and rest_framework.viewsets.ModelViewSet"""

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        # Badan JSON berupa list/angka membuat create()/update() kustom gagal
        # 500 saat memanggil request.data.get(...); laporkan sebagai 400.
        if self.action in ("create", "update", "partial_update") and not isinstance(
            request.data, dict
        ):
            raise ParseError(_("Request body must be a JSON object."))


class MultiPartJsonParser(parsers.MultiPartParser):
    def parse(self, stream, media_type=None, parser_context=None):
        result = super().parse(
            stream, media_type=media_type, parser_context=parser_context
        )

        try:
            data = json.loads(result.data["data"])
        except (KeyError, TypeError, ValueError):
            raise ParseError(
                _("The multipart request must contain a JSON 'data' field.")
            )

        # Flatten the result.files MultiValueDict.
        # If the "files" is not flatten, the serializer would receive the data like this:
        # <MultiValueDict: {'file': [<InMemoryUploadedFile: filename.jpg (image/jpeg)>]}>
        # The serializer wouldn't find the file because the value is an array, not a single File
        files = {}
        for key in result.files.keys():
            files[key] = result.files.get(key)

        return parsers.DataAndFiles(data, files)


def integrityerror_exception_handler(exc, context):
    # Aturan yang diperiksa model saat menyimpan (mis. unit layanan peruntukan
    # harus sama dengan unit sewa) adalah kesalahan isian, bukan galat server.
    if isinstance(exc, DjangoValidationError):
        exc = ValidationError(as_serializer_error(exc))

    response = exception_handler(exc, context)

    # Pesan bawaan get_object_or_404 ("No Lease matches the given query.")
    # berbahasa Inggris dan menyebut nama model; pengguna cukup tahu datanya
    # tidak ada (atau sudah dihapus / bukan wewenangnya).
    if isinstance(exc, Http404) and response is not None:
        response.data = {"detail": _("Data not found or already deleted.")}

    if isinstance(exc, IntegrityError) and not response:
        # Detail basis data (nama constraint, nilai penabrak) tidak diikutkan:
        # tidak boleh bocor ke klien API.
        response = Response(
            {"detail": _("Data integrity error")},
            status=status.HTTP_400_BAD_REQUEST,
        )

    # Nilai di luar jangkauan kolom (angka terlalu besar, teks terlalu panjang,
    # format interval salah) adalah kesalahan masukan, bukan galat server.
    if isinstance(exc, DataError) and not response:
        response = Response(
            {"detail": _("Invalid data")},
            status=status.HTTP_400_BAD_REQUEST,
        )

    return response


class LeaseServiceUnitWriteMixin:
    """Tulis/hapus data turunan sewa hanya oleh anggota unit layanan sewanya.

    Membaca lintas unit tetap boleh (sama dengan IsMemberOfSameServiceUnit),
    tetapi membuat, mengubah, memindahkan, dan menghapus catatan turunan sewa
    (komentar, keputusan, lampiran, penagihan) dibatasi ke unit sewa itu, baik
    untuk sewa lama (objek yang ada) maupun sewa tujuan (isi permintaan).
    """

    # Jalur atribut dari objek ke Lease, mis. "lease" atau "inspection.lease".
    lease_path = "lease"
    # Beberapa jalur bila satu catatan menyentuh lebih dari satu sewa
    # (mis. relasi sewa: from_lease dan to_lease). Semua sewa diperiksa.
    lease_paths: tuple[str, ...] = ()

    def _paths(self):
        return self.lease_paths or (self.lease_path,)

    def _lease_from(self, data=None, instance=None, path=None):
        first, *rest = (path or self.lease_path).split(".")
        if data is not None and first in data:
            obj = data[first]
        else:
            obj = getattr(instance, first, None) if instance is not None else None
        for part in rest:
            obj = getattr(obj, part, None) if obj is not None else None
        return obj

    def _require_unit(self, lease):
        from leasing.permissions import user_in_service_unit

        if lease is not None and not user_in_service_unit(
            self.request.user, lease.service_unit
        ):
            raise PermissionDenied(
                _("Cannot change data belonging to a different service unit")
            )

    def perform_create(self, serializer):
        for path in self._paths():
            self._require_unit(
                self._lease_from(data=serializer.validated_data, path=path)
            )
        super().perform_create(serializer)

    def perform_update(self, serializer):
        for path in self._paths():
            self._require_unit(
                self._lease_from(instance=serializer.instance, path=path)
            )
            self._require_unit(
                self._lease_from(
                    data=serializer.validated_data,
                    instance=serializer.instance,
                    path=path,
                )
            )
        super().perform_update(serializer)

    def perform_destroy(self, instance):
        for path in self._paths():
            self._require_unit(self._lease_from(instance=instance, path=path))
        super().perform_destroy(instance)
