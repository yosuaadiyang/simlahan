import base64
import uuid

import django.contrib.auth.models
from django.contrib import admin
from django.contrib.auth.models import AbstractUser as DjangoAbstractUser
from django.db import models, transaction
from django.db.models.functions import Upper
from django.utils.translation import gettext_lazy as _
from rest_framework.authtoken.models import Token


class OfficerUserManager(models.Manager):
    def get_queryset(self):
        """
        Returns users that are officers (internal staff) of the organisation.

        An officer is an active user who belongs to at least one permission group
        (e.g. "Penelusur", "Penyusun", "Admin"). Groups are assigned directly by an
        administrator; there is no external identity provider dependency.
        """
        return (
            super()
            .get_queryset()
            .filter(is_active=True, groups__isnull=False)
            .distinct()
        )


class AbstractUser(DjangoAbstractUser):
    uuid = models.UUIDField(unique=True, default=uuid.uuid4, editable=False)
    department_name = models.CharField(
        verbose_name=_("Department"), max_length=100, null=True, blank=True
    )
    last_api_use = models.DateField(
        null=True, blank=True, verbose_name=_("Latest API token usage date")
    )

    class Meta(DjangoAbstractUser.Meta):
        abstract = True

    def save(self, *args, **kwargs):
        if self.uuid is None:
            self.uuid = uuid.uuid4()
        if not self.username:
            # Nama pengguna otomatis bila dibuat tanpa username (mis. via API/impor).
            encoded = base64.b32encode(self.uuid.bytes).decode().rstrip("=").lower()
            self.username = f"u-{encoded}"
        return super().save(*args, **kwargs)

    def get_display_name(self):
        if self.first_name and self.last_name:
            return f"{self.first_name} {self.last_name}".strip()
        return self.email or self.username


class User(AbstractUser):
    # Default manager needs to be set due to having custom manager.
    objects = django.contrib.auth.models.UserManager()

    # Manager for users that are officers (internal staff)
    officers = OfficerUserManager()

    service_units = models.ManyToManyField(
        "leasing.ServiceUnit", related_name="users", verbose_name=_("Service units")
    )

    class Meta(AbstractUser.Meta):
        # Pendaftaran, lupa sandi, dan undangan mencari akun menurut surel /
        # nama pengguna tanpa membedakan huruf (``__iexact`` = UPPER(...)).
        # Tanpa indeks ini setiap pencarian memindai seluruh tabel pengguna.
        indexes = [
            models.Index(Upper("email"), name="users_user_email_upper_idx"),
            models.Index(Upper("username"), name="users_user_username_upper_idx"),
        ]

    recursive_get_related_skip_relations = [
        "auth_token",
        "logentry",
        "emaillog",
        "emaillogs",
        "Emaillog_recipients+",
        "groups",
        "user_permissions",
        "outstandingtoken",
        "favourite",
        "answer",
        "plotsearch",
        "areasearch",
        "areasearchstatusnote",
        "targetstatus",
        "informationcheck",
        "service_units",
        "credit_decisions",
    ]

    @admin.display(boolean=True, description=_("Token exists"))
    def has_token(self) -> bool:
        return Token.objects.filter(user=self).exists()

    @transaction.atomic
    def update_service_units(self):
        """Updates users Service Units according to Service Unit Group Mappings"""
        from leasing.models.service_unit import ServiceUnitGroupMapping

        group_mappings = {
            mapping.group: mapping.service_unit
            for mapping in ServiceUnitGroupMapping.objects.all()
        }
        managed_service_units = set(group_mappings.values())
        old_service_units = set(
            self.service_units.filter(id__in=[s.id for s in managed_service_units])
        )
        new_service_units = set(
            [group_mappings[x] for x in self.groups.all() if x in group_mappings]
        )

        service_units_to_delete = old_service_units.difference(new_service_units)
        if service_units_to_delete:
            self.service_units.remove(*service_units_to_delete)

        service_units_to_add = new_service_units.difference(old_service_units)
        if service_units_to_add:
            self.service_units.add(*service_units_to_add)

        # Petugas tanpa unit layanan tidak bisa memakai aplikasi petugas. Bila
        # instalasi hanya punya satu unit, pasangkan otomatis (pemohon portal
        # tidak memakai aplikasi petugas sehingga dilewati).
        if not hasattr(self, "pemohon") and not self.service_units.exists():
            from leasing.models.service_unit import ServiceUnit

            units = list(ServiceUnit.objects.all()[:2])
            if len(units) == 1:
                self.service_units.add(units[0])


class LoginOTP(models.Model):
    """Kode sekali pakai (OTP) yang dikirim lewat surel saat petugas masuk.

    Aktif bila ``OFFICER_OTP_REQUIRED`` diisi. Kode hanya disimpan dalam bentuk
    hash; ``token`` mengikat kode ke satu percobaan masuk.
    """

    PURPOSE_API = "api"
    PURPOSE_SESSION = "sesi"

    user = models.ForeignKey(
        "users.User", related_name="login_otps", on_delete=models.CASCADE
    )
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    purpose = models.CharField(max_length=8)
    code_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _("Login OTP")
        verbose_name_plural = _("Login OTPs")
        ordering = ["-created_at"]


class AccountDeletionRequest(models.Model):
    """Permintaan hapus akun dari pemiliknya (aplikasi mobile atau portal).

    Akun langsung dinonaktifkan dan seluruh kredensialnya dicabut saat
    permintaan dibuat. Superuser lalu menghapus akun beserta data pribadinya,
    kecuali arsip yang wajib disimpan menurut peraturan, dan menandai
    permintaan selesai. Nama pengguna dan surel disalin agar jejak tetap ada
    setelah akunnya dihapus.
    """

    CHANNEL_APP = "aplikasi"
    CHANNEL_PORTAL = "portal"
    CHANNEL_CHOICES = [
        (CHANNEL_APP, "Aplikasi mobile"),
        (CHANNEL_PORTAL, "Portal web"),
    ]

    user = models.ForeignKey(
        "users.User",
        verbose_name="Akun",
        related_name="+",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    username = models.CharField(verbose_name="Nama pengguna", max_length=150)
    email = models.EmailField(verbose_name="Surel", blank=True)
    full_name = models.CharField(verbose_name="Nama", max_length=300, blank=True)
    account_type = models.CharField(verbose_name="Jenis akun", max_length=32)
    channel = models.CharField(
        verbose_name="Diajukan lewat", max_length=16, choices=CHANNEL_CHOICES
    )
    reason = models.TextField(verbose_name="Alasan", blank=True)
    requested_at = models.DateTimeField(verbose_name="Diajukan", auto_now_add=True)
    completed_at = models.DateTimeField(
        verbose_name="Selesai diproses", null=True, blank=True
    )
    completed_by = models.ForeignKey(
        "users.User",
        verbose_name="Diproses oleh",
        related_name="+",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    note = models.TextField(verbose_name="Catatan petugas", blank=True)

    class Meta:
        verbose_name = _("Account deletion request")
        verbose_name_plural = _("Account deletion requests")
        ordering = ["-requested_at"]

    def __str__(self):
        return f"{self.username} ({self.requested_at:%d-%m-%Y})"
