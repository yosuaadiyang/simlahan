from django.db import models
from django.utils.translation import gettext_lazy as _


class Status(models.TextChoices):
    DRAFT = "draf", _("Draf")
    REVIEW = "menunggu_persetujuan", _("Menunggu persetujuan")
    SIGNATURE = "menunggu_ttd", _("Menunggu tanda tangan")
    CONTROL = "menunggu_dc", _("Menunggu Document Control")
    REVISION = "revisi", _("Revisi")
    REJECTED = "ditolak", _("Ditolak")
    PUBLISHED = "terbit", _("Terbit")


# Surat yang masih bisa diubah pembuatnya.
EDITABLE_STATUSES = (Status.DRAFT, Status.REVISION)
# Surat yang sedang berjalan di jalur persetujuan.
ROUTING_STATUSES = (Status.REVIEW, Status.SIGNATURE)


class StepKind(models.TextChoices):
    REVIEWER = "pemeriksa", _("Pemeriksa")
    SIGNER1 = "ttd1", _("Penanda tangan")
    SIGNER2 = "ttd2", _("Penanda tangan 2")


SIGNER_KINDS = (StepKind.SIGNER1, StepKind.SIGNER2)


class StepStatus(models.TextChoices):
    WAITING = "menunggu", _("Menunggu")
    APPROVED = "setuju", _("Setuju")
    REVISION = "revisi", _("Minta revisi")
    REJECTED = "tolak", _("Tolak")


class Decision(models.TextChoices):
    APPROVE = "setuju", _("Setuju")
    REVISE = "revisi", _("Kembalikan untuk revisi")
    REJECT = "tolak", _("Tolak")


class ResubmitMode(models.TextChoices):
    CONTINUE = "lanjut", _("Lanjutkan dari peminta revisi")
    RESTART = "ulang", _("Mulai ulang dari pemeriksa pertama")


class RevisionResult(models.TextChoices):
    ACCEPTED = "diterima", _("Diterima")
    REJECTED = "ditolak", _("Ditolak")


class Nature(models.TextChoices):
    """Sifat surat (kecepatan penanganan)."""

    ORDINARY = "biasa", _("Biasa")
    URGENT = "segera", _("Segera")
    VERY_URGENT = "sangat_segera", _("Sangat segera")
    CONFIDENTIAL = "rahasia", _("Rahasia")


class Classification(models.TextChoices):
    """Klasifikasi keamanan & akses dokumen."""

    OPEN = "biasa", _("Biasa / terbuka")
    LIMITED = "terbatas", _("Terbatas")
    SECRET = "rahasia", _("Rahasia")
    TOP_SECRET = "sangat_rahasia", _("Sangat rahasia")


class Layout(models.TextChoices):
    LETTER = "surat", _("Surat (nomor, hal, kepada Yth.)")
    DOCUMENT = "naskah", _("Naskah berjudul (keputusan, berita acara, surat tugas)")


class FieldType(models.TextChoices):
    TEXT = "teks", _("Teks singkat")
    PARAGRAPH = "paragraf", _("Paragraf")
    NUMBER = "angka", _("Angka")
    MONEY = "uang", _("Uang (Rp)")
    DATE = "tanggal", _("Tanggal")
    CHOICE = "pilihan", _("Pilihan")
    RICH = "teks_kaya", _("Teks berformat")
    NUMBERED = "daftar_bernomor", _("Daftar bernomor")
    BULLETS = "daftar_butir", _("Daftar berbutir")
    ITEMS = "tabel_item", _("Tabel item & harga")
    IMAGES = "gambar", _("Gambar")


class SignupStatus(models.TextChoices):
    PENDING = "menunggu", _("Menunggu persetujuan")
    APPROVED = "disetujui", _("Disetujui")
    REJECTED = "ditolak", _("Ditolak")


class Action(models.TextChoices):
    CREATED = "dibuat", _("Dibuat")
    UPDATED = "diubah", _("Diubah")
    PREVIEWED = "pratinjau", _("Pratinjau dibuat")
    SUBMITTED = "dikirim", _("Dikirim ke jalur persetujuan")
    RESUBMITTED = "dikirim_ulang", _("Dikirim ulang setelah revisi")
    APPROVED = "disetujui", _("Disetujui")
    SIGNED = "ditandatangani", _("Ditandatangani")
    REVISION = "revisi", _("Dikembalikan untuk revisi")
    REJECTED = "ditolak", _("Ditolak")
    RETURNED = "dikembalikan_dc", _("Dikembalikan Document Control")
    PUBLISHED = "terbit", _("Diterbitkan")
    ATTACHED = "lampiran", _("Lampiran diunggah")
    DOWNLOADED = "diunduh", _("Diunduh")
