import rest_framework.urls
from django.conf import settings
from django.contrib import admin
from django.contrib.auth.decorators import login_required
from django.contrib.staticfiles.urls import staticfiles_urlpatterns
from django.urls import include, path, re_path
from django.views.generic import RedirectView
from drf_yasg import openapi
from drf_yasg.views import get_schema_view
from rest_framework import permissions, routers

from alokasi.admin_views import officer_file
from asetlahan import urls as asetlahan_urls
from asetlahan.api import urlpatterns as asetlahan_api_urls
from audittrail.viewsets import AuditTrailView
from dokumen import urls as dokumen_urls
from forms.viewsets.form import (
    AnswerOpeningRecordViewset,
    AnswerPublicViewSet,
    AnswerViewSet,
    AttachmentPublicViewSet,
    AttachmentViewSet,
    FormViewSet,
    MeetingMemoViewset,
    TargetStatusViewset,
)
from kawasan import urls as kawasan_urls
from leasing.api_functions import CalculateIncreaseWith360DayCalendar
from leasing.report.viewset import ReportViewSet
from leasing.viewsets.area_note import AreaNoteViewSet
from leasing.viewsets.basis_of_rent import BasisOfRentViewSet
from leasing.viewsets.batchrun import (
    JobRunLogEntryViewSet,
    JobRunViewSet,
    JobViewSet,
    ScheduledJobViewSet,
)
from leasing.viewsets.comment import CommentTopicViewSet, CommentViewSet
from leasing.viewsets.contact import ContactViewSet
from leasing.viewsets.contact_additional_views import ContactExistsView
from leasing.viewsets.debt_collection import (
    CollectionCourtDecisionViewSet,
    CollectionLetterTemplateViewSet,
    CollectionLetterViewSet,
    CollectionNoteViewSet,
)
from leasing.viewsets.decision import DecisionCopyToLeasesView, DecisionViewSet
from leasing.viewsets.email import SendEmailView
from leasing.viewsets.infill_development_compensation import (
    InfillDevelopmentCompensationAttachmentViewSet,
    InfillDevelopmentCompensationViewSet,
)
from leasing.viewsets.inspection import InspectionAttachmentViewSet
from leasing.viewsets.invoice import (
    InvoiceNoteViewSet,
    InvoiceRowViewSet,
    InvoiceSetViewSet,
    InvoiceViewSet,
    ReceivableTypeViewSet,
)
from leasing.viewsets.invoice_additional_views import (
    InvoiceCalculatePenaltyInterestView,
    InvoiceCreditView,
    InvoiceSetCreditView,
)
from leasing.viewsets.land_area import (
    CustomDetailedPlanListWithIdentifiersViewSet,
    CustomDetailedPlanViewSet,
    LeaseAreaAttachmentViewSet,
    PlanUnitListWithIdentifiersViewSet,
    PlanUnitViewSet,
    PlotMasterIdentifierList,
)
from leasing.viewsets.lease import (
    DistrictViewSet,
    FinancingViewSet,
    HitasViewSet,
    IntendedUseViewSet,
    LeaseTypeViewSet,
    LeaseViewSet,
    ManagementViewSet,
    MunicipalityViewSet,
    NoticePeriodViewSet,
    RegulationViewSet,
    RelatedLeaseViewSet,
    ReservationProcedureViewSet,
    SpecialProjectViewSet,
    StatisticalUseViewSet,
    SupportiveHousingViewSet,
)
from leasing.viewsets.lease_additional_views import (
    LeaseBillingPeriodsView,
    LeaseCreateChargeViewSet,
    LeaseCreateCollectionLetterDocumentViewSet,
    LeasePreviewInvoicesForYearView,
    LeaseRentForPeriodView,
    LeaseSetInvoicingStateView,
    LeaseSetRentInfoCompletionStateView,
    LeasesForContactViewSet,
)
from leasing.viewsets.leasehold_transfer import LeaseholdTransferViewSet
from leasing.viewsets.old_dwellings_in_housing_companies_price_index import (
    OldDwellingsInHousingCompaniesPriceIndexViewSet,
)
from leasing.viewsets.rent import IndexViewSet
from leasing.viewsets.service_unit import ServiceUnitViewSet
from leasing.viewsets.ui_data import UiDataViewSet
from leasing.viewsets.vat import VatViewSet
from mvj.views import healthz, readiness
from pengadaan.urls import urlpatterns as pengadaan_urls
from persuratan import urls as persuratan_urls
from plotsearch.views.map_service_proxy import owned_areas_wms_proxy
from plotsearch.views.plot_search import (
    AreaSearchAttachmentPublicViewset,
    AreaSearchAttachmentViewset,
    AreaSearchDistrictViewSet,
    AreaSearchGeneratePDF,
    AreaSearchPublicViewSet,
    AreaSearchViewSet,
    DirectReservationLinkViewSet,
    DirectReservationToFavourite,
    FAQViewSet,
    FavouriteViewSet,
    InformationCheckViewSet,
    IntendedUsePlotsearchPublicViewSet,
    IntendedUsePlotsearchViewSet,
    PlotSearchPublicViewSet,
    PlotSearchStagePublicViewSet,
    PlotSearchStageViewSet,
    PlotSearchSubtypePublicViewSet,
    PlotSearchSubtypeViewSet,
    PlotSearchTargetViewSet,
    PlotSearchTypePublicViewSet,
    PlotSearchTypeViewSet,
    PlotSearchUIDataView,
    PlotSearchViewSet,
    RelatedPlotApplicationViewSet,
    TargetStatusGeneratePDF,
)
from users import account_views
from users.auth_views import (
    LoginOTPView,
    LoginView,
    LogoutView,
    MeView,
    PasswordChangeView,
    SessionTokenView,
    TokenRefreshView,
)
from users.otp_views import officer_otp
from users.views import UsersPermissions
from users.viewsets import OfficerViewSet, UserViewSet
from utils.realtime_views import RealtimeVersionsView

router = routers.DefaultRouter()
router.register(r"area_note", AreaNoteViewSet)
router.register(r"area_search", AreaSearchViewSet)
router.register(r"area_search_attachment", AreaSearchAttachmentViewset)
router.register(
    r"area_search_district", AreaSearchDistrictViewSet, basename="area_search_district"
)
router.register(r"attachment", AttachmentViewSet)
router.register(r"basis_of_rent", BasisOfRentViewSet)
router.register(r"collection_court_decision", CollectionCourtDecisionViewSet)
router.register(r"collection_letter", CollectionLetterViewSet)
router.register(r"collection_letter_template", CollectionLetterTemplateViewSet)
router.register(r"collection_note", CollectionNoteViewSet)
router.register(r"comment", CommentViewSet)
router.register(r"comment_topic", CommentTopicViewSet)
router.register(r"contact", ContactViewSet)
router.register(r"custom_detailed_plan", CustomDetailedPlanViewSet)
router.register(r"decision", DecisionViewSet)
router.register(r"direct_reservation_link", DirectReservationLinkViewSet)
router.register(r"district", DistrictViewSet)
router.register(r"favourite", FavouriteViewSet)
router.register(r"financing", FinancingViewSet)
router.register(r"form", FormViewSet, basename="form")
router.register(r"answer", AnswerViewSet)
router.register(
    r"answer_opening_record",
    AnswerOpeningRecordViewset,
    basename="answer_opening_record",
)
router.register(r"hitas", HitasViewSet)
router.register(r"index", IndexViewSet)
router.register(
    r"infill_development_compensation", InfillDevelopmentCompensationViewSet
)
router.register(
    r"infill_development_compensation_attachment",
    InfillDevelopmentCompensationAttachmentViewSet,
)
router.register(r"information_check", InformationCheckViewSet)
router.register(r"inspection_attachment", InspectionAttachmentViewSet)
router.register(r"invoice", InvoiceViewSet)
router.register(r"invoice_note", InvoiceNoteViewSet)
router.register(r"invoice_row", InvoiceRowViewSet)
router.register(r"invoice_set", InvoiceSetViewSet)
router.register(r"intended_use", IntendedUseViewSet)
router.register(r"intended_psuse", IntendedUsePlotsearchViewSet)
router.register(r"lease", LeaseViewSet, basename="lease")
router.register(r"lease_area_attachment", LeaseAreaAttachmentViewSet)
router.register(
    r"lease_create_charge", LeaseCreateChargeViewSet, basename="lease_create_charge"
)
router.register(
    r"lease_create_collection_letter",
    LeaseCreateCollectionLetterDocumentViewSet,
    basename="lease_create_collection_letter",
)
router.register(
    r"leases_for_contact",
    LeasesForContactViewSet,
    basename="leases_for_contact",
)
router.register(r"lease_type", LeaseTypeViewSet)
router.register(r"leasehold_transfer", LeaseholdTransferViewSet)
router.register(r"management", ManagementViewSet)
router.register(r"meeting_memo", MeetingMemoViewset)
router.register(r"municipality", MunicipalityViewSet)
router.register(r"notice_period", NoticePeriodViewSet)
router.register(
    r"old_dwellings_in_housing_companies_price_index",
    OldDwellingsInHousingCompaniesPriceIndexViewSet,
)
router.register(r"plan_unit", PlanUnitViewSet)
router.register(
    r"plan_unit_list_with_identifiers",
    PlanUnitListWithIdentifiersViewSet,
    basename="planunitlistwithidentifiers",
)
router.register(
    r"custom_detailed_plan_list_with_identifiers",
    CustomDetailedPlanListWithIdentifiersViewSet,
    basename="customdetailedplanlistwithidentifiers",
)
router.register(r"plot_master_identifier_list", PlotMasterIdentifierList)
router.register(r"plot_search", PlotSearchViewSet)
router.register(r"plot_search_stage", PlotSearchStageViewSet)
router.register(r"plot_search_target", PlotSearchTargetViewSet)
router.register(r"plot_search_type", PlotSearchTypeViewSet)
router.register(r"plot_search_subtype", PlotSearchSubtypeViewSet)
router.register(r"regulation", RegulationViewSet)
router.register(r"receivable_type", ReceivableTypeViewSet)
router.register(r"related_lease", RelatedLeaseViewSet)
router.register(r"report", ReportViewSet, basename="report")
router.register(r"special_project", SpecialProjectViewSet)
router.register(r"service_unit", ServiceUnitViewSet)
router.register(r"reservation_procedure", ReservationProcedureViewSet)
router.register(r"statistical_use", StatisticalUseViewSet)
router.register(r"supportive_housing", SupportiveHousingViewSet)
router.register(r"target_status", TargetStatusViewset)
router.register(
    r"related_plot_applications",
    RelatedPlotApplicationViewSet,
    basename="related_plot_application",
)
router.register(r"ui_data", UiDataViewSet, basename="ui_data")
router.register(r"user", UserViewSet)
router.register(r"officer", OfficerViewSet, basename="officer")
router.register(r"vat", VatViewSet)

# Public router
pub_router = routers.DefaultRouter()

pub_router.register(r"answer", AnswerPublicViewSet, basename="pub_answer")
pub_router.register(r"area_search", AreaSearchPublicViewSet, basename="pub_area_search")
pub_router.register(
    r"area_search_attachment",
    AreaSearchAttachmentPublicViewset,
    basename="pub_area_search_attachment",
)
pub_router.register(r"faq", FAQViewSet, basename="pub_faq")
pub_router.register(
    r"intended_use", IntendedUsePlotsearchPublicViewSet, basename="pub_intended_use"
)

# Plotsearch public endpoints
if getattr(settings, "FLAG_PLOTSEARCH", False) is True:
    pub_router.register(
        r"attachment", AttachmentPublicViewSet, basename="pub_attachment"
    )
    pub_router.register(r"favourite", FavouriteViewSet, basename="pub_favourite")
    pub_router.register(r"form", FormViewSet, basename="pub_form")
    pub_router.register(
        r"plot_search", PlotSearchPublicViewSet, basename="pub_plot_search"
    )
    pub_router.register(
        r"plot_search_stage",
        PlotSearchStagePublicViewSet,
        basename="pub_plot_search_stage",
    )
    pub_router.register(
        r"plot_search_type",
        PlotSearchTypePublicViewSet,
        basename="pub_plot_search_type",
    )
    pub_router.register(
        r"plot_search_subtype",
        PlotSearchSubtypePublicViewSet,
        basename="pub_plot_search_subtype",
    )

# Batchrun
router.register("scheduled_job", ScheduledJobViewSet)
router.register("job", JobViewSet)
router.register("job_run", JobRunViewSet)
router.register("job_run_log_entry", JobRunLogEntryViewSet)

additional_api_paths = [
    path(
        "target_status_pdf/",
        TargetStatusGeneratePDF.as_view(),
        name="target_status-pdf",
    ),
    path("area_search_pdf/", AreaSearchGeneratePDF.as_view(), name="area-search-pdf"),
    path("auditlog/", AuditTrailView.as_view(), name="audittrail"),
    path("contact_exists/", ContactExistsView.as_view(), name="contact-exists"),
    path(
        "decision_copy_to_leases/",
        DecisionCopyToLeasesView.as_view(),
        name="decision-copy-to-leases",
    ),
    path(
        "invoice_calculate_penalty_interest/",
        InvoiceCalculatePenaltyInterestView.as_view(),
        name="invoice-calculate-penalty-interest",
    ),
    path("invoice_credit/", InvoiceCreditView.as_view(), name="invoice-credit"),
    path(
        "invoice_set_credit/", InvoiceSetCreditView.as_view(), name="invoice-set-credit"
    ),
    path(
        "lease_billing_periods/",
        LeaseBillingPeriodsView.as_view(),
        name="lease-billing-periods",
    ),
    path(
        "lease_preview_invoices_for_year/",
        LeasePreviewInvoicesForYearView.as_view(),
        name="lease-preview-invoices-for-year",
    ),
    path(
        "lease_rent_for_period/",
        LeaseRentForPeriodView.as_view(),
        name="lease-rent-for-period",
    ),
    path(
        "lease_set_invoicing_state/",
        LeaseSetInvoicingStateView.as_view(),
        name="lease-set-invoicing-state",
    ),
    path(
        "lease_set_rent_info_completion_state/",
        LeaseSetRentInfoCompletionStateView.as_view(),
        name="lease-set-rent-info-completion-state",
    ),
    path("send_email/", SendEmailView.as_view(), name="send-email"),
    path("users_permissions/", UsersPermissions.as_view(), name="users-permissions"),
    path(
        "functions/calculate_increase_with_360_day_calendar",
        CalculateIncreaseWith360DayCalendar.as_view(),
    ),
]
additional_pub_api_paths = [
    path("plot_search_ui/", PlotSearchUIDataView.as_view(), name="pub_plot_search_ui"),
    path(
        "proxy/wms/owned_areas/",
        owned_areas_wms_proxy,
        name="pub_owned_areas_wms_proxy",
    ),
]
if getattr(settings, "FLAG_PLOTSEARCH", False) is True:
    additional_pub_api_paths.append(
        path(
            "direct_reservation_to_favourite/<str:uuid>/",
            DirectReservationToFavourite.as_view(),
            name="pub_direct_reservation_to_favourite",
        ),
    )

api_urls = router.urls + additional_api_paths

# Path: v1/pub/
pub_api_urls = [
    path(
        "pub/",
        include(pub_router.urls + additional_pub_api_paths),
    )
]
auth_api_urls = [
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/login/otp/", LoginOTPView.as_view(), name="auth-login-otp"),
    path("auth/refresh/", TokenRefreshView.as_view(), name="auth-refresh"),
    path("auth/session/", SessionTokenView.as_view(), name="auth-session"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/me/", MeView.as_view(), name="auth-me"),
    path("auth/password/", PasswordChangeView.as_view(), name="auth-password"),
]

realtime_api_urls = [
    path("realtime/", RealtimeVersionsView.as_view(), name="realtime"),
]

v1_urls = (
    realtime_api_urls
    + api_urls
    + auth_api_urls
    + pub_api_urls
    + pengadaan_urls
    + asetlahan_api_urls
)

urlpatterns = [
    path("v1/mobile/", include("users.mobile_api")),
    path(
        "v1/",
        include(
            (v1_urls, "v1"),
            namespace="v1",
        ),
    ),
    path(
        "admin/alokasi/berkas/<str:kind>/<int:pk>/",
        officer_file,
        name="alokasi-officer-file",
    ),
    path("admin/otp/", officer_otp, name="officer-otp"),
    path("admin/asetlahan/", include(asetlahan_urls.admin_urlpatterns)),
    path("admin/dokumen/", include(dokumen_urls.admin_urlpatterns)),
    path("admin/persuratan/", include(persuratan_urls.admin_urlpatterns)),
    path("admin/kawasan/", include(kawasan_urls.admin_urlpatterns)),
    # Ganti sandi bawaan admin tidak punya batas salah sandi lama; semua
    # penggantian sandi lewat /akun/sandi/ (batas percobaan + cabut token).
    path(
        "admin/password_change/",
        RedirectView.as_view(pattern_name="akun-sandi", permanent=False),
    ),
    path(
        "admin/password_change/done/",
        RedirectView.as_view(pattern_name="akun-sandi", permanent=False),
    ),
    path("admin/", admin.site.urls),
    path("auth/", include(rest_framework.urls)),
    path("oauth/", include("users.oauth_views")),
    path("portal/", include("alokasi.urls")),
    path("portal/", include((asetlahan_urls.portal_urlpatterns, "aset_portal"))),
    path(
        "portal/dokumen/",
        include((dokumen_urls.portal_urlpatterns, "dokumen_portal")),
    ),
    path("aset/", include(asetlahan_urls.public_urlpatterns)),
    path("komando/", include("operasi.urls")),
    path("akun/panduan/", account_views.guide, name="akun-panduan"),
    # Versi data real time untuk sesi portal/komando (pemohon tidak boleh ke /v1/).
    path("akun/realtime/", RealtimeVersionsView.as_view(), name="akun-realtime"),
    path("akun/sandi/", account_views.change_password, name="akun-sandi"),
    path("akun/persuratan/", include(persuratan_urls.account_urlpatterns)),
    path("portal/persuratan/", include(persuratan_urls.public_urlpatterns)),
    path("portal/kawasan/", include(kawasan_urls.portal_urlpatterns)),
]

# Generate a schema
schema_view = get_schema_view(
    openapi.Info(
        title="SimLahan API",
        default_version="v1",
        description="API Sistem Informasi Manajemen Lahan dan Pengadaan Tanah",
        terms_of_service="",
        contact=openapi.Contact(email=""),
        license=openapi.License(name="MIT License"),
    ),
    public=True,
    permission_classes=[permissions.AllowAny],
)

# Include schema URLs
# Dokumentasi API memetakan seluruh titik akhir petugas, jadi hanya untuk
# pengguna yang sudah masuk (halaman login API yang dapat dijelajah).
_docs_login = "/auth/login/"
urlpatterns += [
    re_path(
        r"^swagger(?P<format>\.json|\.yaml)$",
        login_required(schema_view.without_ui(cache_timeout=0), login_url=_docs_login),
        name="schema-json",
    ),
    re_path(
        r"^docs/$",
        login_required(
            schema_view.with_ui("swagger", cache_timeout=0), login_url=_docs_login
        ),
        name="schema-swagger-ui",
    ),
    re_path(
        r"^redoc/$",
        login_required(
            schema_view.with_ui("redoc", cache_timeout=0), login_url=_docs_login
        ),
        name="schema-redoc",
    ),
]


#
# Kubernetes liveness & readiness endpoints
#
urlpatterns += [path("healthz", healthz), path("readiness", readiness)]

if settings.DEBUG:
    urlpatterns += staticfiles_urlpatterns()
    if "debug_toolbar" in settings.INSTALLED_APPS:
        import debug_toolbar

        urlpatterns = [path("__debug__/", include(debug_toolbar.urls))] + urlpatterns
