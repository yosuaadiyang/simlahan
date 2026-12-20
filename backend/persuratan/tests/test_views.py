"""Halaman petugas, akses per peran, akun pegawai, dan verifikasi publik."""

import io

import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.urls import reverse

from persuratan import accounts, enums, services
from persuratan.models import Letter, LetterAttachment, PersuratanSettings, StaffSignup
from utils.group_permissions import UserGroup
from utils.sample_files import image_bytes, pdf_bytes

from .conftest import PASSWORD, decide, send

D = enums.Decision


def login(client, user):
    client.force_login(user)
    return client


def compose_data(people, kop, **extra):
    from persuratan.models import LetterType

    letter_type = LetterType.objects.get(code="A.1.1")
    data = {
        "letter_type": letter_type.pk,
        "category": letter_type.category_id,
        "nature": "biasa",
        "classification": "biasa",
        "letterhead": kop.pk,
        "subject": "Permohonan data",
        "addressee": "Kepala Kantor",
        "body": "<p>Isi {{ surat.kepada }}</p>",
        "signer1": people["signer"].pk,
        "is_plh": "False",
        "reviewers": f"{people['reviewer1'].pk}",
        "aksi": "simpan",
    }
    data.update(extra)
    return data


def test_compose_preview_send_decide_publish(client, people, kop):
    login(client, people["creator"])
    response = client.post(reverse("persuratan-new"), compose_data(people, kop))
    assert response.status_code == 302
    letter = Letter.objects.get()
    assert letter.status == enums.Status.DRAFT
    assert list(letter.steps.values_list("user_id", flat=True)) == [
        people["reviewer1"].pk,
        people["signer"].pk,
    ]
    # Kirim tanpa pratinjau ditolak.
    edit = reverse("persuratan-edit", args=[letter.number])
    client.post(edit, compose_data(people, kop, aksi="kirim"))
    letter.refresh_from_db()
    assert letter.status == enums.Status.DRAFT
    preview = client.get(reverse("persuratan-preview", args=[letter.number]))
    assert preview["Content-Type"] == "application/pdf"
    assert b"".join(preview).startswith(b"%PDF")
    page = client.get(edit + "?pratinjau=1").content.decode()
    assert "ps-preview" in page and 'id="btnSend" data-aksi="kirim">' in page
    client.post(edit, compose_data(people, kop, aksi="kirim"))
    letter.refresh_from_db()
    assert letter.status == enums.Status.REVIEW

    login(client, people["reviewer1"])
    tasks = client.get(reverse("persuratan-tasks")).content.decode()
    assert letter.number in tasks
    client.post(
        reverse("persuratan-decide", args=[letter.number]), {"decision": "setuju"}
    )
    login(client, people["signer"])
    client.post(
        reverse("persuratan-decide", args=[letter.number]), {"decision": "setuju"}
    )
    letter.refresh_from_db()
    assert letter.status == enums.Status.CONTROL

    login(client, people["dc"])
    queue = client.get(reverse("persuratan-queue")).content.decode()
    assert letter.number in queue
    detail = client.get(reverse("persuratan-detail", args=[letter.number]))
    assert "Terbitkan dokumen" in detail.content.decode()
    client.post(
        reverse("persuratan-publish", args=[letter.number]),
        {"letter_number": "", "letter_date": "2026-11-29", "letterhead": kop.pk},
    )
    letter.refresh_from_db()
    assert letter.status == enums.Status.PUBLISHED
    assert letter.letter_number == "001/A.1.1/MEG/XI/2026"
    pdf = client.get(reverse("persuratan-pdf", args=[letter.number]))
    assert b"".join(pdf.streaming_content).startswith(b"%PDF")


def test_changing_letter_type_reloads_without_saving_or_errors(client, people, kop):
    """Memilih jenis surat memuat ulang isian khususnya tanpa menyimpan draft
    dan tanpa menandai isian lain yang memang belum diisi."""
    from persuratan.models import LetterType

    letter_type = LetterType.objects.get(code="A.1.1")
    login(client, people["creator"])
    response = client.post(
        reverse("persuratan-new"),
        {
            "category": letter_type.category_id,
            "letter_type": letter_type.pk,
            "aksi": "jenis",
        },
    )
    assert response.status_code == 200
    page = response.content.decode()
    assert "errornote" not in page and "errorlist" not in page
    assert f'<option value="{letter_type.pk}" selected' in page
    assert not Letter.objects.exists()


def test_published_letter_links_to_public_verification(client, people, make_letter):
    letter = make_letter()
    letter.status = enums.Status.PUBLISHED
    letter.save(update_fields=["status"])
    login(client, people["creator"])
    page = client.get(reverse("persuratan-detail", args=[letter.number])).content
    verify = reverse("persuratan-verify", args=[letter.verify_token])
    assert verify.encode() in page


def test_unknown_body_field_is_rejected(client, people, kop):
    login(client, people["creator"])
    response = client.post(
        reverse("persuratan-new"),
        compose_data(people, kop, body="<p>{{ surat.tidak_ada }}</p>"),
    )
    assert response.status_code == 200
    assert "surat.tidak_ada" in response.content.decode()
    assert not Letter.objects.exists()


def test_letter_visibility(client, people, make_letter, make_person):
    letter = send(make_letter(reviewers=("reviewer1",)), people["creator"])
    url = reverse("persuratan-detail", args=[letter.number])
    for name, status in (
        ("creator", 200),
        ("reviewer1", 200),
        ("signer", 200),
        ("dc", 200),
        ("other", 404),
        ("reviewer2", 404),
    ):
        assert login(client, people[name]).get(url).status_code == status, name
    outsider = make_person("hukum", group=UserGroup.PETUGAS_HUKUM)
    assert login(client, outsider).get(url).status_code == 403
    assert (
        login(client, people["other"]).get(reverse("persuratan-all")).status_code == 403
    )
    assert (
        login(client, people["other"]).get(reverse("persuratan-queue")).status_code
        == 403
    )


def test_only_creator_edits_while_editable(client, people, make_letter):
    letter = make_letter(reviewers=("reviewer1",))
    edit = reverse("persuratan-edit", args=[letter.number])
    assert login(client, people["reviewer1"]).get(edit).status_code == 404
    send(letter, people["creator"])
    response = login(client, people["creator"]).get(edit)
    assert response.status_code == 302
    delete = reverse("persuratan-delete", args=[letter.number])
    assert client.post(delete).status_code == 403


def test_attachment_validation(people, make_letter):
    letter = make_letter()
    creator = people["creator"]
    with pytest.raises(Exception, match="bukan PDF"):
        services.add_attachment(
            letter, SimpleUploadedFile("a.txt", b"x", "text/plain"), creator
        )
    with pytest.raises(Exception, match="rusak"):
        services.add_attachment(
            letter,
            SimpleUploadedFile("a.pdf", b"bukan pdf", "application/pdf"),
            creator,
        )
    item = services.add_attachment(
        letter,
        SimpleUploadedFile("a.pdf", pdf_bytes("Uji"), "application/pdf"),
        creator,
    )
    assert item.size > 0 and len(item.sha256) == 64
    with pytest.raises(Exception, match="PNG/JPG"):
        services.add_attachment(
            letter,
            SimpleUploadedFile("f.png", pdf_bytes("x"), "image/png"),
            creator,
            kind=LetterAttachment.Kind.IMAGE,
            field_key="foto",
        )
    services.add_attachment(
        letter,
        SimpleUploadedFile("f.png", image_bytes("Foto"), "image/png"),
        creator,
        kind=LetterAttachment.Kind.IMAGE,
        field_key="foto",
    )
    config = PersuratanSettings.load()
    config.max_attachment_mb = 0
    config.save()
    with pytest.raises(Exception, match="MB"):
        services.add_attachment(
            letter,
            SimpleUploadedFile("b.pdf", pdf_bytes("Uji"), "application/pdf"),
            creator,
        )
    with pytest.raises(Exception):
        services.add_attachment(
            letter,
            SimpleUploadedFile("c.pdf", pdf_bytes("Uji"), "application/pdf"),
            people["other"],
        )


def test_profile_signature_upload(client, people):
    from dokumen.models import SavedSignature

    login(client, people["creator"])
    upload = SimpleUploadedFile("ttd.png", image_bytes("TTD"), "image/png")
    response = client.post(
        reverse("persuratan-profile"),
        {"name": "Pembuat", "image": upload, "kembali": "https://jahat.test/"},
    )
    assert response.status_code == 302
    assert response["Location"] == reverse("persuratan-profile")
    saved = SavedSignature.objects.get(user=people["creator"])
    assert saved.image.startswith("data:image/png;base64,")


def test_verify_page(client, people, make_letter, kop):
    letter = send(
        make_letter(reviewers=("reviewer1",), classification="rahasia"),
        people["creator"],
    )
    url = reverse("persuratan-verify", args=[letter.verify_token])
    assert client.get(url).status_code == 404
    decide(letter, people["reviewer1"], D.APPROVE)
    decide(letter, people["signer"], D.APPROVE)
    services.publish(letter, people["dc"], letterhead=kop)
    letter.refresh_from_db()
    page = client.get(url).content.decode()
    assert letter.letter_number in page
    assert letter.final_sha256 in page
    assert "Pemberitahuan uji" not in page  # hal surat rahasia disembunyikan
    assert "noindex" in page


# --------------------------------------------------------------------------
# Akun pegawai
# --------------------------------------------------------------------------


def test_signup_requires_company_domain_and_admin_approval(client, seeded, make_person):
    admin_user = make_person("admin", group=UserGroup.PAAKAYTTAJA)
    url = reverse("persuratan-signup")
    assert "belum dibuka" in client.get(url).content.decode()
    config = PersuratanSettings.load()
    config.signup_domains = "pt.test"
    config.save()
    data = {
        "email": "baru@lain.test",
        "name": "Pegawai Baru",
        "password1": "SandiKuat!2026x",
        "password2": "SandiKuat!2026x",
    }
    client.post(url, data)
    assert not StaffSignup.objects.exists()
    data["email"] = "Baru@PT.test"
    response = client.post(url, data)
    assert "Pendaftaran terkirim" in response.content.decode()
    signup = StaffSignup.objects.get()
    assert signup.email == "baru@pt.test" and signup.password != data["password1"]
    user = accounts.approve_signup(signup, admin_user)
    assert user.is_staff and user.check_password(data["password1"])
    assert user.groups.filter(pk=UserGroup.STAF_PERSURATAN).exists()
    signup.refresh_from_db()
    assert signup.password == "" and signup.status == enums.SignupStatus.APPROVED
    assert client.login(username="baru@pt.test", password=data["password1"])


def test_activation_link_sets_first_password(client, seeded):
    from persuratan.forms import OfficialAdminForm

    form = OfficialAdminForm(
        data={
            "email": "pejabat@pt.test",
            "full_name": "Pejabat Baru",
            "position": "Manajer",
            "can_approve": "on",
            "is_active": "on",
        }
    )
    assert form.is_valid(), form.errors
    user = form.save_user()
    official = form.save(commit=False)
    official.user = user
    official.save()
    assert not user.has_usable_password() and user.is_staff

    mail.outbox.clear()
    response = client.post(
        reverse("persuratan-activate"), {"email": "tidak.ada@pt.test"}
    )
    assert "sudah dikirim" in response.content.decode()
    assert not mail.outbox
    client.post(reverse("persuratan-activate"), {"email": "pejabat@pt.test"})
    assert len(mail.outbox) == 1
    link = [w for w in mail.outbox[0].body.split() if "/akun/persuratan/" in w][0]
    path = link[link.index("/akun/") :]
    page = client.get(path)
    assert "Buat sandi" in page.content.decode()
    client.post(
        path, {"new_password1": "SandiKuat!2026x", "new_password2": "SandiKuat!2026x"}
    )
    user.refresh_from_db()
    assert user.check_password("SandiKuat!2026x")
    # Tautan tidak bisa dipakai dua kali.
    assert "tidak sah" in client.get(path).content.decode()


def test_login_page_links(client, seeded):
    page = client.get("/admin/login/").content.decode()
    assert reverse("persuratan-activate") in page
    assert reverse("persuratan-signup") not in page
    config = PersuratanSettings.load()
    config.signup_domains = "pt.test"
    config.save()
    assert reverse("persuratan-signup") in client.get("/admin/login/").content.decode()


# --------------------------------------------------------------------------
# Data contoh
# --------------------------------------------------------------------------


def test_sample_command_cycle(seeded, make_person):
    from django.contrib.auth.models import Group

    User = get_user_model()
    creator = User.objects.create_user(
        "contoh.persuratan", "persuratan@contoh.simlahan.invalid", PASSWORD
    )
    creator.groups.add(Group.objects.get(pk=UserGroup.STAF_PERSURATAN))
    reviewer = User.objects.create_user(
        "contoh.administrator", "administrator@contoh.simlahan.invalid", PASSWORD
    )
    reviewer.groups.add(Group.objects.get(pk=UserGroup.PAAKAYTTAJA))
    for user in (creator, reviewer):
        user.is_staff = True
        user.save()
    call_command("persuratan_contoh_rempang", stdout=io.StringIO())
    statuses = sorted(Letter.objects.values_list("status", flat=True))
    assert statuses == sorted(
        [
            enums.Status.DRAFT,
            enums.Status.REVIEW,
            enums.Status.REVISION,
            enums.Status.REJECTED,
            enums.Status.CONTROL,
            enums.Status.PUBLISHED,
        ]
    )
    call_command("persuratan_contoh_rempang", stdout=io.StringIO())
    assert Letter.objects.count() == 6
    assert StaffSignup.objects.count() == 1
    call_command("persuratan_contoh_rempang", "--hapus", stdout=io.StringIO())
    assert not Letter.objects.exists()
    assert not StaffSignup.objects.exists()
