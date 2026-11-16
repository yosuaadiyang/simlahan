"""Admin aset lahan: poin tugas, data rumah tangga, raw-id lintas unit, log audit.

- Poin tugas hanya masuk setelah alur "Menunggu verifikasi" -> "Selesai" oleh
  pemverifikasi sah; tugas tidak bisa dibuat/diubah langsung "Selesai".
- Nama kepala rumah tangga (data pengadaan) tidak tampil di peta/laporan hunian
  bagi pengguna tanpa izin lihat rumah tangga terdampak.
- Kewajiban pajak unit lain tidak bisa dipilih lewat widget raw-id transaksi.
- Kode akses pengaduan dan token tautan peta tidak tersimpan di log audit.
"""

import datetime

import pytest
from auditlog.models import LogEntry
from django.contrib.contenttypes.models import ContentType
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from asetlahan import enums
from asetlahan.models import (
    Grievance,
    LandTransaction,
    MapShare,
    ResettlementSite,
    ResettlementUnit,
    Task,
    TaxObligation,
)
from asetlahan.tests.conftest import make_user, square
from operasi.models import TaskPoint
from pengadaan.models import AcquisitionProject, AffectedHousehold
from utils.group_permissions import UserGroup

pytestmark = pytest.mark.django_db


def _task_data(task_or_none, **values):
    today = timezone.localdate().isoformat()
    data = {
        "title": "Tugas uji",
        "task_type": "administrasi",
        "priority": "normal",
        "status": enums.TaskStatus.NEW,
        "progress": 0,
        "point_value": 1000000,
        "start_date": today,
        "due_date": today,
    }
    data.update(values)
    return data


def _post(user, url, data):
    client = Client()
    client.force_login(user)
    response = client.post(url, data)
    assert response.status_code == 302, (
        response.context["adminform"].form.errors if response.context else response
    )


def test_task_points_need_report_and_verification(seeded, units):
    giver = make_user("pemberi", UserGroup.PETUGAS_ASET, units=[units[0]])
    worker = make_user("pekerja", UserGroup.PETUGAS_LAPANGAN, units=[units[0]])
    korwil = make_user("korwil", UserGroup.KOORDINATOR_WILAYAH, units=[units[0]])
    add_url = reverse("admin:asetlahan_task_add")

    # Dibuat langsung "Selesai" untuk rekan: status tidak diterima.
    _post(
        giver,
        add_url,
        _task_data(
            None,
            title="T1",
            status=enums.TaskStatus.DONE,
            progress=100,
            assignee=worker.pk,
            service_unit=units[0].pk,
        ),
    )
    # Dibuat "Selesai" untuk diri sendiri: menjadi "Menunggu verifikasi".
    _post(
        korwil,
        add_url,
        _task_data(
            None,
            title="T2",
            status=enums.TaskStatus.DONE,
            progress=100,
            assignee=korwil.pk,
            service_unit=units[0].pk,
        ),
    )
    first = Task.objects.get(title="T1")
    second = Task.objects.get(title="T2")
    assert first.status == enums.TaskStatus.NEW
    assert second.status == enums.TaskStatus.REPORTED
    assert not TaskPoint.objects.exists()

    # Pemberi tugas memverifikasi laporan: poin baru dibagikan.
    Task.objects.filter(pk=first.pk).update(status=enums.TaskStatus.REPORTED)
    _post(
        giver,
        reverse("admin:asetlahan_task_change", args=[first.pk]),
        _task_data(
            first,
            title="T1",
            status=enums.TaskStatus.DONE,
            progress=100,
            assignee=worker.pk,
            service_unit=units[0].pk,
        ),
    )
    first.refresh_from_db()
    assert first.status == enums.TaskStatus.DONE
    assert set(
        TaskPoint.objects.filter(task=first).values_list("user__username", flat=True)
    ) == {"pemberi", "pekerja"}
    assert not TaskPoint.objects.filter(task=second).exists()


def test_hunian_hides_household_name_without_permission(client, officer, admin, units):
    project = AcquisitionProject.objects.create(name="Proyek uji")
    household = AffectedHousehold.objects.create(
        project=project, head_name="KEPALA KELUARGA UJI"
    )
    site = ResettlementSite.objects.create(
        name="Kawasan A", service_unit=units[0], geometry=square()
    )
    ResettlementUnit.objects.create(
        site=site,
        unit_number="A1",
        household=household,
        geometry=square(104.5),
        status="dihuni",
    )
    assert not officer.has_perm("pengadaan.view_affectedhousehold")

    client.force_login(officer)
    layer = client.get(reverse("asetlahan-map-layer", args=["hunian"]))
    report = client.get(
        reverse("asetlahan-reports"), {"data": "hunian", "format": "csv"}
    )
    assert layer.status_code == 200 and report.status_code == 200
    assert "KEPALA KELUARGA UJI" not in layer.content.decode()
    assert "KEPALA KELUARGA UJI" not in report.content.decode()

    client.force_login(admin)
    layer = client.get(reverse("asetlahan-map-layer", args=["hunian"]))
    report = client.get(
        reverse("asetlahan-reports"), {"data": "hunian", "format": "csv"}
    )
    assert "KEPALA KELUARGA UJI" in layer.content.decode()
    assert "KEPALA KELUARGA UJI" in report.content.decode()


def test_transaction_cannot_link_tax_of_other_unit(client, officer, units, make_asset):
    foreign = make_asset(code="AST-LUARUNIT", service_unit=units[1])
    tax = TaxObligation.objects.create(
        asset=foreign,
        tax_type="pbb",
        period="2026",
        amount=1,
        due_date=datetime.date(2026, 12, 1),
    )
    own = make_asset(code="AST-SENDIRI", service_unit=units[0])
    client.force_login(officer)
    response = client.post(
        reverse("admin:asetlahan_landtransaction_add"),
        {
            "transaction_type": "pajak",
            "date": "2026-01-01",
            "amount": "5",
            "asset": own.pk,
            "tax": tax.pk,
            "service_unit": units[0].pk,
            "counterparty": "",
            "account_code": "",
            "reference": "",
            "description": "",
            "cost_center": "",
        },
    )
    assert response.status_code == 200  # form ditampilkan ulang dengan galat
    assert "tax" in response.context["adminform"].form.errors
    assert not LandTransaction.objects.filter(tax=tax).exists()


def test_access_secrets_are_not_written_to_audit_log(seeded, units):
    grievance = Grievance.objects.create(
        subject="Pengaduan uji",
        description="Isi",
        complainant_name="Pelapor",
        service_unit=units[0],
    )
    share = MapShare.objects.create(title="Tautan uji")
    for obj, secret in (
        (grievance, grievance.access_code),
        (share, str(share.token)),
    ):
        assert secret
        entries = LogEntry.objects.filter(
            content_type=ContentType.objects.get_for_model(obj),
            object_pk=str(obj.pk),
        )
        assert entries.exists()
        for entry in entries:
            assert secret not in str(entry.changes)
