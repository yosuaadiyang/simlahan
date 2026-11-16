"""NIK pemohon tersimpan terenkripsi; log audit tidak boleh menyimpan aslinya."""

import pytest
from auditlog.models import LogEntry
from django.contrib.contenttypes.models import ContentType

from alokasi.models import Applicant

pytestmark = pytest.mark.django_db

NIK = "3201010101010001"


def test_applicant_nik_masked_in_audit_log(make_applicant):
    applicant = make_applicant(nik=NIK)
    applicant.nik = "3201010101010002"
    applicant.save()
    entries = LogEntry.objects.filter(
        content_type=ContentType.objects.get_for_model(Applicant),
        object_pk=str(applicant.pk),
    )
    assert entries.count() >= 2
    for entry in entries:
        text = str(entry.changes)
        assert NIK not in text
        assert "3201010101010002" not in text
    assert "nik" in entries.order_by("pk").last().changes
