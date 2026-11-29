"""Pilihan tetap modul Kerja Sama Kawasan."""

from django.db import models
from django.utils.translation import gettext_lazy as _

# Jalur paralel per lot: tiap jalur 5 langkah (indeks 0–4); langkah terakhir
# berarti selesai/terbit.
HPL_STEPS = (
    _("Belum diajukan"),
    _("Permohonan HPL"),
    _("Pengukuran & pemetaan"),
    _("Pemeriksaan tanah"),
    _("SK & sertipikat HPL terbit"),
)
PL_STEPS = (
    _("Belum"),
    _("Pengajuan"),
    _("Verifikasi otoritas kawasan"),
    _("Proses penetapan"),
    _("PL terbit"),
)
CC_STEPS = (
    _("Belum dimulai"),
    _("Identifikasi bidang"),
    _("Verifikasi & validasi"),
    _("Penyelesaian"),
    _("Clean & Clear"),
)
TRACK_DONE = 4


def step_choices(steps):
    return [(index, f"{index} · {label}") for index, label in enumerate(steps)]


class Track(models.TextChoices):
    PARTNERSHIP = "kerja_sama", _("Kerja sama")
    HPL = "hpl", _("HPL")
    PL = "pl", _("PL otoritas kawasan")
    CC = "cc", _("Clean & Clear")


TRACK_STEPS = {
    Track.HPL: HPL_STEPS,
    Track.PL: PL_STEPS,
    Track.CC: CC_STEPS,
}


class PublicVisibility(models.TextChoices):
    AUTO = "auto", _("Otomatis (ikut tahap)")
    SHOW = "ya", _("Ya, tampil sebagai sudah ada kegiatan")
    HIDE = "tidak", _("Tidak, sembunyikan dari portal")


class PublicStatus(models.TextChoices):
    AVAILABLE = "tersedia", _("Tersedia")
    VERIFYING = "verifikasi", _("Ada pengajuan LoI (verifikasi)")
    RESERVED = "dipesan", _("Sudah dipesan")
    ACTIVE = "kegiatan", _("Sudah ada kegiatan")
    INFO = "info", _("Hubungi pengelola")


PUBLIC_STATUS_COLORS = {
    PublicStatus.AVAILABLE: "#22a563",
    PublicStatus.VERIFYING: "#e8b21c",
    PublicStatus.RESERVED: "#e8742a",
    PublicStatus.ACTIVE: "#3a78d6",
    PublicStatus.INFO: "#8c9aa8",
}

# Status publik yang masih menerima pengajuan LoI.
LOI_OPEN_STATUSES = (PublicStatus.AVAILABLE, PublicStatus.VERIFYING)


class RegisterStatus(models.TextChoices):
    LOI = "loi", _("Sudah LoI")
    BOOKING = "booking", _("Booking")


REGISTER_COLORS = {RegisterStatus.LOI: "#1e8a5c", RegisterStatus.BOOKING: "#e5742a"}


class LetterDirection(models.TextChoices):
    INCOMING = "masuk", _("Masuk")
    OUTGOING = "keluar", _("Keluar")


class TaskStatus(models.TextChoices):
    NEW = "baru", _("Baru")
    IN_PROGRESS = "proses", _("Proses")
    DONE = "selesai", _("Selesai")


class LiveLayerKind(models.TextChoices):
    SPATIAL_PLAN = "rtrw", _("Rencana tata ruang")
    FOREST = "hutan", _("Kawasan hutan")
    OTHER = "lainnya", _("Lainnya")


UNFILLED_COLOR = "#8c9aa8"
