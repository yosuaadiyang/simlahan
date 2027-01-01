"""Panel petugas Kerja Sama Kawasan di /admin/kawasan/.

Halaman alat (peta, papan alur, tugas, register, rekap) ada di kawasan.views
dan ditautkan dari halaman indeks modul.
"""

from django import forms
from django.contrib import admin, messages
from django.contrib.gis.admin import GISModelAdmin
from django.db import transaction
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.html import format_html, format_html_join
from django.utils.http import urlencode
from django.utils.safestring import mark_safe
from django.utils.translation import gettext_lazy as _

from alokasi.admin import PrivateClearableFileInput, _FileLink
from file_operations.private_files import PrivateFileField
from kawasan import enums, services, spatial
from kawasan.forms import pic_choices
from kawasan.models import (
    CompanyRegister,
    Directorate,
    KawasanSettings,
    KawasanTask,
    LandUse,
    LiveLayer,
    Lot,
    LotLetter,
    Region,
    RequestRoute,
    RouteEvent,
    RouteStep,
    Stage,
    StageEvent,
    Zone,
)


def _badge(color: str, label) -> str:
    return format_html(
        '<span style="color:#fff;background:{};padding:2px 6px;border-radius:3px;'
        'white-space:nowrap">{}</span>',
        color,
        label,
    )


def _ha(value) -> str:
    return (
        f"{(value or 0) / 10000:,.2f} ha".replace(",", "#")
        .replace(".", ",")
        .replace("#", ".")
    )


class LetterFileInput(PrivateClearableFileInput):
    """Tautan berkas surat lot lewat unduhan petugas (berkas privat)."""

    def __init__(self, attrs=None):
        super().__init__("surat-lot", attrs)

    def format_value(self, value):
        if value and getattr(value, "instance", None) is not None and value.instance.pk:
            return _FileLink(
                reverse("kawasan-letter-file", args=[value.instance.pk]),
                value.name.rsplit("/", 1)[-1],
            )
        return None


class LetterFileMixin:
    def formfield_for_dbfield(self, db_field, request, **kwargs):
        if isinstance(db_field, PrivateFileField):
            kwargs["widget"] = LetterFileInput()
        return super().formfield_for_dbfield(db_field, request, **kwargs)


# --------------------------------------------------------------------------
# Pengaturan & master data
# --------------------------------------------------------------------------


@admin.register(KawasanSettings)
class KawasanSettingsAdmin(admin.ModelAdmin):
    filter_horizontal = ("forest_overlays", "control_overlays")
    fieldsets = (
        (
            None,
            {"fields": ("manager_name", "loi_original_address", "require_loi_files")},
        ),
        (
            _("Peta publik & muat ulang"),
            {
                "fields": (
                    "public_show_all",
                    "public_activity_from",
                    "boundary_overlay",
                    "refresh_seconds",
                )
            },
        ),
        (
            _("Perhitungan hutan & Clean & Clear"),
            {
                "fields": (
                    "forest_classes_need_hpl",
                    "forest_overlays",
                    "control_overlays",
                    "count_command_plots",
                )
            },
        ),
        (_("Draf LoI"), {"fields": ("loi_template",)}),
    )

    def has_add_permission(self, request):
        return not KawasanSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        config = KawasanSettings.load()
        return redirect(
            reverse("admin:kawasan_kawasansettings_change", args=[config.pk])
        )


@admin.register(Region)
class RegionAdmin(GISModelAdmin):
    list_display = ("code", "name", "order", "has_geometry", "lot_count")
    list_editable = ("order",)
    search_fields = ("code", "name")

    @admin.display(description=_("Batas"), boolean=True)
    def has_geometry(self, obj):
        return obj.geometry is not None

    @admin.display(description=_("Jumlah lot"))
    def lot_count(self, obj):
        return obj.lots.count()


@admin.register(Zone)
class ZoneAdmin(GISModelAdmin):
    list_display = ("code", "name", "region", "has_geometry", "lot_count")
    list_filter = ("region",)
    search_fields = ("code", "name")
    list_select_related = ("region",)

    @admin.display(description=_("Batas"), boolean=True)
    def has_geometry(self, obj):
        return obj.geometry is not None

    @admin.display(description=_("Jumlah lot"))
    def lot_count(self, obj):
        return obj.lots.count()


@admin.register(LandUse)
class LandUseAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "swatch",
        "kdb",
        "klb",
        "kdh",
        "max_floors",
        "ipl_rate_per_m2_year",
        "allow_loi",
        "order",
    )
    list_editable = ("order", "allow_loi")
    search_fields = ("name",)
    fieldsets = (
        (None, {"fields": ("name", "color", "order", "allow_loi", "note")}),
        (
            _("Intensitas ruang"),
            {
                "fields": (
                    ("kdb", "klb", "kdh"),
                    ("max_floors", "floor_height_m", "gsb_m"),
                    ("building_width_m", "building_depth_m"),
                )
            },
        ),
        (_("IPL"), {"fields": ("ipl_rate_per_m2_year",)}),
    )

    @admin.display(description=_("Warna"))
    def swatch(self, obj):
        return _badge(obj.color, obj.color)


@admin.register(Stage)
class StageAdmin(admin.ModelAdmin):
    list_display = ("order", "name", "group_name", "swatch", "description")
    list_display_links = ("name",)
    ordering = ("order",)

    @admin.display(description=_("Warna kelompok"))
    def swatch(self, obj):
        return _badge(obj.color, obj.group_name or obj.name)


# --------------------------------------------------------------------------
# Lot
# --------------------------------------------------------------------------


class LotLetterInline(LetterFileMixin, admin.TabularInline):
    model = LotLetter
    extra = 0
    fields = (
        "date",
        "direction",
        "number",
        "party",
        "subject",
        "stage",
        "link",
        "file",
    )
    ordering = ("-date",)


class StageEventInline(admin.TabularInline):
    model = StageEvent
    extra = 0
    max_num = 0
    can_delete = False
    fields = ("created_at", "track", "old_value", "new_value", "note", "actor")
    readonly_fields = fields
    ordering = ("-created_at",)

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


class LotForm(forms.ModelForm):
    class Meta:
        model = Lot
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Tidak ada bila peran hanya boleh melihat.
        if "pic_internal" in self.fields:
            self.fields["pic_internal"].queryset = pic_choices(self.instance)

    def clean(self):
        data = super().clean()
        zone, region = data.get("zone"), data.get("region")
        if zone is not None and region is not None and zone.region_id != region.pk:
            self.add_error(
                "zone", _("Zona ini bukan bagian dari wilayah yang dipilih.")
            )
        return data


TRACKED = ("stage_id", "hpl_step", "pl_step", "cc_step")


@admin.register(Lot)
class LotAdmin(admin.ModelAdmin):
    form = LotForm
    list_display = (
        "code",
        "name",
        "region",
        "zone",
        "land_use",
        "area",
        "stage_badge",
        "public_badge",
        "investor_name",
    )
    list_filter = (
        "region",
        "zone",
        "land_use",
        "stage",
        "hpl_step",
        "pl_step",
        "cc_step",
        "public_visibility",
    )
    search_fields = (
        "plot__code",
        "plot__name",
        "public_name",
        "sublot",
        "island",
        "investor_name",
        "investment_request__number",
    )
    list_select_related = ("plot", "region", "zone", "land_use", "stage")
    raw_id_fields = ("plot", "investor", "investment_request")
    readonly_fields = (
        "map_link",
        "forest_summary",
        "forest_need_hpl_m2",
        "control_summary",
        "control_m2",
        "metrics_at",
        "envelope_summary",
    )
    inlines = (LotLetterInline, StageEventInline)
    _pending = None
    actions = ("recompute", "assign_areas", "open_loi", "close_loi")
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "map_link",
                    "plot",
                    ("region", "zone"),
                    ("sublot", "island"),
                    "public_name",
                    ("land_use", "free_zone_status"),
                    "public_visibility",
                )
            },
        ),
        (
            _("Tahap kerja sama"),
            {
                "fields": (
                    "stage",
                    ("hpl_step", "pl_step", "cc_step"),
                    "pl_note",
                    "cc_note",
                )
            },
        ),
        (
            _("Investor & rencana bisnis"),
            {
                "fields": (
                    ("investor", "investor_name"),
                    "investment_request",
                    ("business_field", "building_plan"),
                    ("investment_value", "workforce"),
                    "utility_needs",
                    ("start_date", "term_years"),
                    "ipl_rate_per_m2_year",
                    ("pic_internal", "pic_investor", "investor_contact"),
                    "internal_note",
                )
            },
        ),
        (
            _("Hasil hitung (otomatis)"),
            {
                "fields": (
                    "envelope_summary",
                    ("forest_summary", "forest_need_hpl_m2"),
                    ("control_summary", "control_m2"),
                    "metrics_at",
                )
            },
        ),
    )

    @admin.display(description=_("Kode"), ordering="plot__code")
    def code(self, obj):
        return obj.code

    @admin.display(description=_("Nama"), ordering="plot__name")
    def name(self, obj):
        return obj.display_name

    @admin.display(description=_("Luas"))
    def area(self, obj):
        return _ha(obj.area_m2)

    @admin.display(description=_("Tahap"), ordering="stage__order")
    def stage_badge(self, obj):
        if obj.stage_id is None:
            return _badge(enums.UNFILLED_COLOR, _("Belum diisi"))
        return _badge(obj.stage.color, f"{obj.stage.order}. {obj.stage.name}")

    @admin.display(description=_("Status publik"))
    def public_badge(self, obj):
        status = services.public_status(obj, self._pending)
        return _badge(
            enums.PUBLIC_STATUS_COLORS[status], enums.PublicStatus(status).label
        )

    @admin.display(description=_("Peta"))
    def map_link(self, obj):
        return format_html(
            '<a class="button" href="{}?{}">{}</a>',
            reverse("kawasan-map"),
            urlencode({"lot": obj.code}),
            _("Buka di peta kawasan"),
        )

    def _classes(self, values):
        if not values:
            return "–"
        return format_html_join(
            mark_safe("<br>"), "{}: {}", ((k, _ha(v)) for k, v in values.items())
        )

    @admin.display(description=_("Kelas hutan"))
    def forest_summary(self, obj):
        return self._classes(obj.forest_classes)

    @admin.display(description=_("Penguasaan lahan"))
    def control_summary(self, obj):
        return self._classes(obj.control_classes)

    @admin.display(description=_("Kapasitas bangunan indikatif"))
    def envelope_summary(self, obj):
        env = spatial.envelope(obj.area_m2, obj.land_use) if obj.pk else None
        if not env:
            return "–"
        return format_html(
            "{} lantai · tinggi {} m · tapak maks. {} m² · GFA efektif {} m² · RTH min. {} m²",
            env["floors"],
            env["height_m"],
            env["footprint_m2"],
            env["gfa_effective_m2"],
            env["rth_min_m2"],
        )

    def changelist_view(self, request, extra_context=None):
        self._pending = services.open_request_plot_ids()
        return super().changelist_view(request, extra_context)

    def save_model(self, request, obj, form, change):
        before = {}
        if change:
            before = Lot.objects.filter(pk=obj.pk).values(*TRACKED).first() or {}
        with transaction.atomic():
            super().save_model(request, obj, form, change)
            if change:
                services.log_admin_changes(
                    obj, before, request.user, _("Diubah di admin.")
                )
        if change and "plot" in form.changed_data:
            spatial.compute_metrics(obj)

    @admin.action(description=_("Hitung ulang kelas hutan & Clean & Clear"))
    def recompute(self, request, queryset):
        count = spatial.compute_all(queryset)
        self.message_user(request, _("%d lot dihitung ulang.") % count)

    @admin.action(description=_("Isi wilayah & zona dari batasnya"))
    def assign_areas(self, request, queryset):
        count = spatial.assign_areas(queryset)
        self.message_user(request, _("%d lot diperbarui.") % count)

    def _set_open(self, request, queryset, is_open):
        done, failed = 0, []
        for lot in queryset.select_related("plot"):
            try:
                services.set_loi_open(lot, request.user, is_open)
                done += 1
            except Exception as error:  # noqa: BLE001 - pesan validasi per lot
                failed.append(f"{lot.code}: {getattr(error, 'messages', [error])[0]}")
        if done:
            self.message_user(request, _("%d lot diperbarui.") % done)
        for message in failed[:10]:
            self.message_user(request, message, messages.WARNING)

    @admin.action(description=_("Buka untuk LoI"))
    def open_loi(self, request, queryset):
        self._set_open(request, queryset, True)

    @admin.action(description=_("Tutup untuk LoI"))
    def close_loi(self, request, queryset):
        self._set_open(request, queryset, False)


@admin.register(LotLetter)
class LotLetterAdmin(LetterFileMixin, admin.ModelAdmin):
    list_display = ("date", "lot", "direction", "number", "subject", "stage", "party")
    list_filter = ("direction", "stage")
    search_fields = ("number", "subject", "party", "lot__plot__code")
    raw_id_fields = ("lot", "outgoing_letter")
    list_select_related = ("lot__plot", "stage")
    date_hierarchy = "date"
    exclude = ("file_name", "created_by")

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        if "file" in form.changed_data and obj.file:
            obj.file_name = getattr(form.cleaned_data["file"], "name", "")[:255]
        super().save_model(request, obj, form, change)


# --------------------------------------------------------------------------
# Alur direktorat & tugas
# --------------------------------------------------------------------------


@admin.register(Directorate)
class DirectorateAdmin(admin.ModelAdmin):
    list_display = ("name", "short_name", "order", "member_count", "is_active")
    list_editable = ("order", "is_active")
    filter_horizontal = ("members",)
    search_fields = ("name", "short_name")

    @admin.display(description=_("Anggota"))
    def member_count(self, obj):
        return obj.members.count()


@admin.register(RouteStep)
class RouteStepAdmin(admin.ModelAdmin):
    list_display = ("order", "label", "directorate", "task_days", "is_active")
    list_display_links = ("label",)
    list_editable = ("task_days", "is_active")
    list_select_related = ("directorate",)
    ordering = ("order",)


class RouteEventInline(admin.TabularInline):
    model = RouteEvent
    fk_name = "route"
    extra = 0
    max_num = 0
    can_delete = False
    fields = ("created_at", "step_label", "directorate_label", "note", "actor")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(RequestRoute)
class RequestRouteAdmin(admin.ModelAdmin):
    list_display = ("request", "step", "started_at", "moved_at", "loi_accepted_at")
    list_filter = ("step",)
    search_fields = (
        "request__number",
        "request__project_name",
        "request__applicant__name",
    )
    list_select_related = ("request", "step")
    readonly_fields = (
        "request",
        "step",
        "started_at",
        "moved_at",
        "loi_accepted_at",
        "loi_accepted_by",
        "board_link",
    )
    inlines = (RouteEventInline,)

    def has_add_permission(self, request):
        return False

    @admin.display(description=_("Papan alur"))
    def board_link(self, obj):
        return format_html(
            '<a class="button" href="{}">{}</a>',
            reverse("admin:alokasi_investmentrequest_change", args=[obj.request_id]),
            _("Buka permintaan & teruskan"),
        )


@admin.register(KawasanTask)
class KawasanTaskAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "directorate",
        "assignee",
        "due_date",
        "status",
        "request",
        "lot",
    )
    list_filter = ("status", "directorate")
    search_fields = ("title", "request__number", "lot__plot__code")
    raw_id_fields = ("request", "lot", "assignee", "step")
    list_select_related = ("directorate", "assignee", "request", "lot__plot")
    readonly_fields = ("done_at", "created_by")
    date_hierarchy = "due_date"

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


# --------------------------------------------------------------------------
# Register perusahaan & lapisan langsung
# --------------------------------------------------------------------------


@admin.register(CompanyRegister)
class CompanyRegisterAdmin(GISModelAdmin):
    list_display = ("name", "status_badge", "activity", "lot_list", "area")
    list_filter = ("status",)
    search_fields = ("name", "activity", "lots__plot__code")
    raw_id_fields = ("applicant", "investment_request")
    filter_horizontal = ("lots",)

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("lots__plot")

    @admin.display(description=_("Status"), ordering="status")
    def status_badge(self, obj):
        return _badge(enums.REGISTER_COLORS[obj.status], obj.get_status_display())

    @admin.display(description=_("Lot"))
    def lot_list(self, obj):
        return ", ".join(lot.code for lot in obj.lots.all()) or "–"

    @admin.display(description=_("Luas"))
    def area(self, obj):
        return _ha(spatial.register_area(obj))


@admin.register(LiveLayer)
class LiveLayerAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "label_field", "swatch", "is_active")
    list_editable = ("is_active",)
    search_fields = ("name", "url")

    @admin.display(description=_("Warna"))
    def swatch(self, obj):
        return _badge(obj.color, obj.color)
