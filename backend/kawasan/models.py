"""Model Kerja Sama Kawasan.

Satu kawasan dibagi menjadi Wilayah → Zona → Lot. Lot memakai data lahan
alokasi (``alokasi.LandPlot``) yang diperkaya profil kawasan (``Lot``): tahap
kerja sama, jalur paralel HPL / PL / Clean & Clear, investor, rencana bisnis,
dan hasil hitung spasial (kelas hutan, penguasaan lahan).

Permintaan investasi (LoI) dari portal mengikuti alur antar direktorat
(``RouteStep``) dengan tugas otomatis per langkah.
"""

import uuid
from decimal import ROUND_HALF_UP, Decimal

from auditlog.registry import auditlog
from django.conf import settings
from django.contrib.gis.db import models as gmodels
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

from file_operations.private_files import PrivateFileField
from kawasan import enums
from leasing.models.mixins import TimeStampedModel

MONEY = {"max_digits": 20, "decimal_places": 2}
AREA = {"max_digits": 16, "decimal_places": 2}
PERCENT = [MinValueValidator(0), MaxValueValidator(100)]
COLOR = RegexValidator(r"^#[0-9A-Fa-f]{6}$", _("Gunakan format #RRGGBB."))
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


def validate_upload_size(value):
    if value and value.size > MAX_UPLOAD_BYTES:
        raise ValidationError(_("Ukuran berkas maksimal 10 MB."))


def upload_letter(instance, filename):
    return f"kawasan/surat/{timezone.now():%Y/%m}/{uuid.uuid4().hex}/{filename}"


class KawasanSettings(models.Model):
    """Pengaturan modul (satu baris)."""

    manager_name = models.CharField(
        verbose_name=_("Nama pengelola kawasan"),
        max_length=255,
        blank=True,
        default="",
        help_text=_("Dipakai di draf LoI dan lampiran peta. Kosong = nama organisasi."),
    )
    loi_original_address = models.TextField(
        verbose_name=_("Alamat pengiriman LoI asli"),
        blank=True,
        default="",
        help_text=_(
            "Ditampilkan kepada investor setelah mengirim LoI: ke mana surat LoI "
            "asli bertanda tangan dikirim."
        ),
    )
    require_loi_files = models.BooleanField(
        verbose_name=_("Wajib unggah LoI bertanda tangan & peta area"),
        default=True,
        help_text=_(
            "Berlaku bila investor memilih lot kawasan. Investor wajib melampirkan "
            "surat LoI bertanda tangan dan peta area yang dimohon."
        ),
    )
    public_activity_from = models.PositiveSmallIntegerField(
        verbose_name=_("Tampil 'sudah ada kegiatan' mulai tahap ke-"),
        default=9,
        validators=[MaxValueValidator(99)],
        help_text=_(
            "Lot dengan tahap kerja sama pada urutan ini atau lebih tampil di portal "
            "sebagai 'Sudah ada kegiatan'."
        ),
    )
    public_show_all = models.BooleanField(
        verbose_name=_("Tampilkan semua lot di peta publik"),
        default=True,
        help_text=_(
            "Lot yang belum dibuka tampil sebagai 'Hubungi pengelola' dengan data "
            "dasar saja (kode, peruntukan, wilayah, zona, luas). Matikan agar peta "
            "publik hanya memuat lot yang sudah tampil di portal."
        ),
    )
    boundary_overlay = models.ForeignKey(
        "asetlahan.MapOverlay",
        verbose_name=_("Lapisan batas wilayah kerja"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        help_text=_(
            "Garis batas di peta kawasan, juga terlihat publik. Kosongkan untuk "
            "memakai lapisan aktif yang namanya memuat 'Batas Kawasan'."
        ),
    )
    forest_classes_need_hpl = models.CharField(
        verbose_name=_("Kode kelas hutan yang perlu HPL"),
        max_length=255,
        default="HL,HP,HPT,HPK,TB",
        help_text=_(
            "Pisahkan dengan koma. Dibaca dari atribut 'Kode fungsi' lapisan hutan."
        ),
    )
    forest_overlays = models.ManyToManyField(
        "asetlahan.MapOverlay",
        verbose_name=_("Lapisan kawasan hutan"),
        blank=True,
        related_name="+",
        help_text=_(
            "Kosongkan untuk memakai semua lapisan aktif berjenis kawasan hutan."
        ),
    )
    control_overlays = models.ManyToManyField(
        "asetlahan.MapOverlay",
        verbose_name=_("Lapisan penguasaan lahan (Clean & Clear)"),
        blank=True,
        related_name="+",
        help_text=_(
            "Kosongkan untuk memakai lapisan aktif yang sumbernya memuat kata "
            "'Penguasaan'."
        ),
    )
    count_command_plots = models.BooleanField(
        verbose_name=_("Hitung bidang 'sudah dikuasai' pusat komando sebagai C&C"),
        default=True,
    )
    refresh_seconds = models.PositiveSmallIntegerField(
        verbose_name=_("Muat ulang daftar permohonan (detik)"),
        default=45,
        validators=[MinValueValidator(15), MaxValueValidator(3600)],
    )
    loi_template = models.TextField(
        verbose_name=_("Templat draf LoI"),
        blank=True,
        default="",
        help_text=_(
            "Kosongkan untuk templat bawaan. Isian: {{ perusahaan }}, {{ alamat }}, "
            "{{ penandatangan }}, {{ jabatan }}, {{ email }}, {{ telepon }}, "
            "{{ kegiatan }}, {{ nilai_investasi }}, {{ tenaga_kerja }}, {{ lot }}, "
            "{{ luas }}, {{ pengelola }}, {{ tanggal }}, {{ air }}, {{ listrik }}, "
            "{{ limbah }}, {{ jadwal }}."
        ),
    )

    class Meta:
        verbose_name = _("Pengaturan kerja sama kawasan")
        verbose_name_plural = _("Pengaturan kerja sama kawasan")

    def __str__(self):
        return str(_("Pengaturan kerja sama kawasan"))

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls) -> "KawasanSettings":
        obj, _created = cls.objects.get_or_create(pk=1)
        return obj

    @property
    def display_manager(self) -> str:
        return self.manager_name or getattr(settings, "ORGANIZATION_NAME", "") or ""

    @property
    def need_hpl_codes(self) -> list[str]:
        return [
            code.strip().upper()
            for code in self.forest_classes_need_hpl.split(",")
            if code.strip()
        ]


class Region(models.Model):
    """Wilayah pengembangan (mis. Wilayah 1–3)."""

    code = models.CharField(verbose_name=_("Kode"), max_length=16, unique=True)
    name = models.CharField(verbose_name=_("Nama"), max_length=255)
    order = models.PositiveSmallIntegerField(verbose_name=_("Urutan"), default=0)
    geometry = gmodels.MultiPolygonField(
        verbose_name=_("Batas wilayah"), srid=4326, null=True, blank=True
    )

    class Meta:
        verbose_name = _("Wilayah")
        verbose_name_plural = _("Wilayah")
        ordering = ["order", "code"]

    def __str__(self):
        return self.name


class Zone(models.Model):
    """Zona dalam wilayah (mis. Zona 01–25)."""

    code = models.CharField(verbose_name=_("Kode"), max_length=16, unique=True)
    name = models.CharField(verbose_name=_("Nama"), max_length=255)
    region = models.ForeignKey(
        Region,
        verbose_name=_("Wilayah"),
        on_delete=models.PROTECT,
        related_name="zones",
    )
    geometry = gmodels.MultiPolygonField(
        verbose_name=_("Batas zona"), srid=4326, null=True, blank=True
    )

    class Meta:
        verbose_name = _("Zona")
        verbose_name_plural = _("Zona")
        ordering = ["region__order", "code"]

    def __str__(self):
        return f"{self.code} {self.name}"


class LandUse(models.Model):
    """Peruntukan lot dan ketentuan intensitas ruangnya (indikatif)."""

    name = models.CharField(verbose_name=_("Peruntukan"), max_length=100, unique=True)
    color = models.CharField(
        verbose_name=_("Warna"), max_length=7, default="#8c9aa8", validators=[COLOR]
    )
    kdb = models.DecimalField(
        verbose_name=_("KDB (%)"),
        max_digits=5,
        decimal_places=2,
        default=Decimal("0"),
        validators=PERCENT,
        help_text=_("Koefisien Dasar Bangunan: persen luas lot untuk tapak bangunan."),
    )
    klb = models.DecimalField(
        verbose_name=_("KLB"),
        max_digits=6,
        decimal_places=2,
        default=Decimal("0"),
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text=_("Koefisien Lantai Bangunan: total luas lantai dibagi luas lot."),
    )
    kdh = models.DecimalField(
        verbose_name=_("KDH minimum (%)"),
        max_digits=5,
        decimal_places=2,
        default=Decimal("0"),
        validators=PERCENT,
    )
    max_floors = models.PositiveSmallIntegerField(
        verbose_name=_("Maksimum lantai"),
        default=1,
        validators=[MaxValueValidator(200)],
    )
    floor_height_m = models.DecimalField(
        verbose_name=_("Tinggi per lantai (m)"),
        max_digits=5,
        decimal_places=2,
        default=Decimal("4"),
        validators=[MinValueValidator(Decimal("1")), MaxValueValidator(50)],
    )
    gsb_m = models.DecimalField(
        verbose_name=_("GSB (m)"),
        max_digits=6,
        decimal_places=2,
        default=Decimal("0"),
        validators=[MinValueValidator(0), MaxValueValidator(500)],
        help_text=_("Garis sempadan bangunan dari batas lot."),
    )
    building_width_m = models.PositiveSmallIntegerField(
        verbose_name=_("Lebar massa bangunan 3D (m)"),
        default=50,
        validators=[MinValueValidator(5), MaxValueValidator(1000)],
    )
    building_depth_m = models.PositiveSmallIntegerField(
        verbose_name=_("Panjang massa bangunan 3D (m)"),
        default=35,
        validators=[MinValueValidator(5), MaxValueValidator(1000)],
    )
    ipl_rate_per_m2_year = models.DecimalField(
        verbose_name=_("Tarif IPL indikatif (Rp/m²/tahun)"),
        default=Decimal("0"),
        validators=[MinValueValidator(0)],
        **MONEY,
    )
    allow_loi = models.BooleanField(verbose_name=_("Dapat diajukan LoI"), default=True)
    order = models.PositiveSmallIntegerField(verbose_name=_("Urutan"), default=0)
    note = models.TextField(verbose_name=_("Catatan"), blank=True, default="")

    class Meta:
        verbose_name = _("Peruntukan & intensitas ruang")
        verbose_name_plural = _("Peruntukan & intensitas ruang")
        ordering = ["order", "name"]

    def __str__(self):
        return self.name


class Stage(models.Model):
    """Tahap kerja sama (urutan 0 = tersedia)."""

    order = models.PositiveSmallIntegerField(
        verbose_name=_("Urutan"), unique=True, validators=[MaxValueValidator(99)]
    )
    name = models.CharField(verbose_name=_("Tahap"), max_length=120)
    description = models.CharField(
        verbose_name=_("Keterangan"), max_length=255, blank=True, default=""
    )
    group_name = models.CharField(
        verbose_name=_("Kelompok"), max_length=120, blank=True, default=""
    )
    color = models.CharField(
        verbose_name=_("Warna kelompok"),
        max_length=7,
        default="#8c9aa8",
        validators=[COLOR],
    )

    class Meta:
        verbose_name = _("Tahap kerja sama")
        verbose_name_plural = _("Tahap kerja sama")
        ordering = ["order"]

    def __str__(self):
        return f"{self.order} · {self.name}"


class Lot(TimeStampedModel):
    """Profil kawasan satu lahan (lot)."""

    plot = models.OneToOneField(
        "alokasi.LandPlot",
        verbose_name=_("Lahan"),
        on_delete=models.CASCADE,
        related_name="kawasan",
    )
    region = models.ForeignKey(
        Region,
        verbose_name=_("Wilayah"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="lots",
    )
    zone = models.ForeignKey(
        Zone,
        verbose_name=_("Zona"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="lots",
    )
    sublot = models.CharField(
        verbose_name=_("No. lot"), max_length=32, blank=True, default=""
    )
    land_use = models.ForeignKey(
        LandUse,
        verbose_name=_("Peruntukan"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="lots",
    )
    public_name = models.CharField(
        verbose_name=_("Nama untuk publik"),
        max_length=255,
        blank=True,
        default="",
        help_text=_("Kosong = nama lahan."),
    )
    island = models.CharField(
        verbose_name=_("Pulau"), max_length=100, blank=True, default=""
    )
    free_zone_status = models.CharField(
        verbose_name=_("Status kawasan bebas (KPBPB)"),
        max_length=100,
        blank=True,
        default="",
    )
    stage = models.ForeignKey(
        Stage,
        verbose_name=_("Tahap kerja sama"),
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="lots",
        help_text=_("Kosong = belum dibuka. Tahap 0 = tersedia untuk LoI."),
    )
    hpl_step = models.PositiveSmallIntegerField(
        verbose_name=_("Tahap HPL"),
        default=0,
        choices=enums.step_choices(enums.HPL_STEPS),
    )
    pl_step = models.PositiveSmallIntegerField(
        verbose_name=_("Tahap PL otoritas kawasan"),
        default=0,
        choices=enums.step_choices(enums.PL_STEPS),
    )
    pl_note = models.CharField(
        verbose_name=_("Catatan PL"), max_length=255, blank=True, default=""
    )
    cc_step = models.PositiveSmallIntegerField(
        verbose_name=_("Tahap Clean & Clear"),
        default=0,
        choices=enums.step_choices(enums.CC_STEPS),
    )
    cc_note = models.CharField(
        verbose_name=_("Catatan Clean & Clear"), max_length=255, blank=True, default=""
    )
    # Investor & rencana bisnis
    investor = models.ForeignKey(
        "alokasi.Applicant",
        verbose_name=_("Akun investor"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="kawasan_lots",
    )
    investor_name = models.CharField(
        verbose_name=_("Investor / calon investor"),
        max_length=255,
        blank=True,
        default="",
    )
    business_field = models.CharField(
        verbose_name=_("Bidang usaha"), max_length=255, blank=True, default=""
    )
    building_plan = models.CharField(
        verbose_name=_("Rencana bangunan"), max_length=255, blank=True, default=""
    )
    investment_value = models.DecimalField(
        verbose_name=_("Nilai investasi (Rp)"),
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
        **MONEY,
    )
    workforce = models.PositiveIntegerField(
        verbose_name=_("Serapan tenaga kerja"),
        null=True,
        blank=True,
        validators=[MaxValueValidator(10_000_000)],
    )
    utility_needs = models.CharField(
        verbose_name=_("Kebutuhan air / listrik / limbah"),
        max_length=500,
        blank=True,
        default="",
    )
    start_date = models.DateField(
        verbose_name=_("Mulai alokasi"), null=True, blank=True
    )
    term_years = models.PositiveSmallIntegerField(
        verbose_name=_("Jangka waktu (tahun)"),
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(99)],
    )
    ipl_rate_per_m2_year = models.DecimalField(
        verbose_name=_("Harga IPL (Rp/m²/tahun)"),
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
        help_text=_("Kosong = tarif indikatif peruntukan."),
        **MONEY,
    )
    investment_request = models.ForeignKey(
        "alokasi.InvestmentRequest",
        verbose_name=_("Permintaan investasi / LoI"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="kawasan_lots",
    )
    pic_internal = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("PIC internal"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    pic_investor = models.CharField(
        verbose_name=_("PIC investor"), max_length=255, blank=True, default=""
    )
    investor_contact = models.CharField(
        verbose_name=_("Kontak PIC investor"), max_length=255, blank=True, default=""
    )
    public_visibility = models.CharField(
        verbose_name=_("Tampil di portal"),
        max_length=8,
        choices=enums.PublicVisibility.choices,
        default=enums.PublicVisibility.AUTO,
    )
    internal_note = models.TextField(
        verbose_name=_("Catatan internal"), blank=True, default=""
    )
    # Hasil hitung spasial (diperbarui otomatis / tombol "Hitung ulang").
    forest_classes = models.JSONField(
        verbose_name=_("Luas per kelas hutan (m²)"), default=dict, blank=True
    )
    forest_need_hpl_m2 = models.DecimalField(
        verbose_name=_("Luas berstatus hutan perlu HPL (m²)"),
        default=Decimal("0"),
        **AREA,
    )
    control_classes = models.JSONField(
        verbose_name=_("Luas penguasaan per kategori (m²)"), default=dict, blank=True
    )
    control_m2 = models.DecimalField(
        verbose_name=_("Luas Clean & Clear terukur (m²)"),
        default=Decimal("0"),
        **AREA,
    )
    metrics_at = models.DateTimeField(
        verbose_name=_("Dihitung pada"), null=True, blank=True
    )
    # Lot yang disembunyikan karena "Tampil di portal: Tidak" (agar dapat
    # dikembalikan saat pilihan diubah lagi).
    hid_plot = models.BooleanField(default=False, editable=False)

    class Meta:
        verbose_name = _("Lot kawasan")
        verbose_name_plural = _("Lot kawasan")
        ordering = ["region__order", "zone__code", "sublot", "plot__code"]
        permissions = [
            ("change_lot_stage", _("Dapat mengubah tahap kerja sama lot")),
        ]

    def __str__(self):
        return self.code

    @property
    def code(self) -> str:
        return self.plot.code

    @property
    def display_name(self) -> str:
        return self.public_name or self.plot.name

    @property
    def area_m2(self) -> Decimal:
        return self.plot.area_m2 or Decimal("0")

    @property
    def stage_order(self) -> int:
        """-1 bila tahap belum diisi."""
        return self.stage.order if self.stage_id else -1

    @property
    def effective_ipl_rate(self) -> Decimal:
        if self.ipl_rate_per_m2_year is not None:
            return self.ipl_rate_per_m2_year
        if self.land_use_id:
            return self.land_use.ipl_rate_per_m2_year
        return Decimal("0")

    @property
    def ipl_per_year(self) -> Decimal:
        return (self.area_m2 * self.effective_ipl_rate).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP
        )

    @property
    def control_pct(self) -> Decimal:
        if not self.area_m2:
            return Decimal("0")
        return (self.control_m2 * 100 / self.area_m2).quantize(Decimal("0.1"))

    def save(self, *args, **kwargs):
        plot = self.plot
        hide = self.public_visibility == enums.PublicVisibility.HIDE
        if hide and plot.is_published:
            plot.is_published = False
            plot.save(update_fields=["is_published", "modified_at"])
            self.hid_plot = True
        elif not hide and self.hid_plot:
            plot.is_published = True
            plot.save(update_fields=["is_published", "modified_at"])
            self.hid_plot = False
        super().save(*args, **kwargs)


class StageEvent(models.Model):
    """Riwayat perubahan tahap (kerja sama, HPL, PL, Clean & Clear) per lot."""

    lot = models.ForeignKey(
        Lot, verbose_name=_("Lot"), on_delete=models.CASCADE, related_name="events"
    )
    track = models.CharField(
        verbose_name=_("Jalur"), max_length=16, choices=enums.Track.choices
    )
    old_value = models.CharField(
        verbose_name=_("Dari"), max_length=160, blank=True, default=""
    )
    new_value = models.CharField(verbose_name=_("Menjadi"), max_length=160)
    stage = models.ForeignKey(
        Stage,
        verbose_name=_("Tahap kerja sama"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    note = models.CharField(
        verbose_name=_("Catatan"), max_length=500, blank=True, default=""
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("Oleh"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    created_at = models.DateTimeField(verbose_name=_("Waktu"), default=timezone.now)

    class Meta:
        verbose_name = _("Riwayat tahap lot")
        verbose_name_plural = _("Riwayat tahap lot")
        ordering = ["-created_at", "-pk"]

    def __str__(self):
        return f"{self.lot} {self.get_track_display()}: {self.new_value}"


class Directorate(models.Model):
    name = models.CharField(verbose_name=_("Direktorat"), max_length=160, unique=True)
    short_name = models.CharField(
        verbose_name=_("Singkatan"), max_length=32, blank=True, default=""
    )
    order = models.PositiveSmallIntegerField(verbose_name=_("Urutan"), default=0)
    members = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        verbose_name=_("Anggota"),
        blank=True,
        related_name="kawasan_directorates",
        help_text=_(
            "Anggota dapat meneruskan permohonan yang sedang berada di langkah "
            "direktorat ini dan menerima tugasnya."
        ),
    )
    is_active = models.BooleanField(verbose_name=_("Aktif"), default=True)

    class Meta:
        verbose_name = _("Direktorat")
        verbose_name_plural = _("Direktorat")
        ordering = ["order", "name"]

    def __str__(self):
        return self.name

    @property
    def label(self) -> str:
        return self.short_name or self.name


class RouteStep(models.Model):
    """Satu langkah alur internal permohonan LoI antar direktorat."""

    order = models.PositiveSmallIntegerField(verbose_name=_("Urutan"), unique=True)
    label = models.CharField(verbose_name=_("Langkah"), max_length=160)
    directorate = models.ForeignKey(
        Directorate,
        verbose_name=_("Direktorat"),
        on_delete=models.PROTECT,
        related_name="steps",
    )
    action = models.CharField(
        verbose_name=_("Tindakan"),
        max_length=255,
        blank=True,
        default="",
        help_text=_("Yang dikerjakan direktorat pada langkah ini."),
    )
    task_days = models.PositiveSmallIntegerField(
        verbose_name=_("Tenggat tugas (hari)"),
        default=7,
        validators=[MinValueValidator(1), MaxValueValidator(365)],
    )
    is_active = models.BooleanField(verbose_name=_("Aktif"), default=True)

    class Meta:
        verbose_name = _("Langkah alur internal")
        verbose_name_plural = _("Alur internal antar direktorat")
        ordering = ["order"]

    def __str__(self):
        return f"{self.order}. {self.label} ({self.directorate.label})"


class RequestRoute(models.Model):
    """Posisi permintaan investasi dalam alur internal."""

    request = models.OneToOneField(
        "alokasi.InvestmentRequest",
        verbose_name=_("Permintaan investasi"),
        on_delete=models.CASCADE,
        related_name="route",
    )
    step = models.ForeignKey(
        RouteStep,
        verbose_name=_("Langkah saat ini"),
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="routes",
    )
    started_at = models.DateTimeField(verbose_name=_("Mulai"), default=timezone.now)
    moved_at = models.DateTimeField(
        verbose_name=_("Terakhir diteruskan"), default=timezone.now
    )
    loi_accepted_at = models.DateTimeField(
        verbose_name=_("LoI diterima"), null=True, blank=True
    )
    loi_accepted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("LoI diterima oleh"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:
        verbose_name = _("Posisi alur permohonan")
        verbose_name_plural = _("Posisi alur permohonan")
        permissions = [
            ("forward_requestroute", _("Dapat meneruskan permohonan antar direktorat")),
        ]

    def __str__(self):
        return f"{self.request.number}: {self.step or '-'}"


class RouteEvent(models.Model):
    route = models.ForeignKey(
        RequestRoute,
        verbose_name=_("Alur"),
        on_delete=models.CASCADE,
        related_name="events",
    )
    from_step = models.ForeignKey(
        RouteStep,
        verbose_name=_("Dari langkah"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    step = models.ForeignKey(
        RouteStep,
        verbose_name=_("Ke langkah"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    step_label = models.CharField(verbose_name=_("Langkah"), max_length=160)
    directorate_label = models.CharField(
        verbose_name=_("Direktorat"), max_length=160, blank=True, default=""
    )
    note = models.CharField(
        verbose_name=_("Catatan disposisi"), max_length=500, blank=True, default=""
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("Oleh"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    created_at = models.DateTimeField(verbose_name=_("Waktu"), default=timezone.now)

    class Meta:
        verbose_name = _("Riwayat alur permohonan")
        verbose_name_plural = _("Riwayat alur permohonan")
        ordering = ["created_at", "pk"]

    def __str__(self):
        return f"{self.route.request.number} → {self.step_label}"


class KawasanTask(TimeStampedModel):
    """Tugas tim: dibuat otomatis per langkah alur atau ditambahkan petugas."""

    title = models.CharField(verbose_name=_("Tugas"), max_length=255)
    request = models.ForeignKey(
        "alokasi.InvestmentRequest",
        verbose_name=_("Permintaan investasi"),
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="kawasan_tasks",
    )
    lot = models.ForeignKey(
        Lot,
        verbose_name=_("Lot"),
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="tasks",
    )
    step = models.ForeignKey(
        RouteStep,
        verbose_name=_("Langkah alur"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    directorate = models.ForeignKey(
        Directorate,
        verbose_name=_("Direktorat"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tasks",
    )
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("PIC"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="kawasan_tasks",
    )
    due_date = models.DateField(verbose_name=_("Tenggat"), null=True, blank=True)
    status = models.CharField(
        verbose_name=_("Status"),
        max_length=8,
        choices=enums.TaskStatus.choices,
        default=enums.TaskStatus.NEW,
    )
    note = models.TextField(verbose_name=_("Catatan"), blank=True, default="")
    done_at = models.DateTimeField(
        verbose_name=_("Selesai pada"), null=True, blank=True
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("Dibuat oleh"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:
        verbose_name = _("Tugas tim kawasan")
        verbose_name_plural = _("Tugas tim kawasan")
        ordering = ["due_date", "pk"]

    def __str__(self):
        return self.title

    @property
    def is_overdue(self) -> bool:
        return bool(
            self.due_date
            and self.status != enums.TaskStatus.DONE
            and self.due_date < timezone.localdate()
        )

    def save(self, *args, **kwargs):
        if self.status == enums.TaskStatus.DONE:
            self.done_at = self.done_at or timezone.now()
        else:
            self.done_at = None
        super().save(*args, **kwargs)


class CompanyRegister(TimeStampedModel):
    """Register perusahaan / booking lahan kawasan."""

    name = models.CharField(
        verbose_name=_("Perusahaan / entitas"), max_length=255, unique=True
    )
    status = models.CharField(
        verbose_name=_("Status"),
        max_length=8,
        choices=enums.RegisterStatus.choices,
        default=enums.RegisterStatus.BOOKING,
    )
    activity = models.CharField(
        verbose_name=_("Kegiatan"), max_length=255, blank=True, default=""
    )
    applicant = models.ForeignKey(
        "alokasi.Applicant",
        verbose_name=_("Akun investor"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    investment_request = models.ForeignKey(
        "alokasi.InvestmentRequest",
        verbose_name=_("Permintaan investasi / LoI"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    lots = models.ManyToManyField(
        Lot,
        verbose_name=_("Lot"),
        blank=True,
        related_name="registers",
        help_text=_(
            "Dipakai bila wilayah perusahaan tidak digambar. Bila digambar, lot "
            "dihitung dari irisan wilayah dengan batas lot."
        ),
    )
    geometry = gmodels.MultiPolygonField(
        verbose_name=_("Wilayah perusahaan / booking"),
        srid=4326,
        null=True,
        blank=True,
    )
    note = models.CharField(
        verbose_name=_("Catatan"), max_length=500, blank=True, default=""
    )

    class Meta:
        verbose_name = _("Register perusahaan / booking")
        verbose_name_plural = _("Register perusahaan / booking")
        ordering = ["name"]

    def __str__(self):
        return self.name


class LotLetter(TimeStampedModel):
    """Surat masuk/keluar yang terkait satu lot."""

    lot = models.ForeignKey(
        Lot, verbose_name=_("Lot"), on_delete=models.CASCADE, related_name="letters"
    )
    date = models.DateField(verbose_name=_("Tanggal"), default=timezone.localdate)
    direction = models.CharField(
        verbose_name=_("Arah"),
        max_length=8,
        choices=enums.LetterDirection.choices,
        default=enums.LetterDirection.INCOMING,
    )
    number = models.CharField(
        verbose_name=_("Nomor surat"), max_length=120, blank=True, default=""
    )
    party = models.CharField(
        verbose_name=_("Dari / kepada"), max_length=255, blank=True, default=""
    )
    subject = models.CharField(verbose_name=_("Perihal"), max_length=255)
    stage = models.ForeignKey(
        Stage,
        verbose_name=_("Tahap"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="letters",
    )
    link = models.URLField(
        verbose_name=_("Tautan dokumen"), max_length=500, blank=True, default=""
    )
    file = PrivateFileField(
        max_length=255,
        verbose_name=_("Berkas"),
        upload_to=upload_letter,
        null=True,
        blank=True,
        validators=[
            FileExtensionValidator(["pdf", "jpg", "jpeg", "png"]),
            validate_upload_size,
        ],
    )
    file_name = models.CharField(
        verbose_name=_("Nama berkas"), max_length=255, blank=True, default=""
    )
    outgoing_letter = models.ForeignKey(
        "persuratan.Letter",
        verbose_name=_("Surat keluar (Persuratan)"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("Dicatat oleh"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    class Meta:
        verbose_name = _("Surat lot")
        verbose_name_plural = _("Surat lot")
        ordering = ["-date", "-pk"]

    def __str__(self):
        return f"{self.lot}: {self.subject}"


class LiveLayer(models.Model):
    """Lapisan langsung dari layanan ArcGIS FeatureServer (opsional)."""

    name = models.CharField(verbose_name=_("Nama lapisan"), max_length=160)
    kind = models.CharField(
        verbose_name=_("Jenis"),
        max_length=8,
        choices=enums.LiveLayerKind.choices,
        default=enums.LiveLayerKind.OTHER,
    )
    url = models.URLField(
        verbose_name=_("URL layanan"),
        max_length=500,
        help_text=_(
            "URL lapisan FeatureServer/MapServer (https), mis. "
            "https://host/arcgis/rest/services/NAMA/FeatureServer/0"
        ),
    )
    label_field = models.CharField(
        verbose_name=_("Atribut label / warna"),
        max_length=64,
        blank=True,
        default="",
    )
    color = models.CharField(
        verbose_name=_("Warna"), max_length=7, default="#8e5cc8", validators=[COLOR]
    )
    is_active = models.BooleanField(verbose_name=_("Aktif"), default=True)

    class Meta:
        verbose_name = _("Lapisan langsung (ArcGIS)")
        verbose_name_plural = _("Lapisan langsung (ArcGIS)")
        ordering = ["name"]

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()
        if self.url and not self.url.lower().startswith("https://"):
            raise ValidationError({"url": _("Gunakan alamat https.")})


for _model in (
    KawasanSettings,
    Region,
    Zone,
    LandUse,
    Stage,
    Lot,
    Directorate,
    RouteStep,
    RequestRoute,
    KawasanTask,
    CompanyRegister,
    LotLetter,
    LiveLayer,
):
    auditlog.register(_model)
