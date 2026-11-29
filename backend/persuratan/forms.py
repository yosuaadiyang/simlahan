import json

from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

from dokumen.forms import RichTextarea
from dokumen.sanitizer import sanitize_html
from persuratan import access, accounts, enums, fields, render
from persuratan.models import (
    ApprovalRoute,
    Letter,
    Letterhead,
    LetterType,
    Official,
)
from utils.group_permissions import UserGroup

DATE_INPUT = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
MAX_LIST_ITEMS = 60


class LetterEditor(RichTextarea):
    """Editor isi dengan menu isian persuratan (bukan isian modul dokumen)."""

    def __init__(self, attrs=None, schema=None):
        self.schema = schema or []
        super().__init__(attrs)

    def get_context(self, name, value, attrs):
        context = forms.Textarea.get_context(self, name, value, attrs)
        context["widget"]["attrs"]["data-fields"] = json.dumps(
            render.editor_groups(self.schema)
        )
        return context


class UserChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        profile = getattr(obj, "pejabat", None)
        name = render.person_name(obj)
        if profile and profile.position:
            return f"{name} — {profile.position}"
        return name


def _lines(value: str) -> list[str]:
    items = [line.strip()[:300] for line in (value or "").splitlines()]
    return [item for item in items if item][:MAX_LIST_ITEMS]


class LetterForm(forms.ModelForm):
    category = forms.ModelChoiceField(
        label=_("Kategori Dokumen"),
        queryset=None,
        required=False,
    )
    carbon_copy_text = forms.CharField(
        label=_("Daftar Tembusan"),
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
        help_text=_("Satu tujuan per baris."),
    )
    invitee_text = forms.CharField(
        label=_("Daftar Undangan"),
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
        help_text=_("Satu nama/jabatan per baris."),
    )
    reviewers = forms.CharField(
        label=_("Jalur Persetujuan"),
        required=False,
        widget=forms.HiddenInput(attrs={"data-reviewers": "1"}),
    )

    class Meta:
        model = Letter
        fields = [
            "letter_type",
            "unit",
            "nature",
            "classification",
            "letterhead",
            "incoming_number",
            "incoming_date",
            "subject",
            "addressee",
            "addressee_position",
            "enclosure",
            "address",
            "body",
            "signer1",
            "is_plh",
            "plh_for",
            "signer2",
            "route",
            "keywords",
        ]
        widgets = {
            "incoming_date": DATE_INPUT,
            "address": forms.Textarea(attrs={"rows": 3}),
            "is_plh": forms.RadioSelect(
                choices=[(False, _("TIDAK PLH")), (True, _("PLH"))]
            ),
        }
        help_texts = {
            "letterhead": _(
                "Usulan kop; dapat disesuaikan Document Control saat terbit."
            ),
            "address": _(
                'Untuk arsip/ekspedisi; surat memakai "di- Tempat" sesuai SOP.'
            ),
            "keywords": _("Untuk memudahkan pencarian dokumen."),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self._setup_querysets()
        letter_type = self._current_type()
        self.schema = fields.schema_for(letter_type)
        self.fields["body"].widget = LetterEditor(schema=self.schema)
        self.fields["body"].required = False
        self.fields["category"].initial = (
            letter_type.category_id if letter_type else None
        )
        self.fields["is_plh"].required = False
        self.fields["is_plh"].widget = forms.RadioSelect(
            choices=[("False", _("TIDAK PLH")), ("True", _("PLH"))]
        )
        if self.instance.pk:
            self.initial["carbon_copy_text"] = "\n".join(self.instance.carbon_copies)
            self.initial["invitee_text"] = "\n".join(self.instance.invitees)
            self.initial["reviewers"] = ",".join(
                str(pk)
                for pk in self.instance.reviewer_steps().values_list(
                    "user_id", flat=True
                )
            )

    def _setup_querysets(self):
        from persuratan.models import LetterCategory

        people = access.approvers()
        self.fields["category"].queryset = LetterCategory.objects.filter(is_active=True)
        self.fields["letter_type"].queryset = LetterType.objects.filter(
            is_active=True
        ).select_related("category")
        self.fields["letterhead"].queryset = Letterhead.objects.filter(is_active=True)
        for name in ("signer1", "signer2", "plh_for"):
            self.fields[name] = UserChoiceField(
                queryset=people,
                required=False,
                label=self.fields[name].label,
            )
        self.fields["plh_for"].queryset = (
            get_user_model()
            .objects.filter(is_active=True, pejabat__isnull=False)
            .select_related("pejabat")
        )
        self.fields["route"].queryset = ApprovalRoute.objects.filter(is_active=True)
        self.fields["route"].required = False

    def _current_type(self):
        raw = self.data.get(self.add_prefix("letter_type")) if self.is_bound else None
        if raw:
            return LetterType.objects.filter(
                pk=raw if str(raw).isdigit() else None
            ).first()
        return self.instance.letter_type if self.instance.letter_type_id else None

    def clean_body(self):
        body = sanitize_html(self.cleaned_data.get("body") or "")
        unknown = render.unknown_fields(body, self.schema)
        if unknown:
            raise ValidationError(
                _("Isian tidak dikenal di isi surat: %s") % ", ".join(unknown)
            )
        return body

    def clean_is_plh(self):
        return str(self.data.get(self.add_prefix("is_plh"), "")) == "True"

    def clean_reviewers(self):
        raw = self.cleaned_data.get("reviewers") or ""
        try:
            ids = [int(x) for x in raw.split(",") if x.strip()]
        except ValueError as error:
            raise ValidationError(_("Jalur persetujuan tidak sah.")) from error
        if len(ids) != len(set(ids)):
            raise ValidationError(_("Penyetuju sudah ada di jalur."))
        return ids

    def clean(self):
        data = super().clean()
        if not data.get("is_plh"):
            data["plh_for"] = None
        values, errors = fields.values_from_post(self.schema, self.data)
        for message in errors:
            self.add_error(None, message)
        self.field_values = values
        return data

    def save(self, commit=True):
        letter = super().save(commit=False)
        letter.carbon_copies = _lines(self.cleaned_data.get("carbon_copy_text"))
        letter.invitees = _lines(self.cleaned_data.get("invitee_text"))
        letter.field_values = self.field_values
        if not letter.pk:
            letter.creator = self.user
        if commit:
            letter.save()
        return letter


class DecisionForm(forms.Form):
    decision = forms.ChoiceField(
        label=_("Keputusan"),
        choices=enums.Decision.choices,
        widget=forms.RadioSelect,
    )
    note = forms.CharField(
        label=_("Catatan"),
        required=False,
        widget=forms.Textarea(
            attrs={"rows": 3, "placeholder": _("Tulis alasan / catatan…")}
        ),
        help_text=_("Wajib bila dikembalikan untuk revisi atau ditolak."),
    )


class ResubmitForm(forms.Form):
    mode = forms.ChoiceField(
        label=_("Setelah revisi selesai, kirim ulang dengan cara"),
        choices=enums.ResubmitMode.choices,
        widget=forms.RadioSelect,
        initial=enums.ResubmitMode.CONTINUE,
    )


class PublishForm(forms.Form):
    letter_number = forms.CharField(
        label=_("Nomor Surat"),
        max_length=128,
        required=False,
        help_text=_("Biarkan usulan otomatis atau isi nomor manual."),
    )
    letter_date = forms.DateField(label=_("Tanggal Surat"), widget=DATE_INPUT)
    letterhead = forms.ModelChoiceField(
        label=_("Kop final"), queryset=Letterhead.objects.filter(is_active=True)
    )
    body = forms.CharField(
        label=_("Isi surat (edit akhir)"),
        required=False,
        widget=LetterEditor(),
    )


class ReturnForm(forms.Form):
    note = forms.CharField(
        label=_("Catatan revisi"), widget=forms.Textarea(attrs={"rows": 3})
    )


class SignatureForm(forms.Form):
    name = forms.CharField(label=_("Nama pada tanda tangan"), max_length=255)
    image = forms.FileField(
        label=_("Gambar tanda tangan (PNG/JPG, maks. 2 MB)"),
        widget=forms.ClearableFileInput(attrs={"accept": "image/png,image/jpeg"}),
    )


class SignupForm(forms.Form):
    email = forms.EmailField(label=_("Surel"))
    name = forms.CharField(label=_("Nama lengkap"), max_length=255)
    position = forms.CharField(label=_("Jabatan"), max_length=255, required=False)
    unit = forms.CharField(
        label=_("Bagian / Direktorat"), max_length=255, required=False
    )
    password1 = forms.CharField(label=_("Sandi"), widget=forms.PasswordInput)
    password2 = forms.CharField(label=_("Ulangi sandi"), widget=forms.PasswordInput)

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if not accounts.email_allowed(email):
            raise ValidationError(_("Gunakan surel domain perusahaan yang terdaftar."))
        return email

    def clean(self):
        data = super().clean()
        first, second = data.get("password1"), data.get("password2")
        if first and second and first != second:
            self.add_error("password2", _("Ulangi sandi tidak sama."))
        elif first:
            user = get_user_model()(
                username=data.get("email", ""),
                email=data.get("email", ""),
                first_name=data.get("name", ""),
            )
            try:
                password_validation.validate_password(first, user)
            except ValidationError as error:
                self.add_error("password1", error)
        return data


class ActivationForm(forms.Form):
    email = forms.EmailField(label=_("Surel terdaftar"))


class OfficialAdminForm(forms.ModelForm):
    """Daftarkan pengguna & pejabat: membuat akun bila surel belum terdaftar."""

    email = forms.EmailField(label=_("Surel"))
    full_name = forms.CharField(label=_("Nama lengkap"), max_length=255)
    signature = forms.FileField(
        label=_("Gambar tanda tangan (PNG/JPG)"),
        required=False,
        help_text=_("Admin dapat mengunggah TTD pejabat. Maks. 2 MB."),
        widget=forms.ClearableFileInput(attrs={"accept": "image/png,image/jpeg"}),
    )

    class Meta:
        model = Official
        fields = ["position", "unit", "can_approve", "is_document_control", "is_active"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            user = self.instance.user
            self.fields["email"].initial = user.email
            self.fields["full_name"].initial = user.get_full_name()

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        User = get_user_model()
        others = User.objects.filter(email__iexact=email)
        if self.instance.pk:
            others = others.exclude(pk=self.instance.user_id)
        existing = others.first()
        if existing is not None and Official.objects.filter(user=existing).exists():
            raise ValidationError(
                _("Surel ini sudah terdaftar sebagai pengguna persuratan.")
            )
        self.existing_user = existing
        return email

    def save_user(self):
        User = get_user_model()
        first, _sep, last = self.cleaned_data["full_name"].strip().partition(" ")
        if self.instance.pk:
            user = self.instance.user
        else:
            user = getattr(self, "existing_user", None) or User(
                username=self.cleaned_data["email"]
            )
            if not user.pk:
                user.set_unusable_password()
        user.email = self.cleaned_data["email"]
        user.first_name, user.last_name = first[:150], last[:150]
        user.is_active = True
        user.save()
        group = Group.objects.get_or_create(
            pk=UserGroup.STAF_PERSURATAN, defaults={"name": "Staf Persuratan"}
        )[0]
        user.groups.add(group)
        return user
