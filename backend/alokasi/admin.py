"""Panel petugas alokasi lahan di /admin/.

Perubahan status permohonan, tagihan, dan alokasi hanya lewat tombol proses
(alokasi.services) supaya riwayat, status lahan, dan notifikasi tetap konsisten.
"""

from django import forms
from django.contrib import admin, messages
from django.contrib.gis.admin import GISModelAdmin
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Count, Exists, OuterRef
from django.http import HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from alokasi import documents, enums
from alokasi import investment_services as inv
from alokasi import services
from alokasi.admin_views import file_link, file_url
from alokasi.forms import OfficerNoteForm, ScoreForm
from alokasi.importers import PlotImportError, import_plots
from alokasi.investment_forms import (
    CompleteForm,
    ConsultationForm,
    OfferForm,
    OfficerMessageForm,
)
from alokasi.models import (
    Allocation,
    AllocationSettings,
    Applicant,
    Application,
    ApplicationDocument,
    ApplicationEvent,
    ContactMessage,
    DevelopmentReport,
    InfoPage,
    InvestmentEvent,
    InvestmentRequest,
    InvestmentSector,
    InvestmentZone,
    Invoice,
    IssuedDocument,
    LandPlot,
    RequirementDocType,
    ServiceCatalog,
    UwtRegion,
    UwtTariff,
    VerificationCriterion,
    VerificationScore,
)
from alokasi.monitoring import idle_queryset, overdue_report_allocations
from file_operations.private_files import PrivateFileField
from utils.admin_links import current_request

S = enums.ApplicationStatus


# --------------------------------------------------------------------------
# Utilitas
# --------------------------------------------------------------------------


class _FileLink:
    def __init__(self, url, name):
        self.url = url
        self.name = name

    def __str__(self):
        return self.name


class PrivateClearableFileInput(forms.ClearableFileInput):
    """Tautan berkas lewat unduhan petugas, bukan /media/ (berkas privat)."""

    def __init__(self, kind, attrs=None):
        super().__init__(attrs)
        self.kind = kind

    def format_value(self, value):
        if value and getattr(value, "instance", None) is not None and value.instance.pk:
            return _FileLink(
                file_url(self.kind, value.instance), value.name.rsplit("/", 1)[-1]
            )
        return None


class PrivateFileAdminMixin:
    file_kind = ""
    # Jenis berkas per nama kolom bila model punya lebih dari satu berkas.
    file_kinds: dict = {}

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        kind = self.file_kinds.get(db_field.name, self.file_kind)
        if isinstance(db_field, PrivateFileField) and kind:
            kwargs["widget"] = PrivateClearableFileInput(kind)
        return super().formfield_for_dbfield(db_field, request, **kwargs)


class ReadOnlyInline(admin.TabularInline):
    extra = 0
    max_num = 0
    can_delete = False
    show_change_link = False

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


def _status_badge(status, label):
    colors = {
        S.DRAFT: "#777",
        S.SUBMITTED: "#1f6feb",
        S.VERIFYING: "#8250df",
        S.REVISION: "#bf8700",
        S.APPROVED: "#0a7ea4",
        S.PAID: "#1a7f37",
        S.ISSUED: "#1a7f37",
        S.REJECTED: "#cf222e",
        S.CANCELLED: "#777",
    }
    return format_html(
        '<span style="color:#fff;background:{};padding:2px 6px;border-radius:3px;white-space:nowrap">{}</span>',
        colors.get(status, "#777"),
        label,
    )


def _process_page(
    request,
    admin_obj,
    obj,
    *,
    title,
    intro,
    form,
    submit_label,
    danger=False,
    multipart=False,
):
    context = {
        **admin_obj.admin_site.each_context(request),
        "opts": admin_obj.model._meta,
        "original": obj,
        "title": title,
        "intro": intro,
        "form": form,
        "submit_label": submit_label,
        "danger": danger,
        "multipart": multipart,
        "back_url": reverse(
            f"admin:alokasi_{admin_obj.model._meta.model_name}_change", args=[obj.pk]
        ),
    }
    return TemplateResponse(request, "admin/alokasi/process_form.html", context)


def _run(request, func, success_message):
    try:
        func()
    except ValidationError as error:
        for message in error.messages:
            messages.error(request, message)
        return False
    messages.success(request, success_message)
    return True


# --------------------------------------------------------------------------
# Pengaturan & data master
# --------------------------------------------------------------------------


@admin.register(AllocationSettings)
class AllocationSettingsAdmin(admin.ModelAdmin):
    fieldsets = (
        (
            _("Otoritas & penandatangan"),
            {
                "fields": (
                    "authority_name",
                    "authority_short_name",
                    "city",
                    "signatory_name",
                    "signatory_title",
                )
            },
        ),
        (
            _("Tarif & tagihan"),
            {
                "fields": (
                    "allocation_admin_fee",
                    "transfer_admin_fee",
                    "transfer_fee_per_m2",
                    "extension_admin_fee",
                    "service_admin_fee",
                    "invoice_due_days",
                    "payment_instructions",
                )
            },
        ),
        (
            _("Ketentuan alokasi"),
            {
                "fields": (
                    "default_term_years",
                    "passing_score",
                    "idle_years",
                    "report_interval_months",
                    "max_open_allocations_per_applicant",
                )
            },
        ),
        (
            _("Portal & Kontak Kami"),
            {
                "fields": (
                    "contact_info",
                    "office_hours",
                    "contact_email",
                    "contact_whatsapp",
                    "social_links",
                    "publish_open_winners",
                )
            },
        ),
        (
            _("Simulasi biaya UWT"),
            {"fields": ("uwt_penalty_percent", "uwt_penalty_max_months")},
        ),
        (
            _("Portal investasi"),
            {"fields": ("investment_intro", "investment_contact")},
        ),
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        obj = AllocationSettings.load()
        return HttpResponseRedirect(
            reverse("admin:alokasi_allocationsettings_change", args=[obj.pk])
        )


@admin.register(LandPlot)
class LandPlotAdmin(PrivateFileAdminMixin, GISModelAdmin):
    file_kind = "lahan"
    list_display = (
        "code",
        "name",
        "allocation_type",
        "status",
        "area_m2",
        "district",
        "village",
        "sector",
        "offer_lease",
        "has_map",
        "is_published",
    )
    list_filter = (
        "status",
        "allocation_type",
        "is_published",
        "sector",
        "zone",
        "offer_lease",
        "offer_allocation",
        "is_featured",
        "district",
    )
    search_fields = ("code", "name", "village", "district", "intended_use")
    list_editable = ("is_published",)
    list_select_related = ("sector",)
    readonly_fields = ("uwt_preview", "lease_preview")
    actions = (
        "publish",
        "unpublish",
        "close_plots",
        "reopen_plots",
        "feature_plots",
        "end_lease",
    )
    change_list_template = "admin/alokasi/landplot/change_list.html"
    fieldsets = (
        (
            None,
            {"fields": ("code", "name", "allocation_type", "status", "is_published")},
        ),
        (_("Lokasi"), {"fields": ("district", "village", "address", "geometry")}),
        (
            _("Data teknis"),
            {
                "fields": (
                    "area_m2",
                    "zoning",
                    "intended_use",
                    "has_technical_documents",
                    "land_preparation_done",
                    "infrastructure",
                    "description",
                    "photo",
                )
            },
        ),
        (_("Tarif"), {"fields": ("uwt_rate_per_m2_year", "term_years", "uwt_preview")}),
        (
            _("Profil investasi"),
            {
                "fields": (
                    "sector",
                    "zone",
                    "is_featured",
                    "offer_allocation",
                    "offer_lease",
                    "lease_rate_per_m2_year",
                    "lease_min_years",
                    "lease_max_years",
                    "lease_preview",
                    "highlights",
                    "incentives",
                    ("has_road_access", "has_power", "has_water", "has_telecom"),
                    (
                        "distance_port_km",
                        "distance_airport_km",
                        "distance_road_km",
                        "distance_city_km",
                    ),
                )
            },
        ),
    )

    @admin.display(description=_("Perkiraan sewa"))
    def lease_preview(self, obj):
        if not obj.pk or not obj.offer_lease or obj.lease_rate_per_m2_year is None:
            return "–"
        from alokasi.templatetags.alokasi_tags import rupiah

        return _("%(total)s untuk %(years)d tahun (%(year)s per tahun)") % {
            "total": rupiah(obj.lease_estimate),
            "years": obj.lease_term_years,
            "year": rupiah(obj.lease_total(1)),
        }

    @admin.display(boolean=True, description=_("Peta"))
    def has_map(self, obj):
        return obj.geometry is not None

    @admin.display(description=_("Perkiraan UWT total"))
    def uwt_preview(self, obj):
        if not obj.pk:
            return "–"
        from alokasi.templatetags.alokasi_tags import rupiah

        return f"{rupiah(obj.uwt_total)} ({obj.effective_term_years} tahun)"

    def get_readonly_fields(self, request, obj=None):
        fields = list(super().get_readonly_fields(request, obj))
        if obj and obj.status in enums.BOUND_PLOT_STATUSES:
            # Status dikelola alur permohonan; ukuran & tarif dikunci agar tagihan konsisten.
            fields += ["status", "area_m2", "uwt_rate_per_m2_year", "term_years"]
        if obj and obj.status == enums.PlotStatus.LEASED:
            fields += ["offer_lease", "lease_rate_per_m2_year"]
        return fields

    def save_model(self, request, obj, form, change):
        if obj.allocation_type == enums.AllocationType.OPEN and not (
            obj.has_technical_documents and obj.land_preparation_done
        ):
            messages.warning(
                request,
                _(
                    "Alokasi tanah terbuka mensyaratkan dokumen teknis tersedia dan "
                    "pematangan lahan selesai. Periksa kembali isian lahan ini."
                ),
            )
        super().save_model(request, obj, form, change)

    @admin.action(description=_("Tampilkan di portal"), permissions=["change"])
    def publish(self, request, queryset):
        queryset.update(is_published=True)

    @admin.action(description=_("Sembunyikan dari portal"), permissions=["change"])
    def unpublish(self, request, queryset):
        queryset.update(is_published=False)

    @admin.action(
        description=_("Tutup lahan (tidak menerima permohonan)"), permissions=["change"]
    )
    def close_plots(self, request, queryset):
        updated = queryset.filter(status=enums.PlotStatus.AVAILABLE).update(
            status=enums.PlotStatus.CLOSED
        )
        self.message_user(request, _("%d lahan ditutup.") % updated)

    @admin.action(
        description=_("Buka kembali lahan yang ditutup"), permissions=["change"]
    )
    def reopen_plots(self, request, queryset):
        updated = queryset.filter(status=enums.PlotStatus.CLOSED).update(
            status=enums.PlotStatus.AVAILABLE
        )
        self.message_user(request, _("%d lahan dibuka kembali.") % updated)

    @admin.action(
        description=_("Tandai sebagai lahan unggulan portal investasi"),
        permissions=["change"],
    )
    def feature_plots(self, request, queryset):
        updated = queryset.update(is_featured=True)
        self.message_user(request, _("%d lahan ditandai unggulan.") % updated)

    @admin.action(
        description=_("Akhiri sewa (lahan kembali tersedia)"), permissions=["change"]
    )
    def end_lease(self, request, queryset):
        from dokumen.services import end_land_uses_for_plots

        leased = list(
            queryset.filter(status=enums.PlotStatus.LEASED).values_list("pk", flat=True)
        )
        updated = LandPlot.objects.filter(pk__in=leased).update(
            status=enums.PlotStatus.AVAILABLE
        )
        end_land_uses_for_plots(leased, actor=request.user)
        self.message_user(request, _("%d lahan sewa dikembalikan.") % updated)

    def get_urls(self):
        return [
            path(
                "impor/",
                self.admin_site.admin_view(self.import_view),
                name="alokasi_landplot_import",
            ),
        ] + super().get_urls()

    def import_view(self, request):
        # Impor memperbarui data yang sudah ada (dicocokkan dengan kode), jadi
        # perlu izin ubah selain izin tambah.
        if not (
            self.has_add_permission(request) and self.has_change_permission(request)
        ):
            raise PermissionDenied
        form = PlotImportForm(request.POST or None, request.FILES or None)
        if request.method == "POST" and form.is_valid():
            try:
                with transaction.atomic():
                    upload = form.cleaned_data["file"]
                    created, updated = import_plots(
                        upload.read(),
                        filename=upload.name,
                        defaults={
                            "allocation_type": form.cleaned_data["allocation_type"],
                            "is_published": form.cleaned_data["is_published"],
                        },
                    )
            except PlotImportError as error:
                form.add_error("file", str(error))
            else:
                messages.success(
                    request,
                    _("Impor selesai: %(c)d lahan baru, %(u)d diperbarui.")
                    % {"c": created, "u": updated},
                )
                return HttpResponseRedirect(
                    reverse("admin:alokasi_landplot_changelist")
                )
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "title": _("Impor lahan dari GeoJSON atau KML/KMZ"),
            "form": form,
        }
        return TemplateResponse(request, "admin/alokasi/landplot/import.html", context)


class PlotImportForm(forms.Form):
    file = forms.FileField(
        label=_("Berkas GeoJSON atau KML/KMZ"),
        help_text=_(
            "GeoJSON FeatureCollection atau KML/KMZ dari Google Earth, berisi Polygon/MultiPolygon "
            "(WGS84). Pada KML/KMZ, nama placemark dipakai sebagai kode bila tidak ada atribut "
            "kode. Properti yang dikenali: kode/code, "
            "nama/name, luas_m2/area_m2 (dihitung dari geometri bila kosong), kecamatan, kelurahan, "
            "alamat, peruntukan, arahan, tarif_uwt, jangka_tahun, jenis_alokasi."
        ),
    )
    allocation_type = forms.ChoiceField(
        label=_("Jenis alokasi bawaan"), choices=enums.AllocationType.choices
    )
    is_published = forms.BooleanField(
        label=_("Langsung tampil di portal"), required=False
    )


@admin.register(InfoPage)
class InfoPageAdmin(PrivateFileAdminMixin, admin.ModelAdmin):
    file_kind = "informasi"
    file_kinds = {"image": "informasi_gambar"}
    list_display = (
        "title",
        "category",
        "service",
        "published_at",
        "view_count",
        "is_pinned",
        "order",
        "is_published",
    )
    list_filter = ("category", "is_pinned", "is_published", "service")
    list_editable = ("order", "is_published")
    readonly_fields = ("view_count",)
    search_fields = ("title", "summary", "body")
    date_hierarchy = "published_at"

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        if db_field.name == "video_url":
            kwargs["assume_scheme"] = "https"
        return super().formfield_for_dbfield(db_field, request, **kwargs)

    fields = (
        "category",
        "title",
        "slug",
        "summary",
        "body",
        "video_url",
        "attachment",
        "image",
        "service",
        "is_pinned",
        "order",
        "published_at",
        "is_published",
        "view_count",
    )


@admin.register(ServiceCatalog)
class ServiceCatalogAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "category",
        "service_type",
        "duration_note",
        "order",
        "is_active",
    )
    list_filter = ("category", "service_type", "is_active")
    list_editable = ("order", "is_active")
    search_fields = ("name", "summary", "description")
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "name",
                    "slug",
                    "category",
                    "service_type",
                    "allocation_type",
                    "order",
                    "is_active",
                )
            },
        ),
        (_("Isian portal"), {"fields": ("summary", "description", "flow")}),
        (
            _("Ketentuan"),
            {
                "fields": (
                    "duration_note",
                    "tariff_note",
                    "issued_note",
                    "legal_basis",
                ),
                "description": _(
                    "Kolom ini tampil sebagai bagian halaman detail layanan di portal."
                ),
            },
        ),
    )
    prepopulated_fields = {"slug": ("name",)}


@admin.register(RequirementDocType)
class RequirementDocTypeAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "service_type",
        "allocation_type",
        "is_required",
        "order",
        "is_active",
    )
    list_filter = ("service_type", "allocation_type", "is_required", "is_active")
    list_editable = ("order", "is_required", "is_active")
    search_fields = ("name",)


@admin.register(VerificationCriterion)
class VerificationCriterionAdmin(admin.ModelAdmin):
    list_display = ("name", "weight", "order", "is_active")
    list_editable = ("weight", "order", "is_active")
    list_filter = ("is_active",)

    def changelist_view(self, request, extra_context=None):
        total = sum(
            c.weight for c in VerificationCriterion.objects.filter(is_active=True)
        )
        if total and total != 100:
            messages.info(
                request,
                _(
                    "Total bobot kriteria aktif %s%%. Nilai akhir dinormalisasi terhadap total bobot."
                )
                % total,
            )
        return super().changelist_view(request, extra_context)


@admin.register(Applicant)
class ApplicantAdmin(admin.ModelAdmin):
    list_select_related = ("user",)
    list_display = (
        "name",
        "applicant_type",
        "email_display",
        "phone",
        "nib",
        "is_investor",
        "account_active",
        "created_at",
    )
    list_filter = ("is_investor", "applicant_type", "capital_origin", "user__is_active")
    search_fields = ("name", "nib", "npwp", "pic_name", "user__email", "phone")
    readonly_fields = (
        "user",
        "email_display",
        "account_active",
        "investment_requests_link",
        "created_at",
        "modified_at",
    )
    actions = ("activate_accounts", "deactivate_accounts")
    filter_horizontal = ("interest_sectors",)
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "user",
                    "email_display",
                    "account_active",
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
                )
            },
        ),
        (
            _("Profil investor"),
            {
                "fields": (
                    "is_investor",
                    "interest_sectors",
                    "capital_origin",
                    "origin_country",
                    "website",
                    "investment_requests_link",
                )
            },
        ),
        (None, {"fields": ("created_at", "modified_at")}),
    )

    def has_add_permission(self, request):
        return False  # Pemohon mendaftar sendiri di portal.

    def has_delete_permission(self, request, obj=None):
        return False

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        if db_field.name == "nik":
            kwargs["widget"] = forms.TextInput(attrs={"maxlength": 16})
        return super().formfield_for_dbfield(db_field, request, **kwargs)

    @admin.display(description=_("Surel"), ordering="user__email")
    def email_display(self, obj):
        return obj.user.email

    @admin.display(
        boolean=True, description=_("Akun aktif"), ordering="user__is_active"
    )
    def account_active(self, obj):
        return obj.user.is_active

    @admin.display(description=_("Permintaan investasi"))
    def investment_requests_link(self, obj):
        if obj.pk is None:
            return "-"
        count = obj.investment_requests.count()
        if not count:
            return _("Belum ada")
        label = _("%d permintaan") % count
        if not self._can_view_investments(obj):
            return label
        return format_html(
            '<a href="{}?applicant__id__exact={}">{}</a>',
            reverse("admin:alokasi_investmentrequest_changelist"),
            obj.pk,
            label,
        )

    def _can_view_investments(self, obj):
        request = current_request.get()
        return request is not None and request.user.has_perm(
            "alokasi.view_investmentrequest"
        )

    @admin.action(description=_("Aktifkan akun"), permissions=["change"])
    def activate_accounts(self, request, queryset):
        from django.contrib.auth import get_user_model

        n = get_user_model().objects.filter(pemohon__in=queryset).update(is_active=True)
        queryset.update(email_activation_closed=True)
        self.message_user(request, _("%d akun diaktifkan.") % n)

    @admin.action(description=_("Nonaktifkan akun"), permissions=["change"])
    def deactivate_accounts(self, request, queryset):
        from django.contrib.auth import get_user_model

        n = (
            get_user_model()
            .objects.filter(pemohon__in=queryset)
            .update(is_active=False)
        )
        # Pemohon tidak boleh mengaktifkan ulang akunnya lewat kirim ulang
        # aktivasi; hanya petugas yang bisa (aksi "Aktifkan akun").
        queryset.update(email_activation_closed=True)
        self.message_user(request, _("%d akun dinonaktifkan.") % n)


# --------------------------------------------------------------------------
# Permohonan
# --------------------------------------------------------------------------


class ApplicationDocumentInline(ReadOnlyInline):
    model = ApplicationDocument
    fields = ("doc_type", "download", "created_at")
    readonly_fields = fields
    verbose_name_plural = _("Dokumen persyaratan")

    @admin.display(description=_("Berkas"))
    def download(self, obj):
        return file_link("dokumen", obj, obj.original_name)


class ScoreInline(ReadOnlyInline):
    model = VerificationScore
    fields = ("criterion", "verifier", "score", "note", "modified_at")
    readonly_fields = fields
    verbose_name_plural = _("Nilai verifikasi teknis")


class InvoiceInline(ReadOnlyInline):
    model = Invoice
    fields = ("invoice_link", "kind", "amount", "due_date", "status", "proof")
    readonly_fields = fields
    verbose_name_plural = _("Tagihan")

    @admin.display(description=_("Nomor"))
    def invoice_link(self, obj):
        return format_html(
            '<a href="{}">{}</a>',
            reverse("admin:alokasi_invoice_change", args=[obj.pk]),
            obj.number,
        )

    @admin.display(description=_("Bukti bayar"))
    def proof(self, obj):
        return file_link("bukti", obj)


class IssuedDocumentInline(ReadOnlyInline):
    model = IssuedDocument
    fields = ("kind", "number", "holder_name", "issued_at", "replaced_at", "download")
    readonly_fields = fields
    verbose_name_plural = _("Dokumen terbit")

    @admin.display(description=_("PDF"))
    def download(self, obj):
        return file_link("terbit", obj, _("Unduh"))


class EventInline(ReadOnlyInline):
    model = ApplicationEvent
    fields = ("created_at", "status", "actor", "note")
    readonly_fields = fields
    verbose_name_plural = _("Riwayat")


class ScoredFilter(admin.SimpleListFilter):
    title = _("penilaian saya")
    parameter_name = "nilai_saya"

    def lookups(self, request, model_admin):
        return (("belum", _("Belum saya nilai")), ("sudah", _("Sudah saya nilai")))

    def queryset(self, request, queryset):
        mine = VerificationScore.objects.filter(
            application=OuterRef("pk"), verifier=request.user
        )
        if self.value() == "belum":
            return queryset.filter(status=S.VERIFYING).exclude(Exists(mine))
        if self.value() == "sudah":
            return queryset.filter(Exists(mine))
        return queryset


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = (
        "number",
        "service_type",
        "applicant",
        "plot",
        "status_badge",
        "submitted_at",
        "score",
    )
    list_filter = ("status", "service_type", "plot__allocation_type", ScoredFilter)
    search_fields = (
        "number",
        "applicant__name",
        "plot__code",
        "plot__name",
        "recipient__name",
    )
    date_hierarchy = "created_at"
    list_select_related = ("applicant", "plot")
    inlines = (
        ApplicationDocumentInline,
        ScoreInline,
        InvoiceInline,
        IssuedDocumentInline,
        EventInline,
    )
    change_form_template = "admin/alokasi/application/change_form.html"
    change_list_template = "admin/alokasi/application/change_list.html"
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "number",
                    "service_type",
                    "status",
                    "applicant",
                    "submitted_at",
                    "officer_note",
                )
            },
        ),
        (
            _("Alokasi tanah"),
            {
                "fields": (
                    "plot",
                    "activity",
                    "investment_value",
                    "workforce",
                    "development_months",
                    "description",
                )
            },
        ),
        (
            _("Peralihan hak dan layanan atas alokasi"),
            {
                "fields": (
                    "source_allocation",
                    "recipient",
                    "transfer_reason",
                    "recipient_accepted_at",
                )
            },
        ),
        (_("Keputusan"), {"fields": ("score", "decided_at", "decided_by")}),
    )

    def get_readonly_fields(self, request, obj=None):
        return [f for fieldset in self.fieldsets for f in fieldset[1]["fields"]]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description=_("Status"), ordering="status")
    def status_badge(self, obj):
        return _status_badge(obj.status, obj.get_status_display())

    def changelist_view(self, request, extra_context=None):
        counts = dict(Application.objects.values_list("status").annotate(n=Count("pk")))
        extra_context = {
            **(extra_context or {}),
            "status_counts": [
                (value, label, counts.get(value, 0)) for value, label in S.choices
            ],
        }
        return super().changelist_view(request, extra_context)

    def change_view(self, request, object_id, form_url="", extra_context=None):
        obj = self.get_object(request, object_id)
        extra = {}
        if obj is not None:
            user = request.user
            can_decide = user.has_perm("alokasi.decide_application")
            can_verify = user.has_perm("alokasi.verify_application")
            criteria = list(VerificationCriterion.objects.filter(is_active=True))
            scores = list(obj.scores.select_related("verifier"))
            verifiers = sorted({s.verifier for s in scores}, key=lambda u: u.pk)
            extra = {
                "can_start": can_decide and obj.status == S.SUBMITTED,
                "can_revise": can_decide and obj.status in (S.SUBMITTED, S.VERIFYING),
                "can_approve": can_decide and obj.status == S.VERIFYING,
                "can_reject": can_decide
                and obj.status in (S.SUBMITTED, S.VERIFYING, S.REVISION),
                "can_score": can_verify
                and obj.status == S.VERIFYING
                and obj.is_allocation,
                "missing_docs": obj.missing_required_documents(),
                "computed_score": obj.compute_score() if obj.is_allocation else None,
                "passing_score": AllocationSettings.load().passing_score,
                "criteria_count": len(criteria),
                "verifier_progress": [
                    (v, sum(1 for s in scores if s.verifier_id == v.pk))
                    for v in verifiers
                ],
            }
        return super().change_view(
            request, object_id, form_url, {**(extra_context or {}), **extra}
        )

    def get_urls(self):
        view = self.admin_site.admin_view
        return [
            path(
                "<int:pk>/proses/<str:action>/",
                view(self.process_view),
                name="alokasi_application_process",
            ),
            path(
                "<int:pk>/nilai/",
                view(self.score_view),
                name="alokasi_application_score",
            ),
        ] + super().get_urls()

    PROCESS_ACTIONS = {
        "verifikasi": (_("Mulai verifikasi teknis"), False, False),
        "perbaikan": (_("Minta perbaikan kepada pemohon"), True, False),
        "setujui": (_("Setujui permohonan dan terbitkan tagihan"), False, False),
        "tolak": (_("Tolak permohonan"), True, True),
    }

    def process_view(self, request, pk, action):
        if action not in self.PROCESS_ACTIONS:
            raise PermissionDenied
        if not request.user.has_perm("alokasi.decide_application"):
            raise PermissionDenied
        application = get_object_or_404(Application, pk=pk)
        title, note_required, danger = self.PROCESS_ACTIONS[action]
        form = OfficerNoteForm(request.POST or None, required=note_required)
        back = reverse("admin:alokasi_application_change", args=[pk])
        if request.method == "POST" and form.is_valid():
            note = form.cleaned_data["note"]
            user = request.user
            funcs = {
                "verifikasi": lambda: services.start_verification(application, user),
                "perbaikan": lambda: services.request_revision(application, user, note),
                "setujui": lambda: services.approve(application, user, note),
                "tolak": lambda: services.reject(application, user, note),
            }
            _run(
                request,
                funcs[action],
                _("Permohonan %(n)s: %(t)s berhasil.")
                % {"n": application.number, "t": title},
            )
            return HttpResponseRedirect(back)
        intro = {
            "verifikasi": _(
                "Permohonan diteruskan ke Tim Verifikasi Teknis untuk dinilai."
            ),
            "perbaikan": _(
                "Pemohon diberi tahu lewat surel dan dapat memperbaiki data serta dokumen."
            ),
            "setujui": _(
                "Tagihan UWT dan biaya administrasi dibuat otomatis. Setelah semua tagihan lunas, "
                "dokumen keputusan (KPT dan PPT, izin peralihan hak, atau surat layanan) "
                "terbit otomatis."
            ),
            "tolak": _(
                "Permohonan ditolak dan lahan kembali tersedia. Alasan dikirim ke pemohon."
            ),
        }[action]
        return _process_page(
            request,
            self,
            application,
            title=title,
            intro=intro,
            form=form,
            submit_label=title,
            danger=danger,
        )

    def score_view(self, request, pk):
        if not request.user.has_perm("alokasi.verify_application"):
            raise PermissionDenied
        application = get_object_or_404(Application, pk=pk)
        back = reverse("admin:alokasi_application_change", args=[pk])
        if application.status != S.VERIFYING:
            messages.error(
                request, _("Penilaian hanya untuk permohonan dalam verifikasi teknis.")
            )
            return HttpResponseRedirect(back)
        form = ScoreForm(
            request.POST or None, application=application, verifier=request.user
        )
        if not form.criteria:
            messages.error(
                request,
                _(
                    "Belum ada kriteria verifikasi aktif. Tambahkan di menu Kriteria verifikasi teknis."
                ),
            )
            return HttpResponseRedirect(back)
        if request.method == "POST" and form.is_valid():
            with transaction.atomic():
                for criterion in form.criteria:
                    VerificationScore.objects.update_or_create(
                        application=application,
                        criterion=criterion,
                        verifier=request.user,
                        defaults={
                            "score": form.cleaned_data[f"score_{criterion.pk}"],
                            "note": form.cleaned_data[f"note_{criterion.pk}"],
                        },
                    )
                services.refresh_score(application)
            messages.success(request, _("Nilai verifikasi disimpan."))
            return HttpResponseRedirect(back)
        context = {
            **self.admin_site.each_context(request),
            "opts": self.model._meta,
            "original": application,
            "title": _("Penilaian verifikasi teknis %s") % application.number,
            "form": form,
            "back_url": back,
            "documents": application.documents.select_related("doc_type"),
        }
        return TemplateResponse(
            request, "admin/alokasi/application/score_form.html", context
        )


# --------------------------------------------------------------------------
# Tagihan
# --------------------------------------------------------------------------


@admin.register(Invoice)
class InvoiceAdmin(ReadOnlyAdmin):
    list_display = (
        "number",
        "application",
        "applicant_name",
        "kind",
        "amount",
        "due_date",
        "status",
        "overdue",
    )
    list_filter = ("status", "kind")
    search_fields = ("number", "application__number", "application__applicant__name")
    list_select_related = ("application", "application__applicant")
    date_hierarchy = "due_date"
    change_form_template = "admin/alokasi/invoice/change_form.html"
    actions = ("verify_selected",)
    fields = (
        "number",
        "application",
        "kind",
        "description",
        "amount",
        "due_date",
        "status",
        "proof",
        "proof_uploaded_at",
        "paid_at",
        "verified_by",
        "note",
    )
    readonly_fields = fields

    @admin.display(description=_("Pemohon"), ordering="application__applicant__name")
    def applicant_name(self, obj):
        return obj.application.applicant.name

    @admin.display(boolean=True, description=_("Lewat jatuh tempo"))
    def overdue(self, obj):
        return obj.is_overdue

    @admin.display(description=_("Bukti bayar"))
    def proof(self, obj):
        return file_link("bukti", obj)

    def has_verify_payment_permission(self, request):
        return request.user.has_perm("alokasi.verify_payment")

    @admin.action(
        description=_("Verifikasi lunas (bukti bayar sudah diunggah)"),
        permissions=["verify_payment"],
    )
    def verify_selected(self, request, queryset):
        done = 0
        for invoice in queryset.filter(status=enums.InvoiceStatus.PROOF_UPLOADED):
            if _run(
                request,
                lambda inv=invoice: services.verify_payment(inv, request.user),
                _("%s lunas.") % invoice.number,
            ):
                done += 1
        if not done:
            self.message_user(
                request,
                _("Tidak ada tagihan dengan bukti bayar yang menunggu verifikasi."),
                messages.WARNING,
            )

    def change_view(self, request, object_id, form_url="", extra_context=None):
        obj = self.get_object(request, object_id)
        extra = {}
        if obj is not None:
            can = request.user.has_perm("alokasi.verify_payment")
            extra = {
                "can_verify": can
                and obj.status
                in (enums.InvoiceStatus.UNPAID, enums.InvoiceStatus.PROOF_UPLOADED),
                "can_reject": can and obj.status == enums.InvoiceStatus.PROOF_UPLOADED,
            }
        return super().change_view(
            request, object_id, form_url, {**(extra_context or {}), **extra}
        )

    def get_urls(self):
        view = self.admin_site.admin_view
        return [
            path(
                "<int:pk>/verifikasi/",
                view(self.verify_view),
                name="alokasi_invoice_verify",
            ),
            path(
                "<int:pk>/tolak-bukti/",
                view(self.reject_view),
                name="alokasi_invoice_reject",
            ),
            path("<int:pk>/pdf/", view(self.pdf_view), name="alokasi_invoice_pdf"),
        ] + super().get_urls()

    def verify_view(self, request, pk):
        if not request.user.has_perm("alokasi.verify_payment"):
            raise PermissionDenied
        invoice = get_object_or_404(Invoice, pk=pk)
        # Tanpa bukti bayar dari pemohon, dasar pelunasan wajib dicatat.
        form = OfficerNoteForm(
            request.POST or None,
            required=invoice.status == enums.InvoiceStatus.UNPAID,
        )
        if request.method == "POST" and form.is_valid():
            _run(
                request,
                lambda: services.verify_payment(
                    invoice, request.user, form.cleaned_data["note"]
                ),
                _("Tagihan %s dinyatakan lunas.") % invoice.number,
            )
            return HttpResponseRedirect(
                reverse("admin:alokasi_invoice_change", args=[pk])
            )
        intro = _(
            "Pastikan dana %(amount)s sudah diterima di rekening resmi. Bila semua tagihan permohonan "
            "%(app)s lunas, dokumen terbit otomatis."
        ) % {
            "amount": f"Rp{invoice.amount:,.0f}".replace(",", "."),
            "app": invoice.application.number,
        }
        return _process_page(
            request,
            self,
            invoice,
            title=_("Verifikasi pembayaran"),
            intro=intro,
            form=form,
            submit_label=_("Nyatakan lunas"),
        )

    def reject_view(self, request, pk):
        if not request.user.has_perm("alokasi.verify_payment"):
            raise PermissionDenied
        invoice = get_object_or_404(Invoice, pk=pk)
        form = OfficerNoteForm(request.POST or None, required=True)
        if request.method == "POST" and form.is_valid():
            _run(
                request,
                lambda: services.reject_payment(
                    invoice, request.user, form.cleaned_data["note"]
                ),
                _("Bukti bayar %s ditolak.") % invoice.number,
            )
            return HttpResponseRedirect(
                reverse("admin:alokasi_invoice_change", args=[pk])
            )
        return _process_page(
            request,
            self,
            invoice,
            title=_("Tolak bukti bayar"),
            intro=_("Pemohon diminta mengunggah ulang bukti bayar."),
            form=form,
            submit_label=_("Tolak bukti bayar"),
            danger=True,
        )

    def pdf_view(self, request, pk):
        if not self.has_view_permission(request):
            raise PermissionDenied
        invoice = get_object_or_404(Invoice, pk=pk)
        response = HttpResponse(
            documents.invoice_pdf(invoice), content_type="application/pdf"
        )
        response["Content-Disposition"] = (
            f'attachment; filename="tagihan-{invoice.number}.pdf"'
        )
        return response


# --------------------------------------------------------------------------
# Alokasi & pemantauan
# --------------------------------------------------------------------------


class IdleFilter(admin.SimpleListFilter):
    title = _("lahan tidur")
    parameter_name = "lahan_tidur"

    def lookups(self, request, model_admin):
        return (("ya", _("Lahan tidur")), ("tidak", _("Bukan lahan tidur")))

    def queryset(self, request, queryset):
        if self.value() == "ya":
            return idle_queryset(queryset)
        if self.value() == "tidak":
            return queryset.exclude(pk__in=idle_queryset().values("pk"))
        return queryset


class ReportOverdueFilter(admin.SimpleListFilter):
    title = _("kepatuhan lapor")
    parameter_name = "lapor"

    def lookups(self, request, model_admin):
        return (("terlambat", _("Laporan terlambat")),)

    def queryset(self, request, queryset):
        if self.value() == "terlambat":
            return queryset.filter(pk__in=[a.pk for a in overdue_report_allocations()])
        return queryset


class DevelopmentReportInline(ReadOnlyInline):
    model = DevelopmentReport
    fields = (
        "report_date",
        "stage",
        "progress_percent",
        "realized_investment",
        "workforce",
        "description",
        "download",
    )
    readonly_fields = fields
    verbose_name_plural = _("Progres pembangunan")

    @admin.display(description=_("Lampiran"))
    def download(self, obj):
        return file_link("progres", obj)


class AllocationIssuedInline(IssuedDocumentInline):
    fk_name = "allocation"


@admin.register(Allocation)
class AllocationAdmin(ReadOnlyAdmin):
    list_display = (
        "kpt_number",
        "holder",
        "plot",
        "area_m2",
        "issued_date",
        "end_date",
        "status",
        "is_blocked",
        "idle",
        "progress",
        "last_report",
    )
    list_filter = (
        "status",
        "is_blocked",
        IdleFilter,
        ReportOverdueFilter,
        "plot__allocation_type",
    )
    search_fields = (
        "kpt_number",
        "ppt_number",
        "holder__name",
        "plot__code",
        "plot__name",
    )
    list_select_related = ("holder", "plot")
    date_hierarchy = "issued_date"
    inlines = (AllocationIssuedInline, DevelopmentReportInline)
    change_form_template = "admin/alokasi/allocation/change_form.html"
    fields = (
        "kpt_number",
        "ppt_number",
        "application",
        "holder",
        "plot",
        "area_m2",
        "activity",
        "issued_date",
        "start_date",
        "end_date",
        "idle_deadline",
        "status",
        "revoked_at",
        "revoke_reason",
        "is_blocked",
        "blocked_at",
        "block_reason",
        "permit_documents",
    )
    readonly_fields = fields

    @admin.display(description=_("Dokumen perizinan"))
    def permit_documents(self, obj):
        from dokumen.models import LandUse

        land_use = LandUse.objects.filter(allocation=obj).first()
        if land_use is None:
            return "–"
        progress = land_use.progress()
        label = _("%(number)s · %(done)s/%(required)s dokumen wajib lengkap") % {
            "number": land_use.number,
            "done": progress["done"],
            "required": progress["required"],
        }
        from utils.admin_links import current_request

        request = current_request.get()
        if request is not None and request.user.has_perm("dokumen.view_landuse"):
            return format_html(
                '<a href="{}">{}</a>',
                reverse("admin:dokumen_landuse_change", args=[land_use.pk]),
                label,
            )
        return label

    @admin.display(boolean=True, description=_("Lahan tidur"))
    def idle(self, obj):
        return obj.is_idle

    @admin.display(description=_("Progres"))
    def progress(self, obj):
        return f"{obj.latest_progress}%"

    @admin.display(description=_("Laporan terakhir"))
    def last_report(self, obj):
        return obj.last_report_date or "–"

    @admin.display(description=_("Batas mulai membangun"))
    def idle_deadline(self, obj):
        return obj.idle_deadline

    def change_view(self, request, object_id, form_url="", extra_context=None):
        obj = self.get_object(request, object_id)
        extra = {}
        if obj is not None:
            extra = {
                "can_revoke": request.user.has_perm("alokasi.revoke_allocation")
                and obj.status == enums.AllocationStatus.ACTIVE,
                "can_block": request.user.has_perm("alokasi.block_allocation")
                and obj.status == enums.AllocationStatus.ACTIVE
                and not obj.is_blocked,
                "can_unblock": request.user.has_perm("alokasi.block_allocation")
                and obj.is_blocked,
                "is_idle": obj.is_idle,
            }
        return super().change_view(
            request, object_id, form_url, {**(extra_context or {}), **extra}
        )

    def get_urls(self):
        return [
            path(
                "<int:pk>/cabut/",
                self.admin_site.admin_view(self.revoke_view),
                name="alokasi_allocation_revoke",
            ),
            path(
                "<int:pk>/blokir/",
                self.admin_site.admin_view(self.block_view),
                name="alokasi_allocation_block",
            ),
            path(
                "<int:pk>/buka-blokir/",
                self.admin_site.admin_view(self.unblock_view),
                name="alokasi_allocation_unblock",
            ),
        ] + super().get_urls()

    def block_view(self, request, pk):
        if not request.user.has_perm("alokasi.block_allocation"):
            raise PermissionDenied
        allocation = get_object_or_404(Allocation, pk=pk)
        form = OfficerNoteForm(request.POST or None, required=True)
        if request.method == "POST" and form.is_valid():
            _run(
                request,
                lambda: services.block_allocation(
                    allocation, request.user, form.cleaned_data["note"]
                ),
                _("Penetapan lokasi %s diblokir.") % allocation.kpt_number,
            )
            return HttpResponseRedirect(
                reverse("admin:alokasi_allocation_change", args=[pk])
            )
        return _process_page(
            request,
            self,
            allocation,
            title=_("Blokir penetapan lokasi (PL)"),
            intro=_(
                "Selama diblokir, pemegang tidak dapat mengalihkan hak atau mengajukan "
                "layanan lain selain pembukaan blokir. Pemegang diberi tahu lewat surel."
            ),
            form=form,
            submit_label=_("Blokir PL"),
            danger=True,
        )

    def unblock_view(self, request, pk):
        if not request.user.has_perm("alokasi.block_allocation"):
            raise PermissionDenied
        allocation = get_object_or_404(Allocation, pk=pk)
        form = OfficerNoteForm(request.POST or None, required=False)
        if request.method == "POST" and form.is_valid():
            _run(
                request,
                lambda: services.unblock_allocation(
                    allocation, request.user, form.cleaned_data["note"]
                ),
                _("Blokir penetapan lokasi %s dibuka.") % allocation.kpt_number,
            )
            return HttpResponseRedirect(
                reverse("admin:alokasi_allocation_change", args=[pk])
            )
        return _process_page(
            request,
            self,
            allocation,
            title=_("Buka blokir penetapan lokasi (PL)"),
            intro=_("Pemegang alokasi diberi tahu lewat surel."),
            form=form,
            submit_label=_("Buka blokir"),
        )

    def revoke_view(self, request, pk):
        if not request.user.has_perm("alokasi.revoke_allocation"):
            raise PermissionDenied
        allocation = get_object_or_404(Allocation, pk=pk)
        form = OfficerNoteForm(request.POST or None, required=True)
        if request.method == "POST" and form.is_valid():
            _run(
                request,
                lambda: services.revoke_allocation(
                    allocation, request.user, form.cleaned_data["note"]
                ),
                _("Alokasi %s dicabut.") % allocation.kpt_number,
            )
            return HttpResponseRedirect(
                reverse("admin:alokasi_allocation_change", args=[pk])
            )
        return _process_page(
            request,
            self,
            allocation,
            title=_("Cabut alokasi lahan"),
            intro=_(
                "Alokasi dinyatakan dicabut, lahan kembali berstatus tersedia namun disembunyikan dari "
                "portal sampai petugas menampilkannya lagi. Pemegang alokasi diberi tahu lewat surel."
            ),
            form=form,
            submit_label=_("Cabut alokasi"),
            danger=True,
        )


@admin.register(IssuedDocument)
class IssuedDocumentAdmin(ReadOnlyAdmin):
    list_display = ("number", "kind", "holder_name", "issued_at", "download", "verify")
    list_filter = ("kind",)
    search_fields = ("number", "holder_name", "token")
    date_hierarchy = "issued_at"
    fields = (
        "kind",
        "number",
        "application",
        "allocation",
        "holder_name",
        "issued_at",
        "replaced_at",
        "replaced_by",
        "token",
        "download",
    )
    readonly_fields = fields

    @admin.display(description=_("PDF"))
    def download(self, obj):
        return file_link("terbit", obj, _("Unduh"))

    @admin.display(description=_("Halaman verifikasi"))
    def verify(self, obj):
        return format_html(
            '<a href="{}" target="_blank" rel="noopener">{}</a>',
            reverse("portal:verify_token", args=[obj.token]),
            _("Buka"),
        )


@admin.register(DevelopmentReport)
class DevelopmentReportAdmin(ReadOnlyAdmin):
    list_display = (
        "allocation",
        "report_date",
        "stage",
        "progress_percent",
        "realized_investment",
        "workforce",
    )
    list_filter = ("stage",)
    search_fields = ("allocation__kpt_number", "allocation__holder__name")
    list_select_related = ("allocation", "allocation__holder")
    date_hierarchy = "report_date"
    fields = (
        "allocation",
        "report_date",
        "stage",
        "progress_percent",
        "realized_investment",
        "workforce",
        "description",
        "download",
        "reported_by",
    )
    readonly_fields = fields

    @admin.display(description=_("Lampiran"))
    def download(self, obj):
        return file_link("progres", obj)


# --------------------------------------------------------------------------
# Portal investasi
# --------------------------------------------------------------------------


@admin.register(InvestmentSector)
class InvestmentSectorAdmin(admin.ModelAdmin):
    list_display = ("name", "icon", "color", "order", "plot_count", "is_active")
    list_editable = ("order", "is_active")
    search_fields = ("name",)
    fields = ("name", "slug", "icon", "color", "description", "order", "is_active")

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(n_plots=Count("plots"))

    @admin.display(description=_("Lahan"), ordering="n_plots")
    def plot_count(self, obj):
        return obj.n_plots


@admin.register(InvestmentZone)
class InvestmentZoneAdmin(PrivateFileAdminMixin, GISModelAdmin):
    file_kind = "kawasan"
    list_display = ("name", "plot_count", "order", "is_featured", "is_published")
    list_editable = ("order", "is_featured", "is_published")
    list_filter = ("is_published", "is_featured", "sectors")
    search_fields = ("name", "summary")
    filter_horizontal = ("sectors",)
    fieldsets = (
        (None, {"fields": ("name", "slug", "summary", "sectors", "photo")}),
        (_("Peta"), {"fields": ("geometry",)}),
        (
            _("Uraian"),
            {"fields": ("description", "incentives", "infrastructure")},
        ),
        (_("Tampilan"), {"fields": ("order", "is_featured", "is_published")}),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(n_plots=Count("plots"))

    @admin.display(description=_("Lahan"), ordering="n_plots")
    def plot_count(self, obj):
        return obj.n_plots


class InvestmentEventInline(ReadOnlyInline):
    model = InvestmentEvent
    fields = ("created_at", "status", "actor", "note")
    readonly_fields = fields
    verbose_name_plural = _("Riwayat status")


def _investment_badge(status, label):
    IS = enums.InvestmentStatus
    colors = {
        IS.SUBMITTED: "#1f6feb",
        IS.REVIEW: "#0a7ea4",
        IS.CONSULTATION: "#8250df",
        IS.OFFERED: "#bf8700",
        IS.ACCEPTED: "#1a7f37",
        IS.COMPLETED: "#1a7f37",
        IS.REJECTED: "#cf222e",
        IS.CANCELLED: "#777",
    }
    return format_html(
        '<span style="color:#fff;background:{};padding:2px 6px;border-radius:3px;white-space:nowrap">{}</span>',
        colors.get(status, "#777"),
        label,
    )


class OpenInvestmentFilter(admin.SimpleListFilter):
    title = _("Tahap")
    parameter_name = "tahap"

    def lookups(self, request, model_admin):
        return (
            ("aktif", _("Perlu ditangani")),
            ("saya", _("Ditugaskan ke saya")),
            ("tutup", _("Sudah ditutup")),
        )

    def queryset(self, request, queryset):
        final = enums.INVESTMENT_FINAL_STATUSES
        if self.value() == "aktif":
            return queryset.exclude(status__in=final)
        if self.value() == "saya":
            return queryset.filter(assigned_to=request.user).exclude(status__in=final)
        if self.value() == "tutup":
            return queryset.filter(status__in=final)
        return queryset


@admin.register(InvestmentRequest)
class InvestmentRequestAdmin(admin.ModelAdmin):
    list_display = (
        "number",
        "project_name",
        "applicant",
        "scheme",
        "sector",
        "status_badge",
        "investment_value",
        "assigned_to",
        "submitted_at",
    )
    list_filter = (
        OpenInvestmentFilter,
        "status",
        "scheme",
        "sector",
        "zone",
        "capital_origin",
    )
    search_fields = (
        "number",
        "project_name",
        "applicant__name",
        "plots__code",
        "contract_number",
    )
    list_select_related = ("applicant", "sector", "assigned_to")
    date_hierarchy = "submitted_at"
    inlines = (InvestmentEventInline,)
    change_form_template = "admin/alokasi/investmentrequest/change_form.html"
    change_list_template = "admin/alokasi/investmentrequest/change_list.html"
    EDITABLE = ("assigned_to", "internal_note")
    fieldsets = (
        (None, {"fields": ("number", "status", "applicant", "submitted_at")}),
        (_("Penanganan"), {"fields": ("assigned_to", "internal_note")}),
        (
            _("Rencana investasi"),
            {
                "fields": (
                    "scheme",
                    "sector",
                    "project_name",
                    "activity",
                    "investment_value",
                    "workforce",
                    "capital_origin",
                    "origin_country",
                    "target_start",
                    "term_years",
                    "power_kva",
                    "water_m3_day",
                    "waste_management",
                    "website",
                    "investor_note",
                    "attachment_link",
                )
            },
        ),
        (
            _("Surat minat (LoI)"),
            {
                "fields": (
                    "signer_name",
                    "signer_position",
                    "signed_loi_link",
                    "area_map_link",
                )
            },
        ),
        (
            _("Lokasi"),
            {"fields": ("plot_links", "zone", "requested_area_m2", "drawn_area")},
        ),
        (_("Konsultasi"), {"fields": ("meeting_at", "meeting_place")}),
        (
            _("Penawaran"),
            {
                "fields": (
                    "offer_scheme",
                    "offer_plot",
                    "offer_area_m2",
                    "offer_rate_per_m2_year",
                    "offer_term_years",
                    "offer_total_display",
                    "offer_valid_until",
                    "offer_note",
                    "offered_at",
                )
            },
        ),
        (
            _("Penutupan"),
            {"fields": ("application", "contract_number", "closed_at")},
        ),
    )

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related("applicant", "sector", "zone", "offer_plot", "application")
        )

    def get_readonly_fields(self, request, obj=None):
        return [
            f
            for fieldset in self.fieldsets
            for f in fieldset[1]["fields"]
            if f not in self.EDITABLE
        ]

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "assigned_to":
            from django.contrib.auth import get_user_model

            kwargs["queryset"] = get_user_model().objects.filter(
                is_active=True, is_staff=True
            )
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description=_("Status"), ordering="status")
    def status_badge(self, obj):
        return _investment_badge(obj.status, obj.get_status_display())

    @admin.display(description=_("Lampiran"))
    def attachment_link(self, obj):
        return file_link("investasi", obj, obj.attachment_name)

    @admin.display(description=_("LoI bertanda tangan"))
    def signed_loi_link(self, obj):
        return file_link("investasi_loi", obj, obj.signed_loi_name)

    @admin.display(description=_("Peta area yang dimohon"))
    def area_map_link(self, obj):
        return file_link("investasi_peta", obj, obj.area_map_name)

    @admin.display(description=_("Lahan diminati"))
    def plot_links(self, obj):
        plots = list(obj.plots.all())
        if not plots:
            return "–"
        return format_html(
            "<br>".join(["{}"] * len(plots)),
            *[f"{p.code} – {p.name} ({p.get_status_display()})" for p in plots],
        )

    @admin.display(description=_("Luas area digambar"))
    def drawn_area(self, obj):
        size = obj.requested_area_size_m2
        if size is None:
            return "–"
        from alokasi.templatetags.alokasi_tags import angka

        return f"{angka(size, 0)} m²"

    @admin.display(description=_("Total penawaran"))
    def offer_total_display(self, obj):
        total = obj.offer_total
        if total is None:
            return "–"
        from alokasi.templatetags.alokasi_tags import rupiah

        return rupiah(total)

    def changelist_view(self, request, extra_context=None):
        counts = dict(
            InvestmentRequest.objects.values_list("status").annotate(n=Count("pk"))
        )
        extra_context = {
            **(extra_context or {}),
            "status_counts": [
                (value, label, counts.get(value, 0))
                for value, label in enums.InvestmentStatus.choices
            ],
        }
        return super().changelist_view(request, extra_context)

    def change_view(self, request, object_id, form_url="", extra_context=None):
        obj = self.get_object(request, object_id)
        extra = {}
        if obj is not None:
            IS = enums.InvestmentStatus
            can = request.user.has_perm("alokasi.process_investmentrequest")
            status = obj.status
            plots = [
                {
                    "code": p.code,
                    "name": p.name,
                    "geometry": p.geometry.geojson if p.geometry else "",
                }
                for p in obj.plots.all()
            ]
            if obj.offer_plot and obj.offer_plot.code not in {p["code"] for p in plots}:
                p = obj.offer_plot
                plots.append(
                    {
                        "code": p.code,
                        "name": p.name,
                        "geometry": p.geometry.geojson if p.geometry else "",
                    }
                )
            extra = {
                "can_review": can and status == IS.SUBMITTED,
                "can_consult": can
                and status in (IS.SUBMITTED, IS.REVIEW, IS.CONSULTATION),
                "can_offer": can
                and status in (IS.SUBMITTED, IS.REVIEW, IS.CONSULTATION, IS.OFFERED),
                "can_complete": can and status == IS.ACCEPTED,
                "can_reject": can and not obj.is_final,
                "can_message": can and not obj.is_final,
                "thread": obj.messages.select_related("author"),
                "message_form": OfficerMessageForm(),
                "map_plots": plots,
                "map_area": obj.requested_area.geojson if obj.requested_area else "",
            }
            from kawasan.views import investment_panel

            extra["kawasan"] = investment_panel(request, obj)
        return super().change_view(
            request, object_id, form_url, {**(extra_context or {}), **extra}
        )

    def get_urls(self):
        view = self.admin_site.admin_view
        return [
            path(
                "<int:pk>/proses/<str:action>/",
                view(self.process_view),
                name="alokasi_investmentrequest_process",
            ),
            path(
                "<int:pk>/pesan/",
                view(self.message_view),
                name="alokasi_investmentrequest_message",
            ),
        ] + super().get_urls()

    PROCESS_ACTIONS = {
        "tinjau": _("Mulai tinjau permintaan"),
        "konsultasi": _("Jadwalkan konsultasi / kunjungan lapangan"),
        "penawaran": _("Kirim penawaran kepada investor"),
        "selesaikan": _("Selesaikan (kontrak / permohonan alokasi)"),
        "tolak": _("Tolak permintaan"),
    }

    def _check(self, request):
        if not request.user.has_perm("alokasi.process_investmentrequest"):
            raise PermissionDenied

    def process_view(self, request, pk, action):  # noqa: C901
        if action not in self.PROCESS_ACTIONS:
            raise PermissionDenied
        self._check(request)
        investment = get_object_or_404(InvestmentRequest, pk=pk)
        title = self.PROCESS_ACTIONS[action]
        back = reverse("admin:alokasi_investmentrequest_change", args=[pk])
        user = request.user
        data = request.POST or None
        if action == "konsultasi":
            form = ConsultationForm(data)
        elif action == "penawaran":
            form = OfferForm(data, investment=investment)
        elif action == "selesaikan":
            form = CompleteForm(data)
        else:
            form = OfficerNoteForm(data, required=action == "tolak")
        if request.method == "POST" and form.is_valid():
            cd = form.cleaned_data
            funcs = {
                "tinjau": lambda: inv.start_review(investment, user, cd["note"]),
                "konsultasi": lambda: inv.schedule_consultation(
                    investment, user, cd["meeting_at"], cd["place"], cd["note"]
                ),
                "penawaran": lambda: inv.make_offer(
                    investment,
                    user,
                    scheme=cd["scheme"],
                    plot=cd["plot"],
                    area_m2=cd["area_m2"],
                    rate_per_m2_year=cd["rate_per_m2_year"],
                    term_years=cd["term_years"],
                    valid_until=cd["valid_until"],
                    note=cd["note"],
                ),
                "selesaikan": lambda: inv.complete(
                    investment,
                    user,
                    contract_number=cd["contract_number"],
                    note=cd["note"],
                ),
                "tolak": lambda: inv.reject(investment, user, cd["note"]),
            }
            if _run(
                request,
                funcs[action],
                _("Permintaan %(n)s: %(t)s berhasil.")
                % {"n": investment.number, "t": title},
            ):
                return HttpResponseRedirect(back)
            if action in ("konsultasi", "penawaran", "selesaikan"):
                # Biarkan petugas memperbaiki isian tanpa mengetik ulang.
                return _process_page(
                    request,
                    self,
                    investment,
                    title=title,
                    intro="",
                    form=form,
                    submit_label=title,
                )
            return HttpResponseRedirect(back)
        intro = {
            "tinjau": _(
                "Permintaan ditandai sedang ditinjau dan ditugaskan kepada Anda bila belum "
                "ada petugas. Investor diberi tahu lewat surel."
            ),
            "konsultasi": _(
                "Investor menerima undangan konsultasi atau kunjungan lapangan lewat portal dan surel."
            ),
            "penawaran": _(
                "Investor dapat menerima atau menolak penawaran di portal sampai tanggal berlaku. "
                "Skema alokasi wajib memilih lahan yang membuka alokasi; luas dan tarif "
                "diisi dari data lahan bila dikosongkan. Lahan belum dipesan sampai "
                "penawaran diteruskan."
            ),
            "selesaikan": _(
                "Skema alokasi: draf permohonan alokasi dibuat atas nama investor (rencana usaha "
                "terisi), lalu investor melengkapi dokumen dan mengajukannya. Skema sewa/kerja "
                "sama: isi nomor kontrak; lahan yang ditawarkan ditandai Sudah disewakan."
            ),
            "tolak": _("Permintaan ditutup. Alasan dikirim ke investor."),
        }[action]
        return _process_page(
            request,
            self,
            investment,
            title=title,
            intro=intro,
            form=form,
            submit_label=title,
            danger=action == "tolak",
        )

    def message_view(self, request, pk):
        self._check(request)
        investment = get_object_or_404(InvestmentRequest, pk=pk)
        back = reverse("admin:alokasi_investmentrequest_change", args=[pk])
        if request.method != "POST":
            return HttpResponseRedirect(back + "#pesan")
        form = OfficerMessageForm(request.POST, request.FILES)
        if form.is_valid():
            _run(
                request,
                lambda: inv.post_message(
                    investment,
                    request.user,
                    form.cleaned_data["body"],
                    form.cleaned_data.get("attachment"),
                    officer=True,
                ),
                _("Pesan terkirim ke investor."),
            )
        else:
            for errors in form.errors.values():
                for error in errors:
                    messages.error(request, error)
        return HttpResponseRedirect(back + "#pesan")


# --------------------------------------------------------------------------
# Simulasi biaya UWT & Kontak Kami
# --------------------------------------------------------------------------


class UwtTariffInline(admin.TabularInline):
    model = UwtTariff
    extra = 0
    fields = ("land_use", "kind", "rate_per_m2_year", "term_years", "note", "is_active")


@admin.register(UwtRegion)
class UwtRegionAdmin(admin.ModelAdmin):
    list_display = ("name", "sub_name", "tariff_count", "order", "is_active")
    list_editable = ("order", "is_active")
    search_fields = ("name", "sub_name")
    inlines = (UwtTariffInline,)

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_tariffs=Count("tariffs"))

    @admin.display(description=_("Jumlah tarif"), ordering="_tariffs")
    def tariff_count(self, obj):
        return obj._tariffs


@admin.register(UwtTariff)
class UwtTariffAdmin(admin.ModelAdmin):
    list_display = (
        "region",
        "land_use",
        "kind",
        "rate_per_m2_year",
        "term_years",
        "is_active",
    )
    list_filter = ("kind", "is_active", "region")
    search_fields = ("land_use", "region__name", "region__sub_name")
    list_select_related = ("region",)


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("created_at", "subject", "name", "email", "status", "replied_at")
    list_filter = ("status",)
    search_fields = ("subject", "name", "email", "body")
    date_hierarchy = "created_at"
    fields = (
        "created_at",
        "name",
        "email",
        "phone",
        "subject",
        "body",
        "ip_address",
        "status",
        "reply",
        "replied_at",
        "handled_by",
    )
    readonly_fields = (
        "created_at",
        "name",
        "email",
        "phone",
        "subject",
        "body",
        "ip_address",
        "replied_at",
        "handled_by",
    )

    def has_add_permission(self, request):
        return False

    def save_model(self, request, obj, form, change):
        reply = (obj.reply or "").strip()
        send = "reply" in form.changed_data and bool(reply)
        obj.handled_by = request.user
        if send:
            obj.reply = reply
            obj.replied_at = timezone.now()
            obj.status = ContactMessage.Status.DONE
        super().save_model(request, obj, form, change)
        if send:
            sent = services.send_email(
                [obj.email],
                _("Balasan: %s") % obj.subject,
                _("Yth. %(name)s,\n\n%(reply)s\n\n— Pesan Anda —\n%(body)s")
                % {"name": obj.name, "reply": reply, "body": obj.body},
            )
            if sent:
                messages.success(request, _("Balasan dikirim ke %s.") % obj.email)
            else:
                messages.warning(
                    request,
                    _("Balasan tersimpan, tetapi surel ke %s gagal dikirim.")
                    % obj.email,
                )
