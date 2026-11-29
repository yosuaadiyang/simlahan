import json

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from persuratan import access, accounts, builtin, enums, fields, render
from persuratan.forms import LetterEditor, OfficialAdminForm, UserChoiceField
from persuratan.models import (
    ApprovalRoute,
    Letter,
    LetterCategory,
    Letterhead,
    LetterType,
    Official,
    PersuratanSettings,
    RouteStep,
    StaffSignup,
)

FIELD_HELP = _(
    "Daftar JSON. Contoh: "
    '[{"key": "lokasi", "label": "Lokasi", "type": "teks", "required": true}]. '
    'Jenis: teks, paragraf, angka, uang, tanggal, pilihan (isi "options"), '
    "teks_kaya, daftar_bernomor, daftar_butir, tabel_item (menghasilkan juga "
    "<kunci>_total dan <kunci>_terbilang), gambar. Pakai di template sebagai "
    "{{ isian.<kunci> }}."
)


class PersuratanSettingsForm(forms.ModelForm):
    class Meta:
        model = PersuratanSettings
        fields = "__all__"
        widgets = {"general_template": LetterEditor()}

    def clean_general_template(self):
        value = self.cleaned_data.get("general_template") or ""
        unknown = render.unknown_fields(value, [])
        if unknown:
            raise ValidationError(_("Isian tidak dikenal: %s") % ", ".join(unknown))
        return value


@admin.register(PersuratanSettings)
class PersuratanSettingsAdmin(admin.ModelAdmin):
    form = PersuratanSettingsForm

    def has_add_permission(self, request):
        return not PersuratanSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        config = PersuratanSettings.load()
        return redirect(
            reverse("admin:persuratan_persuratansettings_change", args=[config.pk])
        )


@admin.register(LetterCategory)
class LetterCategoryAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "order", "is_active")
    list_editable = ("order", "is_active")
    search_fields = ("code", "name")


class LetterTypeForm(forms.ModelForm):
    fields_json = forms.CharField(
        label=_("Isian khusus"),
        required=False,
        widget=forms.Textarea(attrs={"rows": 8, "class": "vLargeTextField"}),
        help_text=FIELD_HELP,
    )
    template_file = forms.FileField(
        label=_("Unggah template .docx"),
        required=False,
        help_text=_("Isi Word diubah menjadi template isi (menggantikan isi di atas)."),
        widget=forms.ClearableFileInput(attrs={"accept": ".docx"}),
    )

    class Meta:
        model = LetterType
        exclude = ["fields"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        schema = fields.schema_for(self.instance) if self.instance.pk else []
        self.fields["template_body"].widget = LetterEditor(schema=schema)
        self.initial["fields_json"] = json.dumps(schema, indent=2, ensure_ascii=False)

    def clean_fields_json(self):
        raw = (self.cleaned_data.get("fields_json") or "").strip()
        try:
            data = json.loads(raw) if raw else []
        except json.JSONDecodeError as error:
            raise ValidationError(_("JSON tidak sah: %s") % error.msg) from error
        return fields.validate_schema(data)

    def clean_template_file(self):
        upload = self.cleaned_data.get("template_file")
        if not upload:
            return None
        if not upload.name.lower().endswith(".docx"):
            raise ValidationError(_("Gunakan file .docx"))
        from dokumen.merge import TemplateRenderError, docx_to_html

        try:
            return docx_to_html(upload.read())
        except (TemplateRenderError, ValueError, KeyError, OSError) as error:
            raise ValidationError(_("Berkas Word tidak terbaca.")) from error

    def clean(self):
        data = super().clean()
        body = data.get("template_file") or data.get("template_body") or ""
        unknown = render.unknown_fields(body, data.get("fields_json") or [])
        if unknown:
            raise ValidationError(
                _("Isian tidak dikenal di template: %s") % ", ".join(unknown)
            )
        return data

    def save(self, commit=True):
        item = super().save(commit=False)
        item.fields = self.cleaned_data.get("fields_json") or []
        converted = self.cleaned_data.get("template_file")
        if converted is not None:
            item.template_body = converted
            item.template_name = self.files["template_file"].name[:255]
        if item.pk and self.has_changed():
            item.template_version = (item.template_version or 0) + 1
        if commit:
            item.save()
        return item


@admin.register(LetterType)
class LetterTypeAdmin(admin.ModelAdmin):
    form = LetterTypeForm
    list_display = (
        "code",
        "name",
        "category",
        "layout",
        "template_status",
        "is_active",
    )
    list_filter = ("category", "layout", "is_active")
    search_fields = ("code", "name")
    readonly_fields = ("template_name", "template_version", "builtin_key")
    actions = ["reinstall_builtin"]
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "category",
                    "code",
                    "name",
                    "layout",
                    "subjects",
                    "is_active",
                    "order",
                )
            },
        ),
        (
            _("Template"),
            {
                "fields": (
                    "template_body",
                    "template_file",
                    "template_name",
                    "template_version",
                    "builtin_key",
                    "fields_json",
                    "number_format",
                )
            },
        ),
    )

    @admin.display(description=_("Template"))
    def template_status(self, obj):
        if obj.template_body.strip():
            return _("Khusus (v%s)") % obj.template_version
        return _("Template Surat Umum (SOP)")

    @admin.action(description=_("Pasang ulang dari bawaan (template & isian)"))
    def reinstall_builtin(self, request, queryset):
        keys = set(
            queryset.exclude(builtin_key="").values_list("builtin_key", flat=True)
        )
        if not keys:
            self.message_user(
                request, _("Jenis terpilih bukan template bawaan."), messages.WARNING
            )
            return
        count = builtin.install(
            LetterCategory, LetterType, PersuratanSettings, only=keys
        )
        self.message_user(request, _("Template terpasang untuk %s jenis.") % count)

    def changelist_view(self, request, extra_context=None):
        if (
            request.method == "POST"
            and request.POST.get("pasang_bawaan")
            and self.has_add_permission(request)
        ):
            count = builtin.install(LetterCategory, LetterType, PersuratanSettings)
            self.message_user(request, _("%s jenis bawaan baru dipasang.") % count)
            return redirect(request.path)
        extra_context = {**(extra_context or {}), "builtin_total": len(builtin.TYPES)}
        return super().changelist_view(request, extra_context)


@admin.register(Letterhead)
class LetterheadAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "npwp", "has_header", "is_active")
    search_fields = ("code", "name", "npwp", "nib")
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "code",
                    "name",
                    "address",
                    "phone",
                    "email",
                    "website",
                    "is_active",
                )
            },
        ),
        (
            _("Legalitas & rekening"),
            {"fields": ("nib", "npwp", "bank_name", "account_name", "account_number")},
        ),
        (_("Gambar kop"), {"fields": ("header_image", "footer_image")}),
    )

    @admin.display(description=_("Gambar kop"), boolean=True)
    def has_header(self, obj):
        return bool(obj.header_image)


@admin.register(Official)
class OfficialAdmin(admin.ModelAdmin):
    form = OfficialAdminForm
    list_display = (
        "display_name",
        "email",
        "position",
        "unit",
        "can_approve",
        "is_document_control",
        "has_signature",
        "is_active",
    )
    list_filter = ("can_approve", "is_document_control", "is_active")
    search_fields = (
        "user__first_name",
        "user__last_name",
        "user__email",
        "position",
        "unit",
    )
    actions = ["send_activation"]
    fields = (
        "email",
        "full_name",
        "position",
        "unit",
        "can_approve",
        "is_document_control",
        "is_active",
        "signature",
    )

    @admin.display(description=_("Nama"))
    def display_name(self, obj):
        return obj.display_name

    @admin.display(description=_("Surel"))
    def email(self, obj):
        return obj.user.email

    @admin.display(description=_("TTD"), boolean=True)
    def has_signature(self, obj):
        from dokumen.models import SavedSignature

        return SavedSignature.objects.filter(user_id=obj.user_id).exists()

    def save_model(self, request, obj, form, change):
        with transaction.atomic():
            obj.user = form.save_user()
            super().save_model(request, obj, form, change)
            upload = form.cleaned_data.get("signature")
            if upload:
                try:
                    accounts.save_signature_upload(obj.user, upload)
                except ValidationError as error:
                    messages.error(request, " ".join(error.messages))

    @admin.action(description=_("Kirim tautan aktivasi (buat sandi) lewat surel"))
    def send_activation(self, request, queryset):
        sent = sum(
            1
            for o in queryset.select_related("user")
            if accounts.send_activation(o.user.email)
        )
        self.message_user(
            request,
            _("Tautan dikirim ke %s akun (akun yang sudah punya sandi dilewati).")
            % sent,
        )


class RouteStepForm(forms.ModelForm):
    class Meta:
        model = RouteStep
        fields = ("order", "user")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["user"] = UserChoiceField(
            queryset=access.approvers(), label=_("Pemeriksa")
        )


class RouteStepInline(admin.TabularInline):
    model = RouteStep
    form = RouteStepForm
    extra = 1


class ApprovalRouteForm(forms.ModelForm):
    class Meta:
        model = ApprovalRoute
        fields = ("name", "type_codes", "signer1", "signer2", "note", "is_active")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("signer1", "signer2"):
            self.fields[name] = UserChoiceField(
                queryset=access.approvers(),
                required=False,
                label=self.fields[name].label,
            )


@admin.register(ApprovalRoute)
class ApprovalRouteAdmin(admin.ModelAdmin):
    form = ApprovalRouteForm
    inlines = [RouteStepInline]
    list_display = (
        "name",
        "type_codes",
        "reviewer_list",
        "signer1",
        "signer2",
        "is_active",
    )
    search_fields = ("name", "type_codes")

    @admin.display(description=_("Pemeriksa"))
    def reviewer_list(self, obj):
        return " → ".join(
            render.person_name(s.user) for s in obj.steps.select_related("user")
        )

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        route = form.instance
        signers = {route.signer1_id, route.signer2_id} - {None}
        if route.steps.filter(user_id__in=signers).exists():
            messages.warning(
                request,
                _(
                    "Penanda tangan otomatis menjadi tahap akhir, tidak perlu ditambahkan sebagai pemeriksa."
                ),
            )


@admin.register(Letter)
class LetterAdmin(admin.ModelAdmin):
    list_display = (
        "open_link",
        "letter_number",
        "subject",
        "letter_type",
        "status",
        "creator",
        "created_at",
    )
    list_filter = ("status", "letter_type__category", "nature", "classification")
    search_fields = ("number", "letter_number", "subject", "addressee", "keywords")
    date_hierarchy = "created_at"

    @admin.display(description=_("Nomor agenda"), ordering="number")
    def open_link(self, obj):
        return format_html(
            '<a href="{}">{}</a>',
            reverse("persuratan-detail", args=[obj.number]),
            obj.number,
        )

    def get_queryset(self, request):
        return access.visible_letters(request.user).select_related(
            "letter_type", "creator"
        )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def change_view(self, request, object_id, form_url="", extra_context=None):
        letter = self.get_queryset(request).filter(pk=object_id).first()
        if letter is None:
            return redirect("admin:persuratan_letter_changelist")
        return redirect("persuratan-detail", letter.number)

    def add_view(self, request, form_url="", extra_context=None):
        return redirect("persuratan-new")


@admin.register(StaffSignup)
class StaffSignupAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "email",
        "position",
        "unit",
        "status",
        "created_at",
        "decided_by",
    )
    list_filter = ("status",)
    search_fields = ("name", "email")
    readonly_fields = (
        "email",
        "name",
        "position",
        "unit",
        "status",
        "created_at",
        "decided_at",
        "decided_by",
        "user",
    )
    fields = readonly_fields + ("note",)
    actions = ["approve", "reject"]

    def has_add_permission(self, request):
        return False

    @admin.action(description=_("Setujui pendaftaran terpilih"))
    def approve(self, request, queryset):
        done = 0
        for signup in queryset.filter(status=enums.SignupStatus.PENDING):
            try:
                accounts.approve_signup(signup, request.user)
            except ValidationError as error:
                self.message_user(
                    request,
                    f"{signup.email}: {' '.join(error.messages)}",
                    messages.ERROR,
                )
            else:
                done += 1
        self.message_user(request, _("%s akun diaktifkan.") % done)

    @admin.action(description=_("Tolak pendaftaran terpilih"))
    def reject(self, request, queryset):
        done = 0
        for signup in queryset.filter(status=enums.SignupStatus.PENDING):
            accounts.reject_signup(signup, request.user, signup.note)
            done += 1
        self.message_user(request, _("%s pendaftaran ditolak.") % done)
