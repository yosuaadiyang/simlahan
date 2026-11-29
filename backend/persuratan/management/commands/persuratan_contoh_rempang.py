"""Data contoh persuratan (fiktif, aman diulang).

python manage.py persuratan_contoh_rempang          # buat
python manage.py persuratan_contoh_rempang --hapus  # hapus

Memerlukan akun contoh ``contoh.persuratan`` dan ``contoh.administrator``
(``pengguna_contoh``). Membuat kop ``CONTOH``, pejabat contoh, jalur baku,
pendaftaran akun yang menunggu, dan surat ``[CONTOH] …`` di setiap tahap:
draf, menunggu pemeriksa, revisi, ditolak, menunggu Document Control, dan
terbit (dengan riwayat revisi, lampiran PDF, dan foto).
"""

import datetime

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand
from django.db import transaction
from django.test import override_settings
from django.utils import timezone

from dokumen.management.commands.dokumen_contoh_rempang import signature_png
from dokumen.models import SavedSignature
from persuratan import enums, render, services
from persuratan.models import (
    ApprovalRoute,
    Letter,
    Letterhead,
    LetterType,
    Official,
    RouteStep,
    StaffSignup,
)
from utils.group_permissions import UserGroup
from utils.sample_files import delete_files, pdf_upload, png_upload

DOMAIN = "contoh.simlahan.invalid"
MARK = "[CONTOH]"
KOP_CODE = "CONTOH"
CREATOR = "contoh.persuratan"
REVIEWER = "contoh.administrator"
SIGNER = "contoh.direktur"
SIGNUP_EMAIL = f"calon.pegawai@{DOMAIN}"
LOCMEM = "django.core.mail.backends.locmem.EmailBackend"

BODY = (
    "<p>Sehubungan dengan kegiatan penataan lahan di kawasan Rempang, bersama "
    "ini kami sampaikan hal-hal berikut untuk ditindaklanjuti.</p>"
    "<p>Surat ini adalah <strong>data contoh fiktif</strong> untuk latihan "
    "SimLahan.</p>"
)


def sample_letters():
    return Letter.objects.filter(subject__startswith=MARK)


def delete_letters() -> int:
    count = 0
    for letter in sample_letters().prefetch_related("attachments"):
        delete_files(letter.final_file, *(a.file for a in letter.attachments.all()))
        letter.delete()
        count += 1
    return count


class Command(BaseCommand):
    help = "Buat atau hapus data contoh persuratan"

    def add_arguments(self, parser):
        parser.add_argument("--hapus", action="store_true", help="Hapus data contoh")

    def handle(self, *args, **options):
        # Surel ditampung di memori: data contoh tidak pernah mengirim surel.
        with override_settings(EMAIL_BACKEND=LOCMEM):
            if options["hapus"]:
                self._delete()
            else:
                self._create()

    # ------------------------------------------------------------------
    # Hapus
    # ------------------------------------------------------------------

    @transaction.atomic
    def _delete(self):
        letters = delete_letters()
        ApprovalRoute.objects.filter(name__startswith=MARK).delete()
        StaffSignup.objects.filter(email__iendswith=f"@{DOMAIN}").delete()
        Official.objects.filter(user__email__iendswith=f"@{DOMAIN}").delete()
        for kop in Letterhead.objects.filter(code=KOP_CODE):
            delete_files(kop.header_image, kop.footer_image)
            kop.delete()
        self.stdout.write(f"{letters} surat contoh persuratan dihapus.")

    # ------------------------------------------------------------------
    # Buat
    # ------------------------------------------------------------------

    def _create(self):
        User = get_user_model()
        creator = User.objects.filter(username=CREATOR).first()
        reviewer = User.objects.filter(username=REVIEWER).first()
        if creator is None or reviewer is None:
            self.stdout.write(
                "Akun contoh belum ada: jalankan pengguna_contoh lalu perintah ini lagi."
            )
            return
        with transaction.atomic():
            kop = self._letterhead()
            signer = self._people(creator, reviewer)
            self._route(reviewer, signer)
            self._signup()
        if sample_letters().exists():
            self.stdout.write("Surat contoh persuratan sudah ada.")
            return
        people = {"creator": creator, "reviewer": reviewer, "signer": signer}
        for builder in (
            self._draft,
            self._waiting_review,
            self._revision,
            self._rejected,
            self._waiting_control,
            self._published,
        ):
            with transaction.atomic():
                builder(people, kop)
        self.stdout.write(f"{sample_letters().count()} surat contoh persuratan dibuat.")

    def _letterhead(self) -> Letterhead:
        kop, created = Letterhead.objects.get_or_create(
            code=KOP_CODE,
            defaults={
                "name": "PT Contoh Persuratan Rempang (CONTOH)",
                "address": "Jl. Contoh Raya No. 1, Rempang, Batam",
                "phone": "0778-000000",
                "email": f"sekretariat@{DOMAIN}",
                "website": f"https://{DOMAIN}",
                "nib": "9120000000099",
                "npwp": "00.000.000.0-000.000",
                "bank_name": "Bank Contoh",
                "account_name": "PT Contoh Persuratan Rempang",
                "account_number": "0000000000",
            },
        )
        if created:
            kop.footer_image.save(
                "kop-bawah-contoh.png",
                png_upload("Kop bawah CONTOH", size=(1200, 90), color="#0b5fcc"),
                save=True,
            )
        return kop

    def _people(self, creator, reviewer):
        User = get_user_model()
        group = Group.objects.get_or_create(
            pk=UserGroup.STAF_PERSURATAN, defaults={"name": "Staf Persuratan"}
        )[0]
        signer = User.objects.filter(username=SIGNER).first()
        if signer is None:
            signer = User(username=SIGNER, email=f"direktur@{DOMAIN}")
            signer.set_unusable_password()
        signer.first_name, signer.last_name = "Contoh", "Direktur"
        signer.is_active = True
        signer.is_staff = True
        signer.department_name = "Akun contoh"
        signer.save()
        signer.groups.set([group])
        rows = (
            (creator, "Staf Sekretariat", "Sekretariat", False, True),
            (reviewer, "Kepala Bagian Umum", "Bagian Umum", True, False),
            (signer, "Direktur Utama", "Direksi", True, False),
        )
        for user, position, unit, approve, control in rows:
            Official.objects.update_or_create(
                user=user,
                defaults={
                    "position": position,
                    "unit": unit,
                    "can_approve": approve,
                    "is_document_control": control,
                    "is_active": True,
                },
            )
        for user in (reviewer, signer):
            SavedSignature.objects.get_or_create(
                user=user,
                defaults={"name": render.person_name(user), "image": signature_png()},
            )
        return signer

    def _route(self, reviewer, signer):
        route, created = ApprovalRoute.objects.get_or_create(
            name=f"{MARK} Jalur surat dinas",
            defaults={
                "type_codes": "A.1.1, A.1.2, A.1.3",
                "signer1": signer,
                "note": "Pemeriksa Kepala Bagian Umum, ditandatangani Direktur Utama.",
            },
        )
        if created:
            RouteStep.objects.create(route=route, order=1, user=reviewer)

    def _signup(self):
        StaffSignup.objects.get_or_create(
            email=SIGNUP_EMAIL,
            defaults={
                "name": "Calon Pegawai Contoh",
                "position": "Staf Administrasi",
                "unit": "Bagian Umum",
                "password": make_password(None),
            },
        )

    # ------------------------------------------------------------------
    # Surat contoh
    # ------------------------------------------------------------------

    def _letter(self, people, kop, code, subject, **extra) -> Letter:
        letter = Letter.objects.create(
            creator=people["creator"],
            letter_type=LetterType.objects.get(code=code),
            unit="Sekretariat",
            letterhead=kop,
            subject=f"{MARK} {subject}",
            addressee="Kepala Kantor Contoh Pertanahan",
            addressee_position="Kepala Kantor",
            address="Jl. Contoh No. 2\nBatam",
            body=BODY,
            signer1=people["signer"],
            carbon_copies=["Direktur Utama (sebagai laporan)", "Arsip"],
            keywords="contoh, latihan",
            **extra,
        )
        services.log(letter, enums.Action.CREATED, actor=people["creator"])
        services.set_chain(letter, [people["reviewer"].pk])
        return letter

    def _send(self, letter, user, mode=""):
        letter.refresh_from_db()
        services.record_preview(letter, user)
        services.submit(letter, user, mode=mode)
        letter.refresh_from_db()

    def _decide(self, letter, user, decision, note=""):
        services.decide(letter, user, decision, note)
        letter.refresh_from_db()

    def _draft(self, people, kop):
        self._letter(people, kop, "A.1.1", "Permohonan data bidang tanah")

    def _waiting_review(self, people, kop):
        day = timezone.localdate() + datetime.timedelta(days=7)
        letter = self._letter(
            people,
            kop,
            "A.1.2",
            "Undangan rapat koordinasi penataan lahan",
            invitees=[
                "Kepala Bagian Umum",
                "Kepala Bagian Hukum",
                "Koordinator lapangan",
            ],
            field_values={
                "hari_tanggal": day.isoformat(),
                "waktu": "09.00 WIB – selesai",
                "tempat": "Ruang rapat lantai 2 (contoh)",
                "acara": ["Pembukaan", "Paparan progres", "Diskusi dan tindak lanjut"],
            },
        )
        self._send(letter, people["creator"])

    def _revision(self, people, kop):
        letter = self._letter(
            people,
            kop,
            "C.1.2",
            "Tagihan sewa lahan triwulan III",
            field_values={
                "rincian": [
                    {
                        "uraian": "Sewa lahan 2.500 m²",
                        "jumlah": "3",
                        "satuan": "bulan",
                        "harga": "12500000",
                    },
                    {
                        "uraian": "Biaya administrasi",
                        "jumlah": "1",
                        "satuan": "paket",
                        "harga": "250000",
                    },
                ],
                "jatuh_tempo": (
                    timezone.localdate() + datetime.timedelta(days=30)
                ).isoformat(),
            },
        )
        self._send(letter, people["creator"])
        self._decide(
            letter,
            people["reviewer"],
            enums.Decision.REVISE,
            "Lengkapi nomor perjanjian sewa pada isi surat.",
        )

    def _rejected(self, people, kop):
        letter = self._letter(people, kop, "A.1.3", "Pemberitahuan perubahan jadwal")
        self._send(letter, people["creator"])
        self._decide(
            letter,
            people["reviewer"],
            enums.Decision.REJECT,
            "Jadwal tidak jadi berubah; surat tidak perlu dikirim.",
        )

    def _inspection(self, people, kop) -> Letter:
        letter = self._letter(
            people,
            kop,
            "D.1.3",
            "Berita acara peninjauan lapangan persil contoh",
            enclosure="1 berkas",
            field_values={
                "tanggal_tinjau": timezone.localdate().isoformat(),
                "lokasi": "Kampung Contoh, Rempang",
                "peserta": ["Petugas lapangan contoh", "Perwakilan warga contoh"],
            },
        )
        creator = people["creator"]
        services.add_attachment(
            letter,
            png_upload("Foto peninjauan CONTOH"),
            creator,
            kind=letter.attachments.model.Kind.IMAGE,
            field_key="foto",
        )
        services.add_attachment(
            letter, pdf_upload("Lampiran peta persil CONTOH"), creator
        )
        return letter

    def _waiting_control(self, people, kop):
        letter = self._inspection(people, kop)
        self._send(letter, people["creator"])
        self._decide(letter, people["reviewer"], enums.Decision.APPROVE, "Sesuai.")
        self._decide(letter, people["signer"], enums.Decision.APPROVE)

    def _published(self, people, kop):
        creator = people["creator"]
        letter = self._letter(
            people,
            kop,
            "A.1.1",
            "Pemberitahuan hasil verifikasi data bidang",
            nature=enums.Nature.URGENT,
        )
        self._send(letter, creator)
        self._decide(
            letter,
            people["reviewer"],
            enums.Decision.REVISE,
            "Tambahkan tembusan ke Bagian Hukum.",
        )
        letter.carbon_copies = letter.carbon_copies + ["Kepala Bagian Hukum"]
        letter.save(update_fields=["carbon_copies", "modified_at"])
        services.log(letter, enums.Action.UPDATED, actor=creator)
        self._send(letter, creator, mode=enums.ResubmitMode.CONTINUE)
        self._decide(
            letter, people["reviewer"], enums.Decision.APPROVE, "Sudah sesuai."
        )
        self._decide(letter, people["signer"], enums.Decision.APPROVE)
        services.publish(letter, creator, date=timezone.localdate(), letterhead=kop)
