"""Isi dokumen rahasia tidak bocor lewat jalur samping.

- Halaman ubah dokumen TTE rahasia tidak menampilkan isi (body) kepada
  pengguna yang juga ditolak pratinjau PDF-nya.
- Umpan aktivitas (admin, inline, dasbor) mengikuti aturan permintaan unduh:
  alasan permintaan unduh dokumen rahasia orang lain tidak terlihat.
- Token tautan tanda tangan penerima tidak tersimpan di log audit.
"""

import pytest
from auditlog.models import LogEntry
from django.contrib.admin.sites import site as admin_site
from django.contrib.contenttypes.models import ContentType
from django.urls import reverse

from dokumen import downloads, enums, services, signing
from dokumen.models import Activity, DocumentRecipient, DocumentTemplate
from utils.group_permissions import UserGroup

from .conftest import pdf_upload, record_of

pytestmark = pytest.mark.django_db

BODY_MARK = "ISI-RAHASIA-UJI"
REASON_MARK = "ALASAN-RAHASIA-UJI"


@pytest.fixture
def secret_signing(dokumen_seeded, land_use, officer):
    document = signing.create(
        user=officer,
        title="Pernyataan rahasia",
        template=DocumentTemplate.objects.get(name__istartswith="Surat pernyataan"),
        land_use=land_use,
        extra={"batas_waktu": "6 bulan"},
    )
    document.confidentiality = enums.Confidentiality.SECRET
    document.body = f"<p>{BODY_MARK}</p>"
    document.save()
    return document


def test_secret_signing_body_hidden_on_change_page(
    client, secret_signing, verifier, officer
):
    url = reverse("admin:dokumen_signingdocument_change", args=[secret_signing.pk])
    client.force_login(verifier)
    response = client.get(url)
    assert response.status_code == 200
    assert BODY_MARK.encode() not in response.content

    # Penyusun dokumen tetap melihat isinya.
    client.force_login(officer)
    response = client.get(url)
    assert response.status_code == 200
    assert BODY_MARK.encode() in response.content


def test_activity_feed_hides_secret_download_reason(
    rf, client, land_use, officer, make_officer
):
    secret = services.officer_upload(
        record_of(land_use, "perjanjian"),
        officer,
        pdf_upload(title="Perjanjian"),
        verify_now=True,
    )
    download = downloads.request_download(
        land_use.holder.user,
        version=secret,
        purpose=enums.DownloadPurpose.FINANCING,
        reason=f"{REASON_MARK} untuk bank",
    )
    assert download.confidentiality == enums.Confidentiality.SECRET
    viewer = make_officer("hukum_lihat", UserGroup.PETUGAS_HUKUM)
    assert viewer.has_perm("dokumen.view_activity")

    request = rf.get("/")
    request.user = viewer
    activities = admin_site._registry[Activity].get_queryset(request)
    assert not activities.filter(download=download).exists()

    client.force_login(viewer)
    dashboard = client.get(reverse("dokumen-dashboard"))
    assert dashboard.status_code == 200
    assert REASON_MARK.encode() not in dashboard.content

    # Pejabat penyetuju unduhan rahasia tetap melihatnya.
    approver = make_officer("penyetuju", UserGroup.PAAKAYTTAJA)
    request.user = approver
    activities = admin_site._registry[Activity].get_queryset(request)
    assert activities.filter(download=download).exists()


def test_signing_token_not_written_to_audit_log(secret_signing):
    recipient = DocumentRecipient.objects.create(
        document=secret_signing, name="Penerima uji", email="penerima@contoh.invalid"
    )
    entries = LogEntry.objects.filter(
        content_type=ContentType.objects.get_for_model(DocumentRecipient),
        object_pk=str(recipient.pk),
    )
    assert entries.exists()
    for entry in entries:
        assert str(recipient.token) not in str(entry.changes)
        assert recipient.token.hex not in str(entry.changes)


def test_request_page_hides_documents_outside_view_rights(
    client, land_use, officer, make_officer, secret_signing
):
    """Audit F-002: halaman minta-unduh tidak menampilkan judul & kerahasiaan
    dokumen yang tidak boleh dilihat pengguna staf."""
    record = record_of(land_use, "perjanjian")
    version = services.officer_upload(
        record, officer, pdf_upload(title="Perjanjian"), verify_now=True
    )
    outsider = make_officer("persuratan", UserGroup.STAF_PERSURATAN)
    outsider.is_staff = True
    outsider.save()
    version_url = reverse("dokumen-staff-request", args=["versi", version.pk])
    signing_url = reverse("dokumen-staff-request", args=["dokumen", secret_signing.pk])

    client.force_login(outsider)
    for url in (version_url, signing_url):
        response = client.get(url)
        assert response.status_code == 404
        assert land_use.title.encode() not in response.content
        assert b"Pernyataan rahasia" not in response.content
        assert client.post(url, {"purpose": "lainnya", "reason": "x"}).status_code == (
            404
        )

    # Petugas yang berhak melihat berkas tetap mendapat formulirnya.
    officer.is_staff = True
    officer.save()
    client.force_login(officer)
    response = client.get(version_url)
    assert response.status_code == 200
    assert land_use.title.encode() in response.content
