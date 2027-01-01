import re
from urllib.parse import urlparse

import pytest
from django.core import mail
from django.core.cache import cache
from django.urls import reverse

from alokasi import enums, services
from alokasi.models import (
    Applicant,
    Application,
    ApplicationDocument,
    InfoPage,
    RequirementDocType,
)
from utils.app_links import officer_home

from .conftest import PASSWORD, pdf_file
from .test_workflow import approve_and_pay

S = enums.ApplicationStatus


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()
    yield
    cache.clear()


def login(client, applicant):
    assert client.login(username=applicant.user.username, password=PASSWORD)
    return client


# --------------------------------------------------------------------------
# Halaman publik
# --------------------------------------------------------------------------


def test_public_pages(client, plot, seeded):
    InfoPage.objects.create(
        category="tutorial",
        title="Cara daftar",
        video_url="https://youtu.be/dQw4w9WgXcQ",
    )
    for name, args in (
        ("portal:home", []),
        ("portal:plot_list", []),
        ("portal:plot_detail", [plot.code]),
        ("portal:services", []),
        ("portal:info_index", []),
        ("portal:info_category", ["regulasi"]),
        ("portal:info_detail", ["tahapan-permohonan-alokasi-tanah"]),
        ("portal:verify", []),
        ("portal:register", []),
        ("portal:login", []),
        ("portal:password_reset", []),
        ("portal:resend_activation", []),
    ):
        response = client.get(reverse(name, args=args))
        assert response.status_code == 200, name
    home = client.get(reverse("portal:home")).content.decode()
    assert "youtube-nocookie.com/embed/dQw4w9WgXcQ" in home
    assert (
        client.get(reverse("portal:info_category", args=["bukan"])).status_code == 404
    )


def test_plot_list_filters(client, make_plot):
    a = make_plot(
        name="Kavling Pariwisata",
        allocation_type=enums.AllocationType.OPEN,
        district="Galang",
    )
    b = make_plot(name="Kavling Industri", district="Bulang")
    make_plot(name="Tersembunyi", is_published=False)
    page = client.get(
        reverse("portal:plot_list"), {"jenis": "terbuka"}
    ).content.decode()
    assert a.code in page and b.code not in page and "Tersembunyi" not in page
    page = client.get(
        reverse("portal:plot_list"), {"kecamatan": "Bulang"}
    ).content.decode()
    assert b.code in page and a.code not in page


def _codes(client, **query):
    page = client.get(reverse("portal:plot_list"), query).context["page"]
    return [plot.code for plot in page]


def test_plot_list_covers_the_old_investment_map_filters(client, make_plot):
    """Saringan peta investasi lama semuanya ada di daftar lahan."""
    make_plot(
        code="SEWA-1",
        name="Gudang",
        district="Galang",
        offer_lease=True,
        offer_allocation=False,
        lease_rate_per_m2_year=7000,
        land_preparation_done=True,
        area_m2=15_000,
    )
    make_plot(
        code="ALOK-1",
        name="Industri",
        district="Bulang",
        offer_lease=False,
        offer_allocation=True,
        uwt_rate_per_m2_year=3000,
        has_technical_documents=True,
        area_m2=90_000,
    )
    assert _codes(client, skema="sewa") == ["SEWA-1"]
    assert _codes(client, skema="alokasi") == ["ALOK-1"]
    assert _codes(client, siap="1") == ["SEWA-1"]
    assert _codes(client, dokumen="1") == ["ALOK-1"]
    assert _codes(client, min="1,5", max="2") == ["SEWA-1"]
    assert _codes(client, q="industri bulang") == ["ALOK-1"]
    assert _codes(client, urut="tarif-asc") == ["ALOK-1", "SEWA-1"]
    assert _codes(client, urut="luas-desc") == ["ALOK-1", "SEWA-1"]
    # Isian ngawur tidak membuat halaman gagal.
    assert len(_codes(client, min="abc", max="NaN", urut="x", status="x")) == 2


def test_plot_list_only_saved_plots(client, applicant, make_plot):
    saved, other = make_plot(code="SIMPAN-1"), make_plot(code="LAIN-1")
    client.force_login(applicant.user)
    client.post(reverse("portal:plot_save", args=[saved.code]))
    assert _codes(client, simpan="1") == [saved.code]
    client.logout()
    assert len(_codes(client, simpan="1")) == 2
    assert other.code


def test_old_investment_map_address_redirects(client, make_plot):
    plot = make_plot()
    url = reverse("portal:investment_map")
    assert client.get(url).url == reverse("portal:plot_list") + "?status=tersedia"
    assert (
        client.get(url, {"skema": "sewa", "semua": "1", "asing": "x"}).url
        == reverse("portal:plot_list") + "?skema=sewa"
    )
    response = client.get(url, {"lahan": plot.code})
    assert response.url == f"{reverse('kawasan-public-map')}?lot={plot.code}"
    assert client.get(url, follow=True).status_code == 200


def test_unpublished_plot_hidden(client, make_plot):
    plot = make_plot(is_published=False)
    assert (
        client.get(reverse("portal:plot_detail", args=[plot.code])).status_code == 404
    )


def test_verify_document(client, filled_application, officer, verifier):
    services.submit(filled_application, filled_application.applicant.user)
    approve_and_pay(filled_application, officer, verifier)
    doc = filled_application.issued_documents.get(kind="kpt")
    response = client.get(reverse("portal:verify_token", args=[doc.token]))
    assert response.status_code == 200
    assert doc.number in response.content.decode()
    response = client.get(reverse("portal:verify"), {"code": str(doc.token)})
    assert doc.number in response.content.decode()
    missing = client.get(
        reverse("portal:verify"), {"code": "00000000-0000-0000-0000-000000000000"}
    )
    assert missing.status_code == 404


# --------------------------------------------------------------------------
# Akun
# --------------------------------------------------------------------------


def registration_data(**kwargs):
    data = {
        "email": "Baru@Contoh.id",
        "password1": "SandiSangatKuat#2026",
        "password2": "SandiSangatKuat#2026",
        "applicant_type": "badan_usaha",
        "name": "PT Baru",
        "nib": "1234567890123",
        "npwp": "",
        "nik": "2171010101900001",
        "pic_name": "Budi",
        "pic_position": "Direktur",
        "phone": "08123",
        "address": "Batam",
        "city": "Batam",
        "agree": "on",
    }
    data.update(kwargs)
    return data


def test_register_activate_login(client, seeded):
    response = client.post(reverse("portal:register"), registration_data())
    assert response.status_code == 200
    applicant = Applicant.objects.get(name="PT Baru")
    user = applicant.user
    assert user.email == "baru@contoh.id" and not user.is_active
    assert applicant.nik == "2171010101900001"
    assert user.groups.count() == 0

    assert not client.login(username="baru@contoh.id", password="SandiSangatKuat#2026")
    # Akun belum aktif: pesan aktivasi, bukan "sandi salah" (sandi benar saja).
    response = client.post(
        reverse("portal:login"),
        {"username": "baru@contoh.id", "password": "SandiSangatKuat#2026"},
    )
    assert "belum diaktifkan" in response.content.decode()
    response = client.post(
        reverse("portal:login"),
        {"username": "baru@contoh.id", "password": "SandiSalah#2026"},
    )
    assert "Surel/nama pengguna atau kata sandi salah" in response.content.decode()
    link = re.search(r"https?://\S+/portal/aktivasi/\S+/", mail.outbox[-1].body).group(
        0
    )
    path = urlparse(link).path
    # Membuka tautan (mis. oleh pemindai surel) belum mengaktifkan akun.
    assert client.get(path).status_code == 200
    user.refresh_from_db()
    assert not user.is_active
    assert client.post(path).status_code == 302
    user.refresh_from_db()
    assert user.is_active
    # Tautan sekali pakai.
    assert client.get(path).status_code == 400
    assert client.post(path).status_code == 400

    response = client.post(
        reverse("portal:login"),
        {"username": "BARU@contoh.id", "password": "SandiSangatKuat#2026"},
    )
    assert response.status_code == 302 and response.url == reverse("portal:dashboard")
    assert client.get(reverse("portal:dashboard")).status_code == 200


def test_register_validation(client, applicant):
    response = client.post(
        reverse("portal:register"),
        registration_data(
            email=applicant.user.email, nib="", password2="beda", nik="123"
        ),
    )
    form = response.context["form"]
    assert "email" in form.errors
    assert "nib" in form.errors
    assert "password2" in form.errors
    assert "nik" in form.errors


def _sign_in(client, username, **extra):
    return client.post(
        reverse("portal:login"), {"username": username, "password": PASSWORD, **extra}
    )


def test_officer_signs_in_at_portal_and_goes_to_work(client, officer):
    """Satu pintu masuk: petugas langsung diarahkan ke aplikasi kerjanya."""
    response = _sign_in(client, officer.username)
    assert response.status_code == 302
    assert response.url == officer_home(officer) and response.url != "/portal/akun/"
    assert "_auth_user_id" in client.session
    # Halaman masuk tidak ditampilkan lagi; halaman pemohon tetap tertutup.
    assert client.get(reverse("portal:login")).url == officer_home(officer)
    assert client.get(reverse("portal:dashboard")).status_code == 403


def test_officer_next_page_is_kept_only_outside_portal(client, officer):
    response = _sign_in(client, officer.username, next="/admin/kawasan/peta/")
    assert response.url == "/admin/kawasan/peta/"
    client.logout()
    response = _sign_in(client, officer.username, next="/portal/akun/")
    assert response.url == officer_home(officer)
    client.logout()
    response = _sign_in(client, officer.username, next="https://lain.example/admin/")
    assert response.url == officer_home(officer)


def test_account_without_any_access_cannot_sign_in(client, seeded, django_user_model):
    django_user_model.objects.create_user(username="kosong", password=PASSWORD)
    response = _sign_in(client, "kosong")
    assert response.status_code == 200
    assert "belum diberi akses ke aplikasi mana pun" in response.content.decode()
    assert "_auth_user_id" not in client.session


def test_login_is_throttled(client, seeded):
    for _ in range(10):
        client.post(
            reverse("portal:login"), {"username": "x@y.id", "password": "salah"}
        )
    assert (
        client.post(
            reverse("portal:login"), {"username": "x@y.id", "password": "salah"}
        ).status_code
        == 429
    )


@pytest.mark.parametrize(
    "hops,chain",
    [
        # Compose saja: nginx kontainer menambahkan alamat klien.
        (1, "{ip}"),
        # nginx host (TLS) -> nginx kontainer: entri terakhir = gateway docker.
        (2, "{ip}, 172.18.0.1"),
    ],
)
def test_throttle_per_visitor_behind_proxy(client, seeded, settings, hops, chain):
    # Di belakang proxy semua permintaan datang dari alamat proxy; kuota harus
    # tetap per pengunjung.
    settings.TRUST_PROXY_HEADERS = True
    settings.TRUSTED_PROXY_COUNT = hops
    data = {"username": "x@y.id", "password": "salah"}
    url = reverse("portal:login")

    def post(ip, prefix="", username="x@y.id"):
        forwarded = prefix + chain.format(ip=ip)
        return client.post(
            url, {**data, "username": username}, HTTP_X_FORWARDED_FOR=forwarded
        ).status_code

    for _ in range(10):
        assert post("203.0.113.5") == 200
    assert post("203.0.113.5") == 429
    # Alamat palsu di depan rantai tidak bisa dipakai untuk mengelak.
    assert post("203.0.113.5", prefix="198.51.100.1, ") == 429
    # Pengunjung lain (akun lain) tidak ikut terblokir. Akun yang sama tetap
    # tertahan dari alamat mana pun (batas per akun, lihat users.middleware).
    assert post("203.0.113.9", username="lain@y.id") == 200
    assert post("203.0.113.9") == 429


def test_client_ip_hop_count_bounds(rf, settings):
    from alokasi.views import _client_ip

    request = rf.get("/", HTTP_X_FORWARDED_FOR="203.0.113.5", REMOTE_ADDR="10.0.0.2")
    settings.TRUST_PROXY_HEADERS = True
    settings.TRUSTED_PROXY_COUNT = 3
    assert _client_ip(request) == "203.0.113.5"
    settings.TRUSTED_PROXY_COUNT = 0
    assert _client_ip(request) == "203.0.113.5"
    assert _client_ip(rf.get("/", REMOTE_ADDR="10.0.0.2")) == "10.0.0.2"
    settings.TRUST_PROXY_HEADERS = False
    assert _client_ip(request) == "10.0.0.2"


def test_email_links_use_public_url(client, seeded, applicant, settings):
    # Tautan surel memakai alamat publik, bukan Host dari proxy (port hilang).
    settings.OFFICER_UI_URL = "https://lahan.contoh.go.id"
    client.post(reverse("portal:register"), registration_data())
    assert "https://lahan.contoh.go.id/portal/aktivasi/" in mail.outbox[-1].body
    client.post(reverse("portal:password_reset"), {"email": applicant.user.email})
    assert "https://lahan.contoh.go.id/portal/atur-sandi/" in mail.outbox[-1].body


def test_password_reset_only_for_applicants(client, applicant, officer):
    client.post(reverse("portal:password_reset"), {"email": officer.email})
    assert len(mail.outbox) == 0
    client.post(reverse("portal:password_reset"), {"email": applicant.user.email})
    assert len(mail.outbox) == 1
    assert "/portal/atur-sandi/" in mail.outbox[0].body


def test_applicant_isolated_from_officer_app(client, applicant):
    login(client, applicant)
    assert client.get("/v1/auth/me/").status_code == 403
    response = client.get("/admin/")
    assert response.status_code == 302 and response.url == reverse("portal:dashboard")


def test_applicant_jwt_login_rejected(client, applicant):
    response = client.post(
        "/v1/auth/login/",
        {"username": applicant.user.username, "password": PASSWORD},
        content_type="application/json",
    )
    assert response.status_code == 403


def test_officer_sees_notice_on_applicant_pages(client, officer):
    client.force_login(officer)
    assert client.get(reverse("portal:dashboard")).status_code == 403


def test_profile_update(client, applicant):
    login(client, applicant)
    data = {
        "applicant_type": "badan_usaha",
        "name": "PT Contoh Baru",
        "nib": "999",
        "npwp": "",
        "nik": "",
        "pic_name": "Siti",
        "pic_position": "",
        "phone": "0778",
        "address": "Batam Centre",
        "city": "Batam",
    }
    assert client.post(reverse("portal:profile"), data).status_code == 302
    applicant.refresh_from_db()
    assert applicant.name == "PT Contoh Baru"
    assert applicant.user.first_name == "Siti"


# --------------------------------------------------------------------------
# Permohonan lewat portal
# --------------------------------------------------------------------------


def test_application_via_portal(client, applicant, plot):
    login(client, applicant)
    response = client.post(reverse("portal:application_create", args=[plot.code]))
    application = Application.objects.get(applicant=applicant)
    assert response.url == reverse(
        "portal:application_detail", args=[application.number]
    )
    detail = reverse("portal:application_detail", args=[application.number])
    assert client.get(detail).status_code == 200

    response = client.post(
        reverse("portal:application_edit", args=[application.number]),
        {
            "activity": "Gudang logistik",
            "investment_value": "1500000000",
            "workforce": "40",
            "development_months": "18",
            "description": "Gudang dan kantor.",
        },
    )
    assert response.status_code == 302

    # Unggah berkas yang tidak diizinkan ditolak.
    doc_type = (
        RequirementDocType.for_application(application).filter(is_required=True).first()
    )
    from django.core.files.uploadedfile import SimpleUploadedFile

    client.post(
        reverse("portal:document_upload", args=[application.number]),
        {"doc_type": doc_type.pk, "file": SimpleUploadedFile("virus.exe", b"MZ")},
    )
    assert not application.documents.exists()

    for doc_type in RequirementDocType.for_application(application).filter(
        is_required=True
    ):
        client.post(
            reverse("portal:document_upload", args=[application.number]),
            {"doc_type": doc_type.pk, "file": pdf_file("syarat.pdf")},
        )
    assert (
        application.documents.count()
        == RequirementDocType.for_application(application)
        .filter(is_required=True)
        .count()
    )
    document = application.documents.first()
    download = client.get(
        reverse("portal:document_download", args=[application.number, document.pk])
    )
    assert download.status_code == 200
    assert b"".join(download.streaming_content).startswith(b"%PDF")

    client.post(reverse("portal:application_submit", args=[application.number]))
    application.refresh_from_db()
    assert application.status == S.SUBMITTED
    plot.refresh_from_db()
    assert plot.status == enums.PlotStatus.RESERVED

    # Setelah diajukan, dokumen tidak bisa dihapus/diubah.
    client.post(
        reverse("portal:document_delete", args=[application.number, document.pk])
    )
    assert ApplicationDocument.objects.filter(pk=document.pk).exists()
    assert (
        client.get(
            reverse("portal:application_edit", args=[application.number])
        ).status_code
        == 302
    )

    client.post(reverse("portal:application_cancel", args=[application.number]))
    application.refresh_from_db()
    assert application.status == S.CANCELLED


def test_other_applicant_cannot_access(client, filled_application, make_applicant):
    other = make_applicant()
    login(client, other)
    number = filled_application.number
    document = filled_application.documents.first()
    assert (
        client.get(reverse("portal:application_detail", args=[number])).status_code
        == 404
    )
    assert (
        client.get(
            reverse("portal:document_download", args=[number, document.pk])
        ).status_code
        == 404
    )
    assert (
        client.post(reverse("portal:application_submit", args=[number])).status_code
        == 404
    )
    assert (
        client.post(reverse("portal:application_cancel", args=[number])).status_code
        == 404
    )


def test_login_required(client, filled_application):
    response = client.get(
        reverse("portal:application_detail", args=[filled_application.number])
    )
    assert response.status_code == 302
    assert response.url.startswith(reverse("portal:login"))


def test_invoice_and_issued_documents(
    client, filled_application, officer, verifier, make_applicant
):
    application = filled_application
    services.submit(application, application.applicant.user)
    services.start_verification(application, officer)
    from .conftest import score_all

    score_all(application, verifier, 85)
    services.approve(application, officer)
    login(client, application.applicant)

    invoice = application.invoices.first()
    pdf = client.get(reverse("portal:invoice_pdf", args=[invoice.number]))
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    response = client.post(
        reverse("portal:invoice_proof_upload", args=[invoice.number]),
        {"payment_proof": pdf_file("bukti.pdf")},
    )
    assert response.status_code == 302
    invoice.refresh_from_db()
    assert invoice.status == enums.InvoiceStatus.PROOF_UPLOADED
    assert (
        client.get(reverse("portal:invoice_proof", args=[invoice.number])).status_code
        == 200
    )

    for inv in application.invoices.all():
        services.verify_payment(inv, officer, "Rekening koran 20-10-2026")
    application.refresh_from_db()
    assert application.status == S.ISSUED
    kpt = application.issued_documents.get(kind="kpt")
    response = client.get(reverse("portal:issued_download", args=[kpt.token]))
    assert response.status_code == 200
    assert b"".join(response.streaming_content).startswith(b"%PDF")

    other = make_applicant()
    client.logout()
    login(client, other)
    assert (
        client.get(reverse("portal:issued_download", args=[kpt.token])).status_code
        == 404
    )
    assert (
        client.get(reverse("portal:invoice_pdf", args=[invoice.number])).status_code
        == 404
    )


def test_allocation_reporting_and_transfer(
    client, filled_application, officer, verifier, make_applicant
):
    application = filled_application
    services.submit(application, application.applicant.user)
    approve_and_pay(application, officer, verifier)
    allocation = application.allocation
    login(client, application.applicant)
    url = reverse("portal:allocation_detail", args=[allocation.pk])
    page = client.get(url)
    assert page.status_code == 200
    assert "Batas memulai pembangunan" in page.content.decode()

    # Daftar dokumen perizinan kini dikelola modul dokumen.
    land_use_url = reverse("dokumen_portal:land_use", args=[allocation.land_use.number])
    assert land_use_url in page.content.decode()

    client.post(
        reverse("portal:development_report_create", args=[allocation.pk]),
        {
            "progres-report_date": "2026-10-10",
            "progres-stage": "konstruksi",
            "progres-progress_percent": "15",
            "progres-description": "Pondasi",
        },
    )
    assert allocation.development_reports.count() == 1
    assert allocation.has_started_development
    response = client.post(
        reverse("portal:development_report_create", args=[allocation.pk]),
        {
            "progres-report_date": "2026-10-10",
            "progres-stage": "konstruksi",
            "progres-progress_percent": "150",
            "progres-description": "x",
        },
    )
    assert allocation.development_reports.count() == 1
    assert response.status_code == 200
    form = response.context["development_form"]
    assert form.errors["progress_percent"] and form["stage"].value() == "konstruksi"

    recipient = make_applicant(name="PT Penerima")
    response = client.post(
        reverse("portal:transfer_create", args=[allocation.pk]),
        {"recipient_email": "tidak@ada.id", "transfer_reason": "Jual beli"},
    )
    assert "harus sudah memiliki akun" in response.content.decode()
    response = client.post(
        reverse("portal:transfer_create", args=[allocation.pk]),
        {
            "recipient_email": recipient.user.email.upper(),
            "transfer_reason": "Jual beli",
        },
    )
    transfer = Application.objects.get(service_type=enums.ServiceType.TRANSFER)
    assert response.url == reverse("portal:application_detail", args=[transfer.number])
    assert transfer.recipient == recipient

    # Penerima hak hanya melihat setelah diajukan.
    client.logout()
    login(client, recipient)
    assert (
        client.get(
            reverse("portal:application_detail", args=[transfer.number])
        ).status_code
        == 404
    )
    Application.objects.filter(pk=transfer.pk).update(
        status=S.SUBMITTED, officer_note="Catatan internal pemegang"
    )
    detail = reverse("portal:application_detail", args=[transfer.number])
    page = client.get(detail)
    assert page.status_code == 200
    html = page.content.decode()
    # Penerima hak tidak melihat dokumen, tagihan, maupun catatan pemegang hak.
    assert "Dokumen persyaratan" not in html
    assert "Catatan internal pemegang" not in html
    assert not page.context["documents"] and not page.context["invoices"]
    assert "Setujui peralihan" in html
    accept = reverse("portal:application_accept_transfer", args=[transfer.number])
    assert client.get(accept).status_code == 405
    client.post(accept)
    transfer.refresh_from_db()
    assert transfer.recipient_accepted_at is not None
    assert "Setujui peralihan" not in client.get(detail).content.decode()
    # Bukan pemegang: tidak bisa membuka alokasi.
    assert client.get(url).status_code == 404

    # Pemegang hak tidak dapat menyetujui atas nama penerima; pihak lain 404.
    Application.objects.filter(pk=transfer.pk).update(recipient_accepted_at=None)
    client.logout()
    login(client, application.applicant)
    assert "Menunggu persetujuan penerima hak" in client.get(detail).content.decode()
    client.post(accept)
    transfer.refresh_from_db()
    assert transfer.recipient_accepted_at is None
    client.logout()
    login(client, make_applicant(name="Pihak Lain"))
    assert client.post(accept).status_code == 404
    assert client.get(detail).status_code == 404


def test_application_detail_shows_missing_documents(client, applicant, plot):
    application = services.create_allocation_application(applicant, plot)
    login(client, applicant)
    page = client.get(
        reverse("portal:application_detail", args=[application.number])
    ).content.decode()
    assert "Dokumen wajib belum diunggah" in page


def test_logout_by_typed_address_redirects_without_logging_out(client, applicant):
    login(client, applicant)
    response = client.get(reverse("portal:logout"))
    assert response.status_code == 302
    assert response.url == reverse("portal:home")
    assert client.get(reverse("portal:dashboard")).status_code == 200

    response = client.post(reverse("portal:logout"))
    assert response.status_code == 302
    assert client.get(reverse("portal:dashboard")).status_code == 302


@pytest.mark.django_db
def test_login_redirect_keeps_full_query(client):
    response = client.get("/portal/investasi/permintaan/?status=baru&hal=2")
    assert response.status_code == 302
    assert response.url == (
        "/portal/masuk/"
        "?next=%2Fportal%2Finvestasi%2Fpermintaan%2F%3Fstatus%3Dbaru%26hal%3D2"
    )


def _profile_data(**extra):
    data = {
        "applicant_type": "badan_usaha",
        "name": "PT Nama Diganti",
        "nib": "999",
        "npwp": "",
        "nik": "",
        "pic_name": "Siti",
        "pic_position": "",
        "phone": "0778-111",
        "address": "Alamat Diganti",
        "city": "Batam",
    }
    data.update(extra)
    return data


@pytest.mark.parametrize("status", [S.SUBMITTED, S.VERIFYING, S.APPROVED, S.PAID])
def test_profile_identity_locked_while_application_in_process(
    client, applicant, filled_application, status
):
    Application.objects.filter(pk=filled_application.pk).update(status=status)
    original_name, original_address = applicant.name, applicant.address
    login(client, applicant)
    page = client.get(reverse("portal:profile")).content.decode()
    assert "dikunci" in page
    assert client.post(reverse("portal:profile"), _profile_data()).status_code == 302
    applicant.refresh_from_db()
    assert applicant.name == original_name
    assert applicant.address == original_address
    # Kontak tetap boleh diperbarui.
    assert applicant.phone == "0778-111"


def test_profile_lock_ignores_direct_post_of_identity_fields(
    client, applicant, filled_application
):
    """Laporan pentest temuan 4: kunci identitas ditegakkan di server.

    POST langsung yang mengirim jenis pemohon, NIB, NIK, dan nama lain tidak
    mengubah apa pun, dan aturan validasi field terkunci (mis. NIB wajib) tidak
    menghalangi pembaruan kontak.
    """
    Application.objects.filter(pk=filled_application.pk).update(status=S.VERIFYING)
    type(applicant).objects.filter(pk=applicant.pk).update(
        applicant_type=enums.ApplicantType.COMPANY, nib=""
    )
    applicant.refresh_from_db()
    before = {
        f: getattr(applicant, f) for f in ("applicant_type", "name", "nib", "nik")
    }
    login(client, applicant)
    response = client.post(
        reverse("portal:profile"),
        _profile_data(
            applicant_type=enums.ApplicantType.PERSON,
            nib="",
            nik="1234567890123456",
            phone="0778-222",
        ),
    )
    assert response.status_code == 302
    applicant.refresh_from_db()
    assert {f: getattr(applicant, f) for f in before} == before
    assert applicant.phone == "0778-222"


@pytest.mark.parametrize("status", [S.DRAFT, S.REVISION, S.ISSUED, S.REJECTED])
def test_profile_identity_editable_otherwise(
    client, applicant, filled_application, status
):
    Application.objects.filter(pk=filled_application.pk).update(status=status)
    login(client, applicant)
    assert client.post(reverse("portal:profile"), _profile_data()).status_code == 302
    applicant.refresh_from_db()
    assert applicant.name == "PT Nama Diganti"


def test_profile_identity_locked_for_transfer_recipient(
    client, applicant, filled_application, make_applicant
):
    recipient = make_applicant(active=True)
    Application.objects.filter(pk=filled_application.pk).update(
        status=S.APPROVED, recipient=recipient
    )
    name = recipient.name
    login(client, recipient)
    client.post(reverse("portal:profile"), _profile_data())
    recipient.refresh_from_db()
    assert recipient.name == name


def test_document_upload_is_capped_per_application(
    client, applicant, plot, monkeypatch
):
    from alokasi import views
    from alokasi.models import ApplicationDocument, RequirementDocType

    monkeypatch.setattr(views, "MAX_DOCUMENTS_PER_APPLICATION", 2)
    login(client, applicant)
    client.post(reverse("portal:application_create", args=[plot.code]))
    application = Application.objects.get(applicant=applicant)
    doc_type = RequirementDocType.for_application(application).first()
    url = reverse("portal:document_upload", args=[application.number])
    for _attempt in range(4):
        client.post(url, {"doc_type": doc_type.pk, "file": pdf_file("syarat.pdf")})
    assert ApplicationDocument.objects.filter(application=application).count() == 2
