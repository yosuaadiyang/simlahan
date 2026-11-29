"""Model modul persuratan (tata naskah surat keluar internal).

Pembuat menyusun surat dari jenis surat bertemplat, memilih kop perusahaan dan
jalur persetujuan (pemeriksa berjenjang lalu penanda tangan). Pemeriksa dapat
menyetujui, mengembalikan untuk revisi, atau menolak. Setelah semua penanda
tangan setuju, Document Control memberi nomor, tanggal, dan kop final lalu
menerbitkan PDF final yang dapat diverifikasi.
"""

import base64
import datetime
import mimetypes
import re
import uuid

from auditlog.registry import auditlog
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import (
    FileExtensionValidator,
    MaxValueValidator,
    MinValueValidator,
    RegexValidator,
)
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from sequences import get_next_value

from file_operations.private_files import PrivateFileField
from leasing.models.mixins import TimeStampedModel
from persuratan import enums

MAX_BODY_CHARS = 1_000_000
MAX_IMAGE_BYTES = 2 * 1024 * 1024
IMAGE_EXTENSIONS = ["png", "jpg", "jpeg"]
DEFAULT_NUMBER_FORMAT = "{urut}/{kode_jenis}/{kop}/{bulan_romawi}/{tahun}"
NUMBER_PLACEHOLDERS = (
    "urut",
    "kode_jenis",
    "kop",
    "bagian",
    "bulan",
    "bulan_romawi",
    "tahun",
)
TYPE_CODE_RE = r"^[A-Z0-9][A-Z0-9.\-]*$"


def validate_image_size(value):
    if value and value.size > MAX_IMAGE_BYTES:
        raise ValidationError(_("Ukuran gambar maksimal 2 MB."))


IMAGE_VALIDATORS = [
    FileExtensionValidator(allowed_extensions=IMAGE_EXTENSIONS),
    validate_image_size,
]
PDF_VALIDATORS = [FileExtensionValidator(allowed_extensions=["pdf"])]


def _upload_to(name, prefix):
    def inner(instance, filename):
        return (
            f"persuratan/{prefix}/{timezone.now():%Y/%m}/{uuid.uuid4().hex}/{filename}"
        )

    # Nama harus sama dengan nama variabel modul agar dapat diimpor oleh migrasi.
    inner.__name__ = inner.__qualname__ = name
    return inner


upload_letterhead = _upload_to("upload_letterhead", "kop")
upload_attachment = _upload_to("upload_attachment", "lampiran")
upload_final = _upload_to("upload_final", "final")


def file_data_uri(fieldfile) -> str:
    """Isi berkas gambar sebagai data URI untuk PDF (kosong bila tidak terbaca)."""
    if not fieldfile:
        return ""
    try:
        with fieldfile.open("rb") as handle:
            data = handle.read()
    except Exception:  # noqa: BLE001 - berkas hilang/belum lolos pindai
        return ""
    mime = mimetypes.guess_type(fieldfile.name)[0] or "image/png"
    return f"data:{mime};base64,{base64.b64encode(data).decode()}"


def validate_number_format(value: str) -> None:
    names = re.findall(r"{([^{}]*)}", value or "")
    unknown = sorted({n for n in names if n not in NUMBER_PLACEHOLDERS})
    if unknown:
        raise ValidationError(
            _("Isian nomor tidak dikenal: %(names)s. Yang tersedia: %(known)s.")
            % {
                "names": ", ".join(unknown),
                "known": ", ".join(f"{{{n}}}" for n in NUMBER_PLACEHOLDERS),
            }
        )
    if "urut" not in names:
        raise ValidationError(_("Format nomor wajib memuat {urut}."))


class PersuratanSettings(models.Model):
    """Pengaturan tunggal modul persuratan."""

    signup_domains = models.CharField(
        verbose_name=_("Domain surel pendaftaran"),
        max_length=255,
        blank=True,
        default="",
        help_text=_(
            "Mis. perusahaan.co.id (pisahkan dengan koma). Bila diisi, pegawai "
            "dengan surel domain ini dapat mendaftar sendiri dan akunnya aktif "
            "setelah disetujui Administrator. Kosongkan untuk menutup pendaftaran."
        ),
    )
    number_format = models.CharField(
        verbose_name=_("Format nomor surat"),
        max_length=120,
        default=DEFAULT_NUMBER_FORMAT,
        validators=[validate_number_format],
        help_text=_(
            "Isian: {urut} {kode_jenis} {kop} {bagian} {bulan} {bulan_romawi} "
            "{tahun}. Nomor urut dimulai dari 1 setiap tahun untuk tiap kop."
        ),
    )
    number_digits = models.PositiveSmallIntegerField(
        verbose_name=_("Jumlah digit nomor urut"),
        default=3,
        validators=[MinValueValidator(1), MaxValueValidator(6)],
    )
    max_attachment_mb = models.PositiveSmallIntegerField(
        verbose_name=_("Batas total lampiran per surat (MB)"),
        default=20,
        validators=[MinValueValidator(1), MaxValueValidator(50)],
    )
    require_preview = models.BooleanField(
        verbose_name=_("Wajib pratinjau sebelum kirim"),
        default=True,
        help_text=_("Pembuat harus membuka pratinjau PDF terbaru sebelum mengirim."),
    )
    general_template = models.TextField(
        verbose_name=_("Template Surat Umum (SOP)"),
        blank=True,
        default="",
        max_length=MAX_BODY_CHARS,
        help_text=_("Dipakai jenis surat yang belum punya template khusus."),
    )

    class Meta:
        verbose_name = _("Pengaturan persuratan")
        verbose_name_plural = _("Pengaturan persuratan")

    def __str__(self):
        return str(_("Pengaturan persuratan"))

    @classmethod
    def load(cls) -> "PersuratanSettings":
        obj, _created = cls.objects.get_or_create(pk=1)
        return obj

    def domain_list(self) -> list[str]:
        return [
            d.strip().lower().lstrip("@")
            for d in self.signup_domains.split(",")
            if d.strip()
        ]


class LetterCategory(models.Model):
    code = models.CharField(
        verbose_name=_("Kode"),
        max_length=20,
        unique=True,
        validators=[RegexValidator(TYPE_CODE_RE, _("Huruf besar, angka, titik."))],
    )
    name = models.CharField(verbose_name=_("Nama kategori"), max_length=255)
    order = models.PositiveSmallIntegerField(verbose_name=_("Urutan"), default=0)
    is_active = models.BooleanField(verbose_name=_("Aktif"), default=True)

    class Meta:
        verbose_name = _("Kategori surat")
        verbose_name_plural = _("Kategori surat")
        ordering = ["order", "code"]

    def __str__(self):
        return f"{self.code} · {self.name}"


class LetterType(models.Model):
    """Jenis surat/dokumen berkode beserta template dan isian khususnya."""

    category = models.ForeignKey(
        LetterCategory,
        verbose_name=_("Kategori"),
        related_name="types",
        on_delete=models.PROTECT,
    )
    code = models.CharField(
        verbose_name=_("Kode jenis"),
        max_length=30,
        unique=True,
        validators=[RegexValidator(TYPE_CODE_RE, _("Huruf besar, angka, titik."))],
        help_text=_("Mis. A.1.1. Dipakai di nomor surat dan jalur baku."),
    )
    name = models.CharField(verbose_name=_("Nama jenis surat"), max_length=255)
    layout = models.CharField(
        verbose_name=_("Tata letak"),
        max_length=20,
        choices=enums.Layout.choices,
        default=enums.Layout.LETTER,
    )
    subjects = models.TextField(
        verbose_name=_("Pilihan Judul/Hal"),
        blank=True,
        default="",
        help_text=_("Satu per baris. Pembuat tetap bisa memilih Lainnya (isi manual)."),
    )
    template_body = models.TextField(
        verbose_name=_("Template isi"),
        blank=True,
        default="",
        max_length=MAX_BODY_CHARS,
        help_text=_(
            "Kosongkan untuk memakai Template Surat Umum (SOP). Pakai isian "
            "{{ surat.isi }}, {{ surat.hal }}, {{ kop.nama }}, {{ isian.<kunci> }}."
        ),
    )
    template_name = models.CharField(
        verbose_name=_("Berkas template asal"),
        max_length=255,
        blank=True,
        default="",
    )
    template_version = models.PositiveIntegerField(
        verbose_name=_("Versi template"), default=1
    )
    fields = models.JSONField(
        verbose_name=_("Isian khusus"),
        default=list,
        blank=True,
        help_text=_("Daftar isian tambahan yang diisi pembuat (lihat panduan)."),
    )
    number_format = models.CharField(
        verbose_name=_("Format nomor khusus"),
        max_length=120,
        blank=True,
        default="",
        validators=[validate_number_format],
        help_text=_("Kosongkan untuk memakai format nomor umum."),
    )
    builtin_key = models.SlugField(
        verbose_name=_("Kunci template bawaan"),
        max_length=60,
        blank=True,
        default="",
        editable=False,
    )
    order = models.PositiveSmallIntegerField(verbose_name=_("Urutan"), default=0)
    is_active = models.BooleanField(verbose_name=_("Aktif"), default=True)

    class Meta:
        verbose_name = _("Jenis surat")
        verbose_name_plural = _("Jenis surat")
        ordering = ["category__order", "code"]

    def __str__(self):
        return f"{self.code} · {self.name}"

    def subject_list(self) -> list[str]:
        return [s.strip() for s in self.subjects.splitlines() if s.strip()]

    def clean(self):
        from persuratan.fields import validate_schema

        try:
            self.fields = validate_schema(self.fields)
        except ValidationError as error:
            raise ValidationError({"fields": error.messages}) from error


class Letterhead(models.Model):
    """Kop surat & data perusahaan (PT) yang otomatis masuk ke dokumen."""

    code = models.CharField(
        verbose_name=_("Kode singkat"),
        max_length=20,
        unique=True,
        validators=[RegexValidator(TYPE_CODE_RE, _("Huruf besar, angka, titik."))],
        help_text=_("Mis. MEG. Dipakai di nomor surat."),
    )
    name = models.CharField(verbose_name=_("Nama PT lengkap"), max_length=255)
    address = models.TextField(verbose_name=_("Alamat"), blank=True, default="")
    phone = models.CharField(
        verbose_name=_("Telepon"), max_length=60, blank=True, default=""
    )
    email = models.EmailField(verbose_name=_("Surel"), blank=True, default="")
    website = models.CharField(
        verbose_name=_("Situs web"), max_length=120, blank=True, default=""
    )
    nib = models.CharField(verbose_name=_("NIB"), max_length=40, blank=True, default="")
    npwp = models.CharField(
        verbose_name=_("NPWP"), max_length=40, blank=True, default=""
    )
    bank_name = models.CharField(
        verbose_name=_("Bank"), max_length=120, blank=True, default=""
    )
    account_name = models.CharField(
        verbose_name=_("Nama rekening"), max_length=255, blank=True, default=""
    )
    account_number = models.CharField(
        verbose_name=_("No. rekening"), max_length=60, blank=True, default=""
    )
    header_image = PrivateFileField(
        verbose_name=_("Gambar kop (header)"),
        upload_to=upload_letterhead,
        blank=True,
        null=True,
        validators=IMAGE_VALIDATORS,
        help_text=_("PNG transparan disarankan, lebar penuh halaman. Maks. 2 MB."),
    )
    footer_image = PrivateFileField(
        verbose_name=_("Gambar kaki (footer)"),
        upload_to=upload_letterhead,
        blank=True,
        null=True,
        validators=IMAGE_VALIDATORS,
        help_text=_("Opsional, tampil di bawah setiap halaman. Maks. 2 MB."),
    )
    is_active = models.BooleanField(verbose_name=_("Aktif"), default=True)

    class Meta:
        verbose_name = _("Kop surat (PT)")
        verbose_name_plural = _("Kop surat (PT)")
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} · {self.name}"

    @property
    def header_data_uri(self) -> str:
        return file_data_uri(self.header_image)

    @property
    def footer_data_uri(self) -> str:
        return file_data_uri(self.footer_image)


class Official(models.Model):
    """Pengguna persuratan beserta jabatan dan wewenangnya."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        verbose_name=_("Akun"),
        related_name="pejabat",
        on_delete=models.CASCADE,
    )
    position = models.CharField(
        verbose_name=_("Jabatan"), max_length=255, blank=True, default=""
    )
    unit = models.CharField(
        verbose_name=_("Bagian / direktorat"), max_length=255, blank=True, default=""
    )
    can_approve = models.BooleanField(
        verbose_name=_("Pemeriksa / penanda tangan"),
        default=False,
        help_text=_("Dapat dipilih di jalur persetujuan dan sebagai penanda tangan."),
    )
    is_document_control = models.BooleanField(
        verbose_name=_("Document Control"),
        default=False,
        help_text=_("Memberi nomor, tanggal, kop final, lalu menerbitkan surat."),
    )
    is_active = models.BooleanField(verbose_name=_("Aktif"), default=True)

    class Meta:
        verbose_name = _("Pengguna & pejabat")
        verbose_name_plural = _("Pengguna & pejabat")
        ordering = ["user__first_name", "user__last_name", "user__username"]

    def __str__(self):
        name = self.display_name
        return f"{name} — {self.position}" if self.position else name

    @property
    def display_name(self) -> str:
        return self.user.get_full_name() or self.user.email or self.user.username


class ApprovalRoute(models.Model):
    """Jalur persetujuan baku: pemeriksa berurutan + penanda tangan."""

    name = models.CharField(verbose_name=_("Nama jalur"), max_length=255)
    type_codes = models.CharField(
        verbose_name=_("Berlaku untuk kode jenis"),
        max_length=255,
        blank=True,
        default="",
        help_text=_(
            "Kosongkan = semua jenis. Satu kode (A.1.1), awalan (A.1 / B), atau "
            "beberapa dipisah koma."
        ),
    )
    signer1 = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("Penanda tangan"),
        related_name="+",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )
    signer2 = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("Penanda tangan 2"),
        related_name="+",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )
    note = models.CharField(
        verbose_name=_("Keterangan"), max_length=255, blank=True, default=""
    )
    is_active = models.BooleanField(verbose_name=_("Aktif"), default=True)

    class Meta:
        verbose_name = _("Jalur persetujuan baku")
        verbose_name_plural = _("Jalur persetujuan baku")
        ordering = ["name"]

    def __str__(self):
        return self.name

    def code_list(self) -> list[str]:
        return [c.strip().upper() for c in self.type_codes.split(",") if c.strip()]

    def matches(self, code: str) -> bool:
        codes = self.code_list()
        if not codes:
            return True
        code = (code or "").upper()
        return any(code == c or code.startswith(c.rstrip(".") + ".") for c in codes)


class RouteStep(models.Model):
    route = models.ForeignKey(
        ApprovalRoute,
        verbose_name=_("Jalur"),
        related_name="steps",
        on_delete=models.CASCADE,
    )
    order = models.PositiveSmallIntegerField(verbose_name=_("Urutan"), default=0)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("Pemeriksa"),
        related_name="+",
        on_delete=models.PROTECT,
    )

    class Meta:
        verbose_name = _("Pemeriksa jalur")
        verbose_name_plural = _("Pemeriksa jalur")
        ordering = ["route", "order", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["route", "user"], name="persuratan_routestep_unique_user"
            )
        ]

    def __str__(self):
        return f"{self.route} #{self.order}"


def next_internal_number() -> str:
    year = timezone.localdate().year
    value = get_next_value(f"persuratan_srt_{year}")
    return f"SRT-{year}-{value:05d}"


class Letter(TimeStampedModel):
    number = models.CharField(
        verbose_name=_("Nomor agenda"), max_length=32, unique=True, editable=False
    )
    status = models.CharField(
        verbose_name=_("Status"),
        max_length=30,
        choices=enums.Status.choices,
        default=enums.Status.DRAFT,
        db_index=True,
    )
    creator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("Pembuat"),
        related_name="persuratan_letters",
        on_delete=models.PROTECT,
    )
    letter_type = models.ForeignKey(
        LetterType,
        verbose_name=_("Jenis surat"),
        related_name="letters",
        on_delete=models.PROTECT,
    )
    unit = models.CharField(
        verbose_name=_("Bagian"), max_length=255, blank=True, default=""
    )
    nature = models.CharField(
        verbose_name=_("Sifat surat"),
        max_length=20,
        choices=enums.Nature.choices,
        default=enums.Nature.ORDINARY,
    )
    classification = models.CharField(
        verbose_name=_("Klasifikasi dokumen"),
        max_length=20,
        choices=enums.Classification.choices,
        default=enums.Classification.OPEN,
    )
    letterhead = models.ForeignKey(
        Letterhead,
        verbose_name=_("Kop surat (PT)"),
        related_name="letters",
        on_delete=models.PROTECT,
    )
    incoming_number = models.CharField(
        verbose_name=_("No. surat masuk"), max_length=128, blank=True, default=""
    )
    incoming_date = models.DateField(
        verbose_name=_("Tanggal surat masuk"), null=True, blank=True
    )
    subject = models.CharField(
        verbose_name=_("Judul/Hal/Tentang"), max_length=500, blank=True, default=""
    )
    addressee = models.CharField(
        verbose_name=_("Ditujukan kepada"), max_length=500, blank=True, default=""
    )
    addressee_position = models.CharField(
        verbose_name=_("Jabatan tujuan"), max_length=255, blank=True, default=""
    )
    enclosure = models.CharField(
        verbose_name=_("Lampiran"), max_length=120, blank=True, default=""
    )
    address = models.TextField(verbose_name=_("Alamat lengkap"), blank=True, default="")
    body = models.TextField(
        verbose_name=_("Isi surat"),
        blank=True,
        default="",
        max_length=MAX_BODY_CHARS,
    )
    field_values = models.JSONField(
        verbose_name=_("Nilai isian khusus"), default=dict, blank=True
    )
    signer1 = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("Penanda tangan"),
        related_name="+",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )
    signer2 = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("Penanda tangan 2"),
        related_name="+",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )
    is_plh = models.BooleanField(
        verbose_name=_("Pelaksana harian (PLH)"), default=False
    )
    plh_for = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("Pejabat yang digantikan (PLH)"),
        related_name="+",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )
    carbon_copies = models.JSONField(
        verbose_name=_("Tembusan"), default=list, blank=True
    )
    invitees = models.JSONField(verbose_name=_("Undangan"), default=list, blank=True)
    keywords = models.CharField(
        verbose_name=_("Kata kunci"), max_length=255, blank=True, default=""
    )
    route = models.ForeignKey(
        ApprovalRoute,
        verbose_name=_("Jalur baku dipakai"),
        related_name="letters",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    preview_digest = models.CharField(
        verbose_name=_("Sidik isi saat pratinjau"),
        max_length=64,
        blank=True,
        default="",
        editable=False,
    )
    round = models.PositiveSmallIntegerField(
        verbose_name=_("Putaran pengiriman"), default=0, editable=False
    )
    submitted_at = models.DateTimeField(
        verbose_name=_("Dikirim"), null=True, blank=True, editable=False
    )
    signed_at = models.DateTimeField(
        verbose_name=_("Selesai ditandatangani"), null=True, blank=True, editable=False
    )
    letter_number = models.CharField(
        verbose_name=_("Nomor surat"),
        max_length=128,
        null=True,
        blank=True,
        unique=True,
    )
    letter_date = models.DateField(
        verbose_name=_("Tanggal surat"), null=True, blank=True
    )
    final_letterhead = models.ForeignKey(
        Letterhead,
        verbose_name=_("Kop final"),
        related_name="+",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )
    published_at = models.DateTimeField(
        verbose_name=_("Diterbitkan"), null=True, blank=True, editable=False
    )
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("Diterbitkan oleh"),
        related_name="+",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        editable=False,
    )
    final_file = PrivateFileField(
        verbose_name=_("PDF final"),
        upload_to=upload_final,
        blank=True,
        null=True,
        editable=False,
    )
    final_sha256 = models.CharField(
        verbose_name=_("Sidik PDF final"),
        max_length=64,
        blank=True,
        default="",
        editable=False,
    )
    verify_token = models.UUIDField(
        verbose_name=_("Token verifikasi"),
        default=uuid.uuid4,
        unique=True,
        editable=False,
    )

    class Meta:
        verbose_name = _("Surat")
        verbose_name_plural = _("Surat")
        ordering = ["-created_at", "-pk"]
        permissions = [
            ("view_all_letter", _("Dapat melihat semua surat")),
        ]

    def __str__(self):
        return f"{self.letter_number or self.number} · {self.subject}"

    def save(self, *args, **kwargs):
        if not self.number:
            self.number = next_internal_number()
        super().save(*args, **kwargs)

    @property
    def is_editable(self) -> bool:
        return self.status in enums.EDITABLE_STATUSES

    def acting_steps(self):
        return self.steps.order_by("order", "pk")

    def current_step(self):
        if self.status not in enums.ROUTING_STATUSES:
            return None
        return (
            self.steps.filter(status=enums.StepStatus.WAITING)
            .order_by("order", "pk")
            .first()
        )

    def reviewer_steps(self):
        return self.acting_steps().filter(kind=enums.StepKind.REVIEWER)


class LetterStep(models.Model):
    letter = models.ForeignKey(
        Letter,
        verbose_name=_("Surat"),
        related_name="steps",
        on_delete=models.CASCADE,
    )
    order = models.PositiveSmallIntegerField(verbose_name=_("Urutan"), default=0)
    kind = models.CharField(
        verbose_name=_("Peran tahap"),
        max_length=20,
        choices=enums.StepKind.choices,
        default=enums.StepKind.REVIEWER,
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("Pejabat"),
        related_name="persuratan_steps",
        on_delete=models.PROTECT,
    )
    status = models.CharField(
        verbose_name=_("Status"),
        max_length=20,
        choices=enums.StepStatus.choices,
        default=enums.StepStatus.WAITING,
    )
    decided_at = models.DateTimeField(
        verbose_name=_("Waktu keputusan"), null=True, blank=True
    )
    note = models.TextField(verbose_name=_("Catatan"), blank=True, default="")
    content_sha256 = models.CharField(
        verbose_name=_("Sidik isi saat diputuskan"),
        max_length=64,
        blank=True,
        default="",
    )
    signer_name = models.CharField(
        verbose_name=_("Nama pada tanda tangan"), max_length=255, blank=True, default=""
    )
    signer_position = models.CharField(
        verbose_name=_("Jabatan saat memutuskan"),
        max_length=255,
        blank=True,
        default="",
    )
    signature_image = models.TextField(
        verbose_name=_("Gambar tanda tangan"), blank=True, default=""
    )

    class Meta:
        verbose_name = _("Tahap persetujuan")
        verbose_name_plural = _("Tahap persetujuan")
        ordering = ["letter", "order", "pk"]

    def __str__(self):
        return f"{self.letter.number} #{self.order} {self.get_kind_display()}"

    @property
    def is_signer(self) -> bool:
        return self.kind in enums.SIGNER_KINDS

    @property
    def stage_label(self) -> str:
        if self.is_signer:
            return str(self.get_kind_display())
        return _("Pemeriksa %(n)s") % {"n": self.order}


class LetterRevision(models.Model):
    """Satu putaran revisi: siapa meminta, kapan dikirim ulang, dan hasilnya."""

    letter = models.ForeignKey(
        Letter,
        verbose_name=_("Surat"),
        related_name="revisions",
        on_delete=models.CASCADE,
    )
    sequence = models.PositiveSmallIntegerField(verbose_name=_("Revisi ke"))
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("Diminta oleh"),
        related_name="+",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    requester_name = models.CharField(
        verbose_name=_("Nama peminta"), max_length=255, blank=True, default=""
    )
    stage = models.CharField(verbose_name=_("Tahap"), max_length=120)
    step_order = models.PositiveSmallIntegerField(
        verbose_name=_("Urutan tahap peminta"), null=True, blank=True
    )
    from_control = models.BooleanField(
        verbose_name=_("Dari Document Control"), default=False
    )
    note = models.TextField(verbose_name=_("Catatan revisi"))
    chain_snapshot = models.JSONField(
        verbose_name=_("Jalur sebelum peminta revisi"),
        default=list,
        blank=True,
        editable=False,
    )
    requested_at = models.DateTimeField(verbose_name=_("Waktu diminta"))
    resubmitted_at = models.DateTimeField(
        verbose_name=_("Dikirim ulang"), null=True, blank=True
    )
    mode = models.CharField(
        verbose_name=_("Cara kirim ulang"),
        max_length=20,
        choices=enums.ResubmitMode.choices,
        blank=True,
        default="",
    )
    result = models.CharField(
        verbose_name=_("Hasil"),
        max_length=20,
        choices=enums.RevisionResult.choices,
        blank=True,
        default="",
    )
    result_by = models.CharField(
        verbose_name=_("Hasil oleh"), max_length=255, blank=True, default=""
    )
    result_at = models.DateTimeField(
        verbose_name=_("Waktu hasil"), null=True, blank=True
    )
    result_note = models.TextField(
        verbose_name=_("Catatan hasil"), blank=True, default=""
    )

    class Meta:
        verbose_name = _("Riwayat revisi")
        verbose_name_plural = _("Riwayat revisi")
        ordering = ["letter", "sequence"]
        constraints = [
            models.UniqueConstraint(
                fields=["letter", "sequence"], name="persuratan_revision_unique_seq"
            )
        ]

    def __str__(self):
        return f"{self.letter.number} revisi {self.sequence}"


class LetterAttachment(models.Model):
    class Kind(models.TextChoices):
        ATTACHMENT = "lampiran", _("Lampiran PDF")
        IMAGE = "gambar", _("Gambar isian")

    letter = models.ForeignKey(
        Letter,
        verbose_name=_("Surat"),
        related_name="attachments",
        on_delete=models.CASCADE,
    )
    kind = models.CharField(
        verbose_name=_("Jenis"),
        max_length=20,
        choices=Kind.choices,
        default=Kind.ATTACHMENT,
    )
    field_key = models.CharField(
        verbose_name=_("Kunci isian"), max_length=60, blank=True, default=""
    )
    file = PrivateFileField(
        verbose_name=_("Berkas"),
        upload_to=upload_attachment,
        validators=[
            FileExtensionValidator(allowed_extensions=["pdf"] + IMAGE_EXTENSIONS)
        ],
    )
    name = models.CharField(verbose_name=_("Nama berkas"), max_length=255)
    size = models.PositiveIntegerField(verbose_name=_("Ukuran (bita)"), default=0)
    sha256 = models.CharField(verbose_name=_("Sidik"), max_length=64, default="")
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("Diunggah oleh"),
        related_name="+",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    uploaded_at = models.DateTimeField(
        verbose_name=_("Waktu unggah"), default=timezone.now
    )

    class Meta:
        verbose_name = _("Lampiran surat")
        verbose_name_plural = _("Lampiran surat")
        ordering = ["letter", "kind", "uploaded_at", "pk"]

    def __str__(self):
        return self.name


class LetterActivity(models.Model):
    letter = models.ForeignKey(
        Letter,
        verbose_name=_("Surat"),
        related_name="activities",
        on_delete=models.CASCADE,
    )
    action = models.CharField(
        verbose_name=_("Aksi"), max_length=30, choices=enums.Action.choices
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("Pelaku"),
        related_name="+",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    actor_name = models.CharField(
        verbose_name=_("Nama pelaku"), max_length=255, blank=True, default=""
    )
    detail = models.TextField(verbose_name=_("Keterangan"), blank=True, default="")
    ip_address = models.GenericIPAddressField(
        verbose_name=_("Alamat IP"), null=True, blank=True
    )
    created_at = models.DateTimeField(verbose_name=_("Waktu"), default=timezone.now)

    class Meta:
        verbose_name = _("Jejak surat")
        verbose_name_plural = _("Jejak surat")
        ordering = ["-created_at", "-pk"]

    def __str__(self):
        return f"{self.letter.number} {self.get_action_display()}"


class StaffSignup(models.Model):
    """Pendaftaran akun pegawai (surel domain perusahaan), menunggu Administrator."""

    email = models.EmailField(verbose_name=_("Surel"))
    name = models.CharField(verbose_name=_("Nama lengkap"), max_length=255)
    position = models.CharField(
        verbose_name=_("Jabatan"), max_length=255, blank=True, default=""
    )
    unit = models.CharField(
        verbose_name=_("Bagian / direktorat"), max_length=255, blank=True, default=""
    )
    password = models.CharField(
        verbose_name=_("Sandi (tersandi)"), max_length=128, editable=False
    )
    status = models.CharField(
        verbose_name=_("Status"),
        max_length=20,
        choices=enums.SignupStatus.choices,
        default=enums.SignupStatus.PENDING,
    )
    created_at = models.DateTimeField(
        verbose_name=_("Didaftarkan"), default=timezone.now
    )
    decided_at = models.DateTimeField(
        verbose_name=_("Diputuskan"), null=True, blank=True
    )
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("Diputuskan oleh"),
        related_name="+",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    note = models.CharField(
        verbose_name=_("Catatan"), max_length=255, blank=True, default=""
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("Akun dibuat"),
        related_name="+",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )

    class Meta:
        verbose_name = _("Pendaftaran akun pegawai")
        verbose_name_plural = _("Pendaftaran akun pegawai")
        ordering = ["-created_at", "-pk"]

    def __str__(self):
        return f"{self.name} <{self.email}>"


def roman_month(month: int) -> str:
    numerals = [
        "I",
        "II",
        "III",
        "IV",
        "V",
        "VI",
        "VII",
        "VIII",
        "IX",
        "X",
        "XI",
        "XII",
    ]
    return numerals[month - 1]


def today() -> datetime.date:
    return timezone.localdate()


auditlog.register(PersuratanSettings)
auditlog.register(LetterType)
auditlog.register(Letterhead, exclude_fields=["header_image", "footer_image"])
auditlog.register(Official)
auditlog.register(ApprovalRoute)
auditlog.register(StaffSignup, exclude_fields=["password"])
