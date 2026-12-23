"""Formulir portal pemohon dan panel petugas."""

from decimal import Decimal

from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.forms import AuthenticationForm, UsernameField
from django.utils.translation import gettext_lazy as _

from alokasi import enums
from alokasi.models import (
    Applicant,
    Application,
    ApplicationDocument,
    DevelopmentReport,
    InvestmentSector,
    Invoice,
    RequirementDocType,
    VerificationCriterion,
)
from utils.app_links import officer_home

User = get_user_model()

DATE_INPUT = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")


def _normalize_email(value: str) -> str:
    return (value or "").strip().lower()


# Profil investor; pendaftaran pemohon biasa tidak menampilkannya.
INVESTOR_FIELDS = (
    "is_investor",
    "interest_sectors",
    "capital_origin",
    "origin_country",
    "website",
)


class ApplicantProfileForm(forms.ModelForm):
    class Meta:
        model = Applicant
        fields = (
            "applicant_type",
            "name",
            "nib",
            "npwp",
            "nik",
            "pic_name",
            "pic_position",
            "phone",
            "address",
            "city",
        ) + INVESTOR_FIELDS
        widgets = {
            "address": forms.Textarea(attrs={"rows": 3}),
            "nik": forms.TextInput(attrs={"maxlength": 16, "inputmode": "numeric"}),
            "interest_sectors": forms.CheckboxSelectMultiple,
            "website": forms.URLInput(attrs={"placeholder": "https://"}),
        }
        help_texts = {
            "nib": _("Wajib untuk badan usaha (Nomor Induk Berusaha dari OSS)."),
            "nik": _("Disimpan terenkripsi."),
            "interest_sectors": _(
                "Dipakai untuk menampilkan lahan yang sesuai di dasbor dan mengisi "
                "formulir minat investasi."
            ),
        }

    # Data identitas yang diverifikasi petugas dan dicetak pada dokumen terbit.
    IDENTITY_FIELDS = (
        "applicant_type",
        "name",
        "nib",
        "npwp",
        "nik",
        "pic_name",
        "pic_position",
        "address",
        "city",
    )

    def __init__(self, *args, identity_locked=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.identity_locked = identity_locked
        if identity_locked:
            # Field nonaktif: nilai kiriman diabaikan, nilai tersimpan dipakai.
            for name in self.IDENTITY_FIELDS:
                if name in self.fields:
                    self.fields[name].disabled = True
        if "interest_sectors" in self.fields:
            self.fields["interest_sectors"].queryset = InvestmentSector.objects.filter(
                is_active=True
            )
        if "capital_origin" in self.fields:
            # Pemohon yang bukan investor tidak wajib mengisinya.
            self.fields["capital_origin"].required = False

    def clean_capital_origin(self):
        return self.cleaned_data.get("capital_origin") or enums.CapitalOrigin.DOMESTIC

    def clean(self):
        cleaned = super().clean()
        # Saat dikunci, identitas memakai nilai tersimpan yang sudah diverifikasi
        # petugas dan tidak bisa diubah pemohon; jangan menghalangi perubahan
        # kontak karena aturan field yang terkunci.
        if not self.identity_locked:
            self._clean_identity(cleaned)
        if (
            "capital_origin" in self.fields
            and cleaned.get("capital_origin") == enums.CapitalOrigin.FOREIGN
            and not cleaned.get("origin_country")
        ):
            self.add_error("origin_country", _("Isi negara asal untuk PMA."))
        return cleaned

    def _clean_identity(self, cleaned):
        if cleaned.get(
            "applicant_type"
        ) == enums.ApplicantType.COMPANY and not cleaned.get("nib"):
            self.add_error("nib", _("NIB wajib diisi untuk badan usaha."))
        nik = cleaned.get("nik") or ""
        if nik and (not nik.isdigit() or len(nik) != 16):
            self.add_error("nik", _("NIK harus 16 digit angka."))


class RegistrationForm(ApplicantProfileForm):
    email = forms.EmailField(
        label=_("Surel"), help_text=_("Dipakai untuk masuk dan menerima notifikasi.")
    )
    password1 = forms.CharField(
        label=_("Kata sandi"),
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text=_("Minimal 10 karakter, tidak boleh hanya angka atau terlalu umum."),
    )
    password2 = forms.CharField(
        label=_("Ulangi kata sandi"),
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    agree = forms.BooleanField(
        label=_(
            "Saya menyatakan data yang saya isi benar dan menyetujui ketentuan layanan."
        ),
    )

    field_order = ["email", "password1", "password2"]

    def __init__(self, *args, investor: bool = False, **kwargs):
        super().__init__(*args, **kwargs)
        self.investor = investor
        # Lewat pendaftaran investor akun langsung menjadi akun investor.
        removed = ("is_investor",) if investor else INVESTOR_FIELDS
        for name in removed:
            del self.fields[name]
        if investor:
            sectors = self.fields["interest_sectors"]
            sectors.required = sectors.queryset.exists()

    def clean_email(self):
        email = _normalize_email(self.cleaned_data["email"])
        if (
            User.objects.filter(email__iexact=email).exists()
            or User.objects.filter(username__iexact=email).exists()
        ):
            raise forms.ValidationError(
                _(
                    "Surel ini sudah terdaftar. Silakan masuk atau atur ulang kata sandi."
                )
            )
        return email

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get("password1"), cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", _("Kata sandi tidak sama."))
        if p1 and cleaned.get("email"):
            candidate = User(
                username=cleaned["email"],
                email=cleaned["email"],
                first_name=cleaned.get("pic_name", ""),
            )
            try:
                password_validation.validate_password(p1, candidate)
            except forms.ValidationError as error:
                self.add_error("password1", error)
        return cleaned


class GuestAccountForm(RegistrationForm):
    """Data perusahaan + kata sandi di formulir LoI bagi yang belum punya akun.

    NIK tidak diminta di sini (bisa dilengkapi di profil) dan persetujuannya
    memakai kotak pernyataan formulir LoI."""

    field_order = [
        "applicant_type",
        "name",
        "nib",
        "npwp",
        "address",
        "city",
        "pic_name",
        "pic_position",
        "phone",
        "email",
        "password1",
        "password2",
    ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("agree", "nik"):
            del self.fields[name]
        self.fields["address"].widget.attrs["rows"] = 2
        for name, token in (
            ("name", "organization"),
            ("address", "street-address"),
            ("city", "address-level2"),
            ("pic_name", "name"),
            ("pic_position", "organization-title"),
            ("phone", "tel"),
            ("email", "email"),
        ):
            self.fields[name].widget.attrs["autocomplete"] = token
        self.fields["email"].help_text = _(
            "Nomor permohonan, balasan petugas, dan tautan aktivasi dikirim ke sini."
        )


class PortalLoginForm(AuthenticationForm):
    """Satu pintu masuk: pemohon/investor memakai surel, petugas memakai nama
    pengguna. Batas percobaan per alamat dan per akun ada di
    users.middleware.LoginThrottleMiddleware; OTP petugas tetap diminta
    users.middleware.OfficerOTPMiddleware."""

    username = UsernameField(
        label=_("Surel atau nama pengguna"),
        max_length=150,
        widget=forms.TextInput(
            attrs={
                "autofocus": True,
                "autocomplete": "username",
                "autocapitalize": "none",
                "spellcheck": "false",
            }
        ),
    )
    password = forms.CharField(
        label=_("Kata sandi"),
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )

    error_messages = {
        "invalid_login": _("Surel/nama pengguna atau kata sandi salah."),
        "inactive": _("Akun belum diaktifkan. Periksa surel aktivasi Anda."),
        "no_access": _(
            "Akun ini belum diberi akses ke aplikasi mana pun. Hubungi administrator."
        ),
    }

    def clean_username(self):
        """Surel pemohon tersimpan huruf kecil; nama petugas dipakai apa adanya."""
        value = self.cleaned_data["username"].strip()
        if "@" not in value or User.objects.filter(username=value).exists():
            return value
        return _normalize_email(value)

    def clean(self):
        try:
            return super().clean()
        except forms.ValidationError as error:
            # ModelBackend menolak akun nonaktif seperti sandi salah. Bila sandinya
            # benar, beri tahu bahwa akun belum diaktifkan (bukan "sandi salah").
            if error.code == "invalid_login":
                user = User.objects.filter(
                    username__iexact=self.cleaned_data.get("username") or "",
                    is_active=False,
                    pemohon__isnull=False,
                ).first()
                if user and user.check_password(self.cleaned_data.get("password")):
                    raise forms.ValidationError(
                        self.error_messages["inactive"], code="inactive"
                    )
            raise

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not hasattr(user, "pemohon") and officer_home(user) is None:
            raise forms.ValidationError(
                self.error_messages["no_access"], code="no_access"
            )


class ResendActivationForm(forms.Form):
    email = forms.EmailField(label=_("Surel"))

    def clean_email(self):
        return _normalize_email(self.cleaned_data["email"])


class AllocationApplicationForm(forms.ModelForm):
    """Data rencana usaha. Kelengkapan diperiksa saat diajukan, jadi draf boleh sebagian."""

    class Meta:
        model = Application
        fields = (
            "activity",
            "investment_value",
            "workforce",
            "development_months",
            "description",
        )
        widgets = {"description": forms.Textarea(attrs={"rows": 6})}
        help_texts = {
            "investment_value": _("Perkiraan total nilai investasi dalam rupiah."),
            "description": _(
                "Jelaskan rencana usaha, tahapan pembangunan, dan manfaatnya."
            ),
        }

    def clean_investment_value(self):
        value = self.cleaned_data.get("investment_value")
        if value is not None and value <= 0:
            raise forms.ValidationError(_("Nilai investasi harus lebih dari nol."))
        return value


class RecipientEmailMixin:
    def clean_recipient_email(self):
        email = _normalize_email(self.cleaned_data["recipient_email"])
        recipient = (
            Applicant.objects.select_related("user")
            .filter(user__email__iexact=email, user__is_active=True)
            .first()
        )
        if recipient is None:
            raise forms.ValidationError(
                _(
                    "Penerima hak harus sudah memiliki akun pemohon aktif dengan surel ini."
                )
            )
        self.recipient = recipient
        return email


class TransferApplicationForm(RecipientEmailMixin, forms.Form):
    recipient_email = forms.EmailField(
        label=_("Surel akun penerima hak"),
        help_text=_("Penerima hak harus mendaftar di portal terlebih dahulu."),
    )
    transfer_reason = forms.CharField(
        label=_("Alasan / dasar peralihan"), widget=forms.Textarea(attrs={"rows": 4})
    )


# Layanan atas alokasi sendiri (semua selain peralihan hak).
SERVICE_APPLICATION_TYPES = tuple(
    (value, label)
    for value, label in enums.ServiceType.choices
    if value in enums.OWN_ALLOCATION_SERVICES and value != enums.ServiceType.TRANSFER
)

# Penjelasan singkat tiap layanan untuk daftar di halaman alokasi.
SERVICE_HINTS = {
    enums.ServiceType.EXTENSION: _("Tambah jangka waktu sebelum alokasi berakhir."),
    enums.ServiceType.RENEWAL: _("Jangka waktu baru setelah alokasi berakhir."),
    enums.ServiceType.SPLIT: _("Pecah PL induk menjadi beberapa PL."),
    enums.ServiceType.REMEASURE: _("Ukur ulang objek penetapan lokasi."),
    enums.ServiceType.REVISE_PL: _("Periksa ulang dan perbaiki data PL."),
    enums.ServiceType.MERGE_PL: _("Satukan beberapa PL milik Anda menjadi satu."),
    enums.ServiceType.ADJUSTMENT: _(
        "Sesuaikan dokumen alokasi dengan KKPR yang terbit."
    ),
    enums.ServiceType.RECOMMENDATION: _(
        "Surat rekomendasi untuk pengurusan sertipikat hak atas tanah."
    ),
    enums.ServiceType.UNBLOCK: _("Ajukan pembukaan blokir PL beserta alasannya."),
    enums.ServiceType.REPLACEMENT: _(
        "Ganti KPT/PPT/PL yang hilang atau rusak; dokumen lama tidak berlaku."
    ),
    enums.ServiceType.MORTGAGE: _("Persetujuan pembebanan hak tanggungan (bank)."),
    enums.ServiceType.AUCTION: _("Persetujuan lelang atas hak tanah ini."),
    enums.ServiceType.KPT_CHANGE: _(
        "Terbitkan KPT dan PPT perubahan (mis. perubahan data atau peruntukan)."
    ),
    enums.ServiceType.KPT_NEW: _(
        "Terbitkan KPT dan PPT baru menggantikan dokumen alokasi lama."
    ),
}


def service_choices(allocation) -> list[tuple[str, str]]:
    """Layanan yang dapat diajukan untuk alokasi ini pada keadaannya sekarang."""
    if allocation is None:
        return list(SERVICE_APPLICATION_TYPES)
    if allocation.status == enums.AllocationStatus.EXPIRED:
        allowed = () if allocation.is_blocked else (enums.ServiceType.RENEWAL,)
    elif allocation.status != enums.AllocationStatus.ACTIVE:
        allowed = ()
    elif allocation.is_blocked:
        allowed = (enums.ServiceType.UNBLOCK,)
    else:
        allowed = tuple(
            value
            for value, _label in SERVICE_APPLICATION_TYPES
            if value != enums.ServiceType.UNBLOCK
        )
    return [(v, label) for v, label in SERVICE_APPLICATION_TYPES if v in allowed]


class ServiceApplicationForm(forms.Form):
    service_type = forms.ChoiceField(
        label=_("Jenis layanan"), choices=SERVICE_APPLICATION_TYPES
    )
    reason = forms.CharField(
        label=_("Alasan / uraian permohonan"), widget=forms.Textarea(attrs={"rows": 4})
    )

    def __init__(self, *args, allocation=None, **kwargs):
        super().__init__(*args, **kwargs)
        if allocation is not None:
            self.fields["service_type"].choices = service_choices(allocation)


class ServiceReasonEditForm(forms.ModelForm):
    class Meta:
        model = Application
        fields = ("transfer_reason",)
        labels = {"transfer_reason": _("Alasan / uraian permohonan")}
        widgets = {"transfer_reason": forms.Textarea(attrs={"rows": 4})}


class TransferEditForm(RecipientEmailMixin, forms.ModelForm):
    recipient_email = forms.EmailField(label=_("Surel akun penerima hak"))

    class Meta:
        model = Application
        fields = ("transfer_reason",)
        widgets = {"transfer_reason": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.recipient_id:
            self.fields["recipient_email"].initial = self.instance.recipient.email

    def save(self, commit=True):
        self.instance.recipient = self.recipient
        return super().save(commit=commit)


class DocumentUploadForm(forms.ModelForm):
    class Meta:
        model = ApplicationDocument
        fields = ("doc_type", "file")
        help_texts = {"file": _("PDF, JPG, atau PNG; maksimal 10 MB.")}

    def __init__(self, *args, application, **kwargs):
        super().__init__(*args, **kwargs)
        self.instance.application = application
        self.fields["doc_type"].queryset = RequirementDocType.for_application(
            application
        )
        self.fields["doc_type"].empty_label = _("— pilih jenis dokumen —")

    def save(self, commit=True):
        self.instance.original_name = self.cleaned_data["file"].name[:255]
        return super().save(commit=commit)


class PaymentProofForm(forms.ModelForm):
    class Meta:
        model = Invoice
        fields = ("payment_proof",)
        labels = {"payment_proof": _("Bukti pembayaran")}
        help_texts = {"payment_proof": _("PDF, JPG, atau PNG; maksimal 10 MB.")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["payment_proof"].required = True


class DevelopmentReportForm(forms.ModelForm):
    class Meta:
        model = DevelopmentReport
        fields = (
            "report_date",
            "stage",
            "progress_percent",
            "realized_investment",
            "workforce",
            "description",
            "photo",
        )
        widgets = {
            "report_date": DATE_INPUT,
            "description": forms.Textarea(attrs={"rows": 4}),
        }

    def clean_report_date(self):
        from django.utils import timezone

        value = self.cleaned_data["report_date"]
        if value > timezone.localdate():
            raise forms.ValidationError(_("Tanggal laporan tidak boleh di masa depan."))
        return value


class VerifyCodeForm(forms.Form):
    code = forms.UUIDField(
        label=_("Kode verifikasi"),
        help_text=_("Kode tercetak di bawah kode QR pada dokumen."),
        error_messages={"invalid": _("Format kode tidak valid.")},
    )


class TrackApplicationForm(forms.Form):
    """Lacak permohonan alokasi atau LoI tanpa login: nomor + PIN."""

    number = forms.CharField(
        label=_("Nomor permohonan atau LoI"),
        max_length=32,
        widget=forms.TextInput(attrs={"placeholder": "INV-2026-00001"}),
    )
    pin = forms.CharField(
        label=_("PIN pelacakan"),
        max_length=20,
        help_text=_(
            "Tertera di halaman permohonan Anda di portal dan di bukti kirim LoI."
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("autocomplete", "off")


class UwtCalculatorForm(forms.Form):
    """Simulasi biaya UWT; tidak menyimpan data apa pun."""

    plot = forms.ModelChoiceField(
        label=_("Lahan"), queryset=None, empty_label=_("— pilih lahan —")
    )
    area_m2 = forms.DecimalField(
        label=_("Luas (m²)"), min_value=Decimal("0.01"), max_digits=16, decimal_places=2
    )
    years = forms.IntegerField(
        label=_("Jangka waktu (tahun)"), min_value=1, max_value=99
    )

    def __init__(self, *args, **kwargs):
        from alokasi.models import LandPlot

        super().__init__(*args, **kwargs)
        self.fields["plot"].queryset = LandPlot.objects.filter(is_published=True)


class UwtTariffCalculatorForm(forms.Form):
    """Simulasi UWT menurut wilayah, peruntukan, dan jenis pengurusan (ala LMS)."""

    region = forms.ModelChoiceField(
        label=_("Wilayah"), queryset=None, empty_label=_("— pilih wilayah —")
    )
    land_use = forms.ChoiceField(label=_("Peruntukan"))
    area_m2 = forms.DecimalField(
        label=_("Luas (m²)"), min_value=Decimal("0.01"), max_digits=16, decimal_places=2
    )
    kind = forms.ChoiceField(label=_("Jenis pengurusan"), widget=forms.RadioSelect)
    end_date = forms.DateField(
        label=_("Tanggal berakhir UWT"),
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
        help_text=_(
            "Untuk perpanjangan/pembaruan: denda dihitung bila tanggal ini sudah lewat."
        ),
    )

    def __init__(self, *args, **kwargs):
        from alokasi.models import UwtRegion, UwtTariff

        super().__init__(*args, **kwargs)
        tariffs = UwtTariff.objects.filter(is_active=True, region__is_active=True)
        self.fields["region"].queryset = UwtRegion.objects.filter(
            is_active=True, tariffs__in=tariffs
        ).distinct()
        uses = sorted(set(tariffs.values_list("land_use", flat=True)))
        self.fields["land_use"].choices = [("", _("— pilih peruntukan —"))] + [
            (use, use) for use in uses
        ]
        self.fields["kind"].choices = UwtTariff.Kind.choices
        self.fields["kind"].initial = UwtTariff.Kind.NEW

    def clean(self):
        from alokasi.models import UwtTariff

        data = super().clean()
        region, land_use, kind = (
            data.get("region"),
            data.get("land_use"),
            data.get("kind"),
        )
        if region and land_use and kind:
            tariff = UwtTariff.objects.filter(
                region=region, land_use=land_use, kind=kind, is_active=True
            ).first()
            if tariff is None:
                raise forms.ValidationError(
                    _(
                        "Tarif untuk wilayah, peruntukan, dan jenis pengurusan ini "
                        "belum tersedia."
                    )
                )
            data["tariff"] = tariff
        if kind == UwtTariff.Kind.RENEWAL and not data.get("end_date"):
            self.add_error(
                "end_date", _("Isi tanggal berakhir UWT untuk menghitung pembaruan.")
            )
        return data


class ContactForm(forms.Form):
    name = forms.CharField(label=_("Nama lengkap"), max_length=255)
    email = forms.EmailField(label=_("Surel"))
    phone = forms.CharField(label=_("No. telepon"), max_length=32)
    subject = forms.CharField(label=_("Subjek"), max_length=255)
    body = forms.CharField(
        label=_("Isi pesan"),
        max_length=5000,
        widget=forms.Textarea(attrs={"rows": 6}),
    )
    # Isian jebakan robot: harus tetap kosong (disembunyikan dengan CSS).
    website = forms.CharField(label=_("Situs web"), required=False)

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()
        digits = sum(c.isdigit() for c in phone)
        if digits < 8 or any(c not in "0123456789+-() " for c in phone):
            raise forms.ValidationError(_("Nomor telepon tidak valid."))
        return phone

    def clean_subject(self):
        # CRLF pada subjek ditolak Django (BadHeaderError) sehingga notifikasi
        # petugas hilang diam-diam; normalisasikan menjadi satu baris.
        return " ".join(self.cleaned_data["subject"].split())


# --------------------------------------------------------------------------
# Panel petugas
# --------------------------------------------------------------------------


class OfficerNoteForm(forms.Form):
    note = forms.CharField(
        label=_("Catatan"), widget=forms.Textarea(attrs={"rows": 4, "cols": 80})
    )

    def __init__(self, *args, required=True, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["note"].required = required


class ScoreForm(forms.Form):
    """Satu baris nilai per kriteria aktif untuk verifikator yang sedang masuk."""

    def __init__(self, *args, application, verifier, **kwargs):
        super().__init__(*args, **kwargs)
        self.criteria = list(VerificationCriterion.objects.filter(is_active=True))
        existing = {
            s.criterion_id: s for s in application.scores.filter(verifier=verifier)
        }
        for criterion in self.criteria:
            current = existing.get(criterion.pk)
            self.fields[f"score_{criterion.pk}"] = forms.DecimalField(
                label=f"{criterion.name} (bobot {criterion.weight}%)",
                help_text=criterion.description,
                min_value=0,
                max_value=100,
                max_digits=5,
                decimal_places=2,
                initial=current.score if current else None,
            )
            self.fields[f"note_{criterion.pk}"] = forms.CharField(
                label=_("Catatan"),
                required=False,
                widget=forms.Textarea(attrs={"rows": 2, "cols": 80}),
                initial=current.note if current else "",
            )

    def rows(self):
        for criterion in self.criteria:
            yield criterion, self[f"score_{criterion.pk}"], self[f"note_{criterion.pk}"]
