"""Jatah NIK bentrok menutup pengujian NIK satu per satu.

Setelah jatah NIK terdata habis, NIK yang belum terdata juga ditolak (API dan
impor berkas). Tanpa itu, jawaban 201 vs 400 tetap membedakan NIK terdata di
Korwil lain dari NIK baru walau pembatasan sudah aktif.
"""

import pytest
from django.contrib.gis.geos import Point

from asetlahan.importers import AssetImportError
from operasi import views
from operasi.importers import _charge_nik_conflicts
from operasi.models import Resident

from .conftest import login

pytestmark = pytest.mark.django_db

REGISTERED = "1234567890123456"


def _create(client, korwil, nik, name="Warga uji"):
    return client.post(
        "/komando/api/warga/", {"nama": name, "nik": nik, "korwil": korwil.pk}
    )


def test_api_rejects_every_nik_after_quota_is_spent(
    field, other_field, korwil, korwil_b
):
    response = _create(login(other_field), korwil_b, REGISTERED, "Warga B")
    assert response.status_code == 201, response.content

    prober = login(field)
    assert _create(prober, korwil, "9999999999999990").status_code == 201
    for _ in range(views.NIK_CONFLICT_LIMIT):
        assert _create(prober, korwil, REGISTERED).status_code == 400
    assert views.nik_quota_exhausted(field)

    # NIK belum terdata pun ditolak dengan pesan yang sama selama jendela.
    fresh = _create(prober, korwil, "8888888888888888")
    probe = _create(prober, korwil, REGISTERED)
    assert fresh.status_code == probe.status_code == 400
    assert fresh.json() == probe.json()
    assert Resident.objects.filter(korwil=korwil).count() == 1

    # Tanpa NIK, pendataan tetap berjalan.
    response = prober.post(
        "/komando/api/warga/", {"nama": "Tanpa NIK", "korwil": korwil.pk}
    )
    assert response.status_code == 201, response.content


def test_import_rejects_nik_rows_after_quota_is_spent(field, korwil):
    from utils import ratelimit

    for _ in range(views.NIK_CONFLICT_LIMIT):
        ratelimit.consume(f"operasi:nik:{field.pk}", views.NIK_CONFLICT_LIMIT, 3600)
    rows = [({"nama": "Baru", "nik": "7777777777777777"}, Point(104.1, 0.8))]
    with pytest.raises(AssetImportError):
        _charge_nik_conflicts(rows, field, Resident.objects.none())
    # Baris tanpa NIK tidak terpengaruh.
    _charge_nik_conflicts(
        [({"nama": "Tanpa NIK"}, Point(104.1, 0.8))], field, Resident.objects.none()
    )
