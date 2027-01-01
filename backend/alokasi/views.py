"""Portal publik dan akun pemohon (/portal/)."""

import mimetypes
import os
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from functools import wraps
from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth import views as auth_views
from django.contrib.auth.forms import PasswordResetForm
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Case, Count, F, Prefetch, Q, Sum, When
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy as _lazy
from django.views.decorators.http import require_POST

from alokasi import documents, enums, services
from alokasi.forms import (
    SERVICE_HINTS,
    AllocationApplicationForm,
    ApplicantProfileForm,
    ContactForm,
    DevelopmentReportForm,
    DocumentUploadForm,
    PaymentProofForm,
    PortalLoginForm,
    RegistrationForm,
    ResendActivationForm,
    ServiceApplicationForm,
    ServiceReasonEditForm,
    TrackApplicationForm,
    TransferApplicationForm,
    TransferEditForm,
    UwtCalculatorForm,
    UwtTariffCalculatorForm,
    VerifyCodeForm,
    service_choices,
)
from alokasi.models import (
    Allocation,
    AllocationSettings,
    Application,
    ApplicationDocument,
    ContactMessage,
    DevelopmentReport,
    InfoPage,
    InvestmentSector,
    InvestmentZone,
    Invoice,
    IssuedDocument,
    LandPlot,
    RequirementDocType,
    ServiceCatalog,
    UwtTariff,
    VerificationCriterion,
)
from alokasi.monitoring import report_deadline
from file_operations.errors import FileScanError, FileScanPendingError, FileUnsafeError
from utils import ratelimit
from utils.app_links import officer_home
from utils.client_ip import client_ip
from utils.native import is_native

User = get_user_model()
S = enums.ApplicationStatus
# Batas unggahan dokumen per permohonan (tiap berkas maks. 10 MB).
MAX_DOCUMENTS_PER_APPLICATION = 30


# --------------------------------------------------------------------------
# Utilitas
# --------------------------------------------------------------------------


class ActivationTokenGenerator(PasswordResetTokenGenerator):
    """Token aktivasi sekali pakai: tidak berlaku lagi setelah akun aktif."""

    key_salt = "alokasi.views.ActivationTokenGenerator"

    def _make_hash_value(self, user, timestamp):
        return f"{user.pk}{user.is_active}{user.password}{timestamp}{user.email}"


activation_token = ActivationTokenGenerator()


def _client_ip(request) -> str:
    # Lihat utils.client_ip: hanya hop proxy tepercaya yang dipakai.
    return client_ip(request)


def _absolute_url(request, path: str) -> str:
    """Tautan untuk surel: pakai OFFICER_UI_URL bila diisi (alamat publik)."""
    base = (getattr(settings, "OFFICER_UI_URL", "") or "").rstrip("/")
    return f"{base}{path}" if base else request.build_absolute_uri(path)


def _throttled(request, scope: str, limit: int = 10, window: int = 60) -> bool:
    """Batasi percobaan per alamat IP (masuk, daftar, lupa sandi).

    Dihitung atomik di basis data (utils.ratelimit): ``incr`` DatabaseCache
    adalah get+set, sehingga permintaan serentak bisa melewati batas.
    """
    return ratelimit.throttled(
        f"alokasi:throttle:{scope}:{_client_ip(request)}", limit, window
    )


def _too_many(request):
    return render(request, "alokasi/portal/throttled.html", status=429)


def applicant_required(view):
    """Hanya untuk akun pemohon yang sedang masuk."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            login_url = reverse("portal:login")
            return redirect(
                f"{login_url}?{urlencode({'next': request.get_full_path()})}"
            )
        applicant = getattr(request.user, "pemohon", None)
        if applicant is None:
            return render(request, "alokasi/portal/not_applicant.html", status=403)
        request.applicant = applicant
        return view(request, *args, **kwargs)

    # Aplikasi HP menyembunyikan tautan ke halaman ini dari akun petugas.
    wrapper.applicant_only = True
    return wrapper


# Tipe yang aman disajikan inline; lainnya (mis. .html/.svg hasil unggahan)
# dipaksa unduh agar tidak dieksekusi sebagai konten aktif di domain portal.
INLINE_SAFE_CONTENT_TYPES = {
    "image/avif",
    "image/gif",
    "image/jpeg",
    "image/png",
    "image/webp",
}


def serve_file(fieldfile, *, inline=False, filename=None):
    if not fieldfile:
        raise Http404
    try:
        handle = fieldfile.open("rb")
    except FileNotFoundError:
        raise Http404
    except FileScanPendingError:
        return HttpResponse(_("Berkas masih menunggu pemindaian virus."), status=403)
    except (FileUnsafeError, FileScanError):
        return HttpResponse(_("Berkas tidak aman untuk diunduh."), status=403)
    name = filename or os.path.basename(fieldfile.name)
    content_type = mimetypes.guess_type(name)[0] or "application/octet-stream"
    inline = inline and content_type in INLINE_SAFE_CONTENT_TYPES
    response = FileResponse(
        handle, as_attachment=not inline, filename=name, content_type=content_type
    )
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    return response


def _paginate(request, queryset, per_page=20):
    return Paginator(queryset, per_page).get_page(request.GET.get("page"))


def _form_errors(error: ValidationError) -> list[str]:
    return list(error.messages)


# --------------------------------------------------------------------------
# Halaman publik
# --------------------------------------------------------------------------


def _light_lots(area: dict) -> list[dict]:
    """Data lot untuk skrip halaman (label, simulasi IPL), tanpa bentuk bidang."""
    return [
        {key: value for key, value in lot.items() if key != "d"} for lot in area["lots"]
    ]


def home(request):
    from kawasan.public_views import home_data
    from kawasan.services import held_plots

    area = home_data()
    plots = LandPlot.objects.filter(is_published=True)
    available = plots.filter(status=enums.PlotStatus.AVAILABLE).exclude(
        pk__in=held_plots()
    )
    stats = available.aggregate(total=Count("pk"), area=Sum("area_m2"))
    by_type = {
        row["allocation_type"]: row["n"]
        for row in available.values("allocation_type").annotate(n=Count("pk"))
    }
    context = {
        "stats": stats,
        "allocated_count": plots.filter(status=enums.PlotStatus.ALLOCATED).count(),
        "allocation_types": [
            (value, label, by_type.get(value, 0))
            for value, label in enums.AllocationType.choices
        ],
        "announcements": InfoPage.objects.filter(
            is_published=True, category=enums.InfoCategory.ANNOUNCEMENT
        ).order_by("-published_at")[:5],
        "pinned": InfoPage.objects.filter(is_published=True, is_pinned=True).order_by(
            "-published_at"
        )[:3],
        "tutorials": InfoPage.objects.filter(
            is_published=True, category=enums.InfoCategory.TUTORIAL
        )[:3],
        "latest_plots": available.order_by("-created_at")[:6],
        "area": area,
        "area_lots": _light_lots(area),
    }
    return render(request, "alokasi/portal/home.html", context)


def _status_filter(status: str) -> Q:
    """Saringan status daftar lahan; lot kawasan yang sudah dipesan ikut
    "Dalam proses permohonan" walau lahannya sendiri belum ditandai."""
    from kawasan.enums import PublicStatus
    from kawasan.services import held_plots

    held = held_plots()
    if status == enums.PlotStatus.AVAILABLE:
        return Q(status=status) & ~Q(pk__in=held)
    if status == enums.PlotStatus.RESERVED:
        taken = [pk for pk, value in held.items() if value != PublicStatus.INFO]
        return Q(status=status) | Q(pk__in=taken)
    return Q(status=status)


# Urutan daftar lahan: kode -> kolom pengurut.
PLOT_ORDERS = {
    "": (_lazy("Kode lahan"), ("code",)),
    "unggulan": (_lazy("Unggulan"), ("-is_featured", "code")),
    "luas-desc": (_lazy("Luas terbesar"), ("-area_m2", "code")),
    "luas-asc": (_lazy("Luas terkecil"), ("area_m2", "code")),
    "tarif-asc": (_lazy("Tarif termurah"), ("rate", "code")),
}
# Saringan "Filter lainnya" pada daftar lahan (dibuka otomatis bila terpakai).
MORE_PLOT_FILTERS = (
    "jenis",
    "kecamatan",
    "kawasan",
    "min",
    "max",
    "siap",
    "dokumen",
    "simpan",
)


def _hectares(value: str) -> Decimal | None:
    """Luas (ha) dari kotak filter; "1,5" dan "1.5" sama-sama diterima."""
    try:
        number = Decimal(value.replace(",", "."))
    except InvalidOperation:
        return None
    return number if number.is_finite() and 0 <= number < 10**9 else None


# Saringan yang cukup dicentang/dipilih: (kunci, nilai) -> syarat.
SIMPLE_OFFER_FILTERS = {
    ("skema", "sewa"): Q(offer_lease=True),
    ("skema", "alokasi"): Q(offer_allocation=True),
    ("siap", "1"): Q(land_preparation_done=True),
    ("dokumen", "1"): Q(has_technical_documents=True),
}


def _filter_offer(plots, filters, applicant):
    """Saringan penawaran: skema, sektor, kawasan, luas, kesiapan, tersimpan."""
    for (key, value), condition in SIMPLE_OFFER_FILTERS.items():
        if filters[key] == value:
            plots = plots.filter(condition)
    if filters["sektor"]:
        plots = plots.filter(
            sector__slug__in=filters["sektor"].split(","), sector__is_active=True
        )
    if filters["kawasan"]:
        plots = plots.filter(zone__slug=filters["kawasan"], zone__is_published=True)
    for key, lookup in (("min", "area_m2__gte"), ("max", "area_m2__lte")):
        area = _hectares(filters[key])
        if area is None:
            filters[key] = ""
        else:
            plots = plots.filter(**{lookup: area * 10000})
    if applicant is None:
        filters["simpan"] = ""
    elif filters["simpan"]:
        plots = plots.filter(pk__in=applicant.saved_plots.values("plot"))
    return plots


def _plot_queryset(request):
    plots = LandPlot.objects.filter(is_published=True).exclude(
        status=enums.PlotStatus.CLOSED
    )
    filters = {
        key: request.GET.get(key, "").strip()
        for key in ("q", "status", "skema", "sektor", "urut", *MORE_PLOT_FILTERS)
    }
    # Tiap kata dicari terpisah: "industri galang" menemukan lahan industri
    # di Kecamatan Galang.
    for word in filters["q"].split()[:8]:
        plots = plots.filter(
            Q(code__icontains=word)
            | Q(name__icontains=word)
            | Q(village__icontains=word)
            | Q(district__icontains=word)
            | Q(intended_use__icontains=word)
            | Q(zoning__icontains=word)
            | Q(sector__name__icontains=word, sector__is_active=True)
            | Q(zone__name__icontains=word, zone__is_published=True)
        )
    if filters["jenis"] in enums.AllocationType.values:
        plots = plots.filter(allocation_type=filters["jenis"])
    if filters["status"] in enums.PlotStatus.values:
        plots = plots.filter(_status_filter(filters["status"]))
    if filters["kecamatan"]:
        plots = plots.filter(district=filters["kecamatan"])
    return _filter_offer(plots, filters, _applicant_of(request)), filters


def _applicant_of(request):
    if not request.user.is_authenticated:
        return None
    return getattr(request.user, "pemohon", None)


def _ordered_plots(plots, filters):
    """Urutkan daftar lahan; tarif mengikuti skema yang sedang disaring."""
    rate = F("lease_rate_per_m2_year")
    uwt = F("uwt_rate_per_m2_year")
    if filters["skema"] == "alokasi":
        rate = uwt
    elif filters["skema"] != "sewa":
        rate = Case(When(offer_lease=True, then=rate), default=uwt)
    if filters["urut"] not in PLOT_ORDERS:
        filters["urut"] = ""
    return plots.annotate(rate=rate).order_by(*PLOT_ORDERS[filters["urut"]][1])


def plot_list(request):
    """Satu-satunya daftar lahan portal: cari, saring, urutkan, simpan, dan
    bandingkan. Petanya satu juga: Peta Kawasan."""
    plots, filters = _plot_queryset(request)
    plots = _ordered_plots(plots, filters).select_related("sector", "zone")
    districts = (
        LandPlot.objects.filter(is_published=True)
        .exclude(district="")
        .values_list("district", flat=True)
        .distinct()
        .order_by("district")
    )
    query = request.GET.copy()
    query.pop("page", None)
    applicant = _applicant_of(request)
    context = {
        "page": _paginate(request, plots),
        "filters": filters,
        "sectors": InvestmentSector.objects.filter(is_active=True),
        "zones": InvestmentZone.objects.filter(is_published=True),
        "districts": districts,
        "allocation_types": enums.AllocationType.choices,
        "statuses": [
            s for s in enums.PlotStatus.choices if s[0] != enums.PlotStatus.CLOSED
        ],
        "orders": [(key, label) for key, (label, _columns) in PLOT_ORDERS.items()],
        "more_active": sum(bool(filters[key]) for key in MORE_PLOT_FILTERS),
        "is_applicant": applicant is not None,
        "saved_codes": (
            set(applicant.saved_plots.values_list("plot__code", flat=True))
            if applicant
            else set()
        ),
        # Aplikasi HP membaca tabel ini; tombol peramban tidak ikut.
        "native": is_native(request),
        "querystring": query.urlencode(),
    }
    return render(request, "alokasi/portal/plot_list.html", context)


def plot_detail(request, code):
    plot = get_object_or_404(
        LandPlot.objects.select_related("sector", "zone"), code=code, is_published=True
    )
    config = AllocationSettings.load()
    own_application = None
    applicant = (
        getattr(request.user, "pemohon", None)
        if request.user.is_authenticated
        else None
    )
    own_investment = None
    is_saved = False
    if applicant:
        own_application = (
            applicant.applications.filter(plot=plot)
            .exclude(status__in=enums.FINAL_STATUSES)
            .first()
        )
        own_investment = (
            applicant.investment_requests.filter(plots=plot)
            .exclude(status__in=enums.INVESTMENT_FINAL_STATUSES)
            .first()
        )
        is_saved = applicant.saved_plots.filter(plot=plot).exists()
    sim_schemes = []
    if plot.offer_lease and plot.lease_rate_per_m2_year:
        sim_schemes.append(("sewa", _("Sewa")))
    if plot.offer_allocation and plot.uwt_rate_per_m2_year:
        sim_schemes.append(("alokasi", _("Alokasi (UWT)")))
    context = {
        "plot": plot,
        "config": config,
        "geometry": plot.geometry.geojson if plot.geometry else "",
        "requirements": RequirementDocType.objects.filter(
            is_active=True, service_type=enums.ServiceType.ALLOCATION
        ).filter(Q(allocation_type="") | Q(allocation_type=plot.allocation_type)),
        "own_application": own_application,
        "own_investment": own_investment,
        "is_saved": is_saved,
        "sim_schemes": sim_schemes,
        "is_applicant": applicant is not None,
    }
    from kawasan.enums import LOI_OPEN_STATUSES, PublicStatus
    from kawasan.public_views import directions_url, lot_public_info
    from kawasan.services import held_plots, plot_badge

    context["kawasan"] = kawasan = lot_public_info(plot)
    context["map_status"] = plot_badge(plot, held_plots())[0]
    # Tombol pengajuan mengikuti peta kawasan: lot yang sudah dipesan tidak
    # menawarkan pengajuan baru walau lahannya sendiri masih "Tersedia".
    context["can_interest"] = bool(
        plot.is_available and plot.schemes and (not kawasan or kawasan["loi_open"])
    )
    context["can_apply"] = plot.is_open_for_application and (
        not kawasan or kawasan["status"] in (*LOI_OPEN_STATUSES, PublicStatus.INFO)
    )
    context["directions"] = directions_url(plot)
    return render(request, "alokasi/portal/plot_detail.html", context)


def plot_photo(request, code):
    plot = get_object_or_404(LandPlot, code=code, is_published=True)
    return serve_file(plot.photo, inline=True)


def services_page(request):
    requirements = RequirementDocType.objects.filter(is_active=True)
    grouped = []
    for service_value, service_label in enums.ServiceType.choices:
        docs = [d for d in requirements if d.service_type == service_value]
        grouped.append((service_value, service_label, docs))
    context = {
        "config": AllocationSettings.load(),
        "requirements": grouped,
        "allocation_types": enums.AllocationType.choices,
        "criteria": VerificationCriterion.objects.filter(is_active=True),
        "procedures": InfoPage.objects.filter(
            is_published=True, category=enums.InfoCategory.PROCEDURE
        ),
    }
    return render(request, "alokasi/portal/services.html", context)


def service_catalog(request):
    """Katalog layanan terstruktur (ala LMS): daftar per kelompok."""
    entries = ServiceCatalog.objects.filter(is_active=True)
    grouped = [
        (value, label, list(entries.filter(category=value)))
        for value, label in ServiceCatalog.Category.choices
        if entries.filter(category=value).exists()
    ]
    return render(
        request,
        "alokasi/portal/service_catalog.html",
        {"grouped": grouped},
    )


def _download_forms():
    return InfoPage.objects.filter(
        is_published=True, category=enums.InfoCategory.DOWNLOAD
    ).exclude(attachment="")


def service_catalog_detail(request, slug):
    entry = get_object_or_404(ServiceCatalog, slug=slug, is_active=True)
    return render(
        request,
        "alokasi/portal/service_catalog_detail.html",
        {
            "entry": entry,
            "requirements": entry.requirement_docs,
            "forms": _download_forms().filter(Q(service=entry) | Q(service=None)),
            "config": AllocationSettings.load(),
        },
    )


def forms_page(request):
    """Formulir permohonan per jenis pelayanan (unduhan berlampiran)."""
    pages = list(_download_forms().select_related("service"))
    groups = {}
    for page in pages:
        key = page.service_id or 0
        label = page.service.name if page.service_id else _("Semua pelayanan")
        groups.setdefault(key, {"label": label, "items": []})["items"].append(page)
    general = groups.pop(0, None)
    ordered = sorted(groups.values(), key=lambda g: g["label"].lower())
    if general:
        ordered.append(general)
    return render(
        request,
        "alokasi/portal/forms.html",
        {"groups": ordered, "total": len(pages)},
    )


def open_winners(request):
    """Pemenang alokasi terbuka: hasil lelang/seleksi atas lahan alokasi."""
    from asetlahan.enums import BidStatus, TenderStatus
    from asetlahan.models import Bid, ModuleSettings, Tender

    config = AllocationSettings.load()
    tenders = Tender.objects.none()
    # Gerbang yang sama dengan halaman publik lain: modul lelang harus aktif
    # (seperti tender_list/tender_detail) dan lahannya harus terbit (seperti
    # plot_detail). Lahan yang ditarik petugas tidak boleh tampil di sini.
    if config.publish_open_winners and ModuleSettings.load().enable_tender:
        tenders = (
            Tender.objects.filter(
                status=TenderStatus.AWARDED,
                winner__isnull=False,
                alokasi_plot__isnull=False,
                alokasi_plot__is_published=True,
            )
            .select_related("alokasi_plot", "winner")
            .prefetch_related(
                Prefetch(
                    "bids",
                    queryset=Bid.objects.exclude(
                        status=BidStatus.DISQUALIFIED
                    ).order_by("-amount", "pk"),
                    to_attr="public_bids",
                )
            )
            .order_by("-awarded_on", "-pk")
        )
    # Dipaginasi di basis data: hanya tender & penawaran halaman ini yang dimuat.
    page = _paginate(request, tenders)
    return render(
        request,
        "alokasi/portal/open_winners.html",
        {"page": page, "config": config},
    )


def contact(request):
    """Kontak Kami: formulir pesan + jam layanan, WhatsApp, dan media sosial."""
    config = AllocationSettings.load()
    form = ContactForm(request.POST or None)
    if request.method == "POST":
        if _throttled(request, "kontak", limit=5, window=600):
            return _too_many(request)
        if form.is_valid():
            data = form.cleaned_data
            if not data.get("website"):
                message = ContactMessage.objects.create(
                    name=data["name"],
                    email=data["email"],
                    phone=data["phone"],
                    subject=data["subject"],
                    body=data["body"],
                    ip_address=_client_ip(request) or None,
                )
                if config.contact_email:
                    transaction.on_commit(
                        lambda: services.send_email(
                            [config.contact_email],
                            _("Pesan Kontak Kami: %s") % message.subject,
                            _(
                                "Dari: %(name)s <%(email)s>, %(phone)s\n\n%(body)s\n\n"
                                "Tangani di panel petugas: %(url)s"
                            )
                            % {
                                "name": message.name,
                                "email": message.email,
                                "phone": message.phone,
                                "body": message.body,
                                "url": (
                                    (settings.OFFICER_UI_URL or "").rstrip("/")
                                    + reverse(
                                        "admin:alokasi_contactmessage_change",
                                        args=[message.pk],
                                    )
                                ),
                            },
                        )
                    )
            messages.success(
                request,
                _("Pesan terkirim. Petugas akan membalas ke surel Anda."),
            )
            return redirect("portal:contact")
    return render(
        request, "alokasi/portal/contact.html", {"form": form, "config": config}
    )


def uwt_calculator(request):
    """Simulasi biaya UWT; murni hitungan, tidak menyimpan data.

    Dua cara: per lahan portal (bawaan) atau per wilayah & peruntukan dengan
    jenis pengurusan (baru/perpanjangan/pembaruan) dan denda keterlambatan.
    """
    config = AllocationSettings.load()
    has_tariffs = UwtTariff.objects.filter(
        is_active=True, region__is_active=True
    ).exists()
    if request.GET.get("mode") == "wilayah" and has_tariffs:
        tariff_form = UwtTariffCalculatorForm(
            request.GET if "w-region" in request.GET else None, prefix="w"
        )
        result = None
        if tariff_form.is_bound and tariff_form.is_valid():
            result = services.uwt_simulation(
                tariff_form.cleaned_data["tariff"],
                tariff_form.cleaned_data["area_m2"],
                tariff_form.cleaned_data.get("end_date"),
                config=config,
            )
        return render(
            request,
            "alokasi/portal/calculator.html",
            {
                "mode": "wilayah",
                "form": tariff_form,
                "tariff_result": result,
                "config": config,
                "has_tariffs": has_tariffs,
            },
        )
    data = request.GET
    plot_id = data.get("plot", "")
    if plot_id and not data.get("area_m2") and not data.get("years"):
        # Baru memilih lahan: prapisi luas & jangka dari lahan tersebut tanpa
        # menampilkan galat "wajib diisi".
        plot = (
            LandPlot.objects.filter(pk=plot_id, is_published=True).first()
            if plot_id.isdigit()
            else None
        )
        initial = (
            {
                "plot": plot,
                "area_m2": plot.area_m2,
                "years": plot.effective_term_years,
            }
            if plot
            else {}
        )
        form = UwtCalculatorForm(initial=initial)
    else:
        # Hanya parameter kalkulator per lahan yang membuat formulir terisi
        # (mis. ``?mode=wilayah`` tanpa tarif tidak menampilkan galat).
        bound = any(data.get(key) for key in ("plot", "area_m2", "years"))
        form = UwtCalculatorForm(data if bound else None)
    result = None
    if form.is_bound and form.is_valid():
        plot = form.cleaned_data["plot"]
        area = form.cleaned_data["area_m2"]
        years = form.cleaned_data["years"]
        total = (area * plot.uwt_rate_per_m2_year * years).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP
        )
        result = {
            "plot": plot,
            "area_m2": area,
            "years": years,
            "rate": plot.uwt_rate_per_m2_year,
            "uwt_total": total,
            "admin_fee": config.allocation_admin_fee,
            "grand_total": (total + config.allocation_admin_fee).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            ),
        }
    return render(
        request,
        "alokasi/portal/calculator.html",
        {
            "mode": "lahan",
            "form": form,
            "result": result,
            "config": config,
            "has_tariffs": has_tariffs,
        },
    )


def track_application(request):
    """Lacak permohonan alokasi atau LoI: nomor + PIN, tanpa login."""
    from kawasan.public_views import find_tracked_investment, tracked_context

    form = TrackApplicationForm(
        request.POST or None, initial={"number": request.GET.get("nomor", "")[:32]}
    )
    context = {"form": form, "application": None, "investment": None}
    if request.method == "POST" and form.is_valid():
        if _throttled(request, "lacak", limit=10, window=60):
            return _too_many(request)
        number = form.cleaned_data["number"].strip()
        pin = form.cleaned_data["pin"].strip()
        application = (
            Application.objects.filter(number__iexact=number, tracking_pin__iexact=pin)
            .exclude(tracking_pin="")
            .select_related("plot", "source_allocation__plot")
            .first()
        )
        investment = None if application else find_tracked_investment(number, pin)
        if application is not None:
            # Rincian hanya nomor, layanan, status, dan riwayat, tanpa data
            # pribadi pemohon.
            context["application"] = application
            context["public_events"] = list(
                application.events.order_by("created_at", "pk")
            )
        elif investment is not None:
            context.update(tracked_context(investment))
        else:
            form.add_error(None, _("Nomor atau PIN pelacakan tidak cocok."))
    return render(request, "alokasi/portal/track.html", context)


def official_sources_page(request):
    """Pernyataan status tidak resmi + tautan ke sumber informasi pemerintah."""
    from utils.official_sources import official_sources

    return render(
        request,
        "alokasi/portal/official_sources.html",
        {"source_groups": official_sources()},
    )


def help_page(request):
    """Halaman bantuan: tanya jawab, regulasi, tutorial, dan kontak."""
    return render(
        request,
        "alokasi/portal/help.html",
        {
            "faqs": InfoPage.objects.filter(
                is_published=True, category=enums.InfoCategory.FAQ
            ),
            "regulations": InfoPage.objects.filter(
                is_published=True, category=enums.InfoCategory.REGULATION
            ),
            "tutorials": InfoPage.objects.filter(
                is_published=True, category=enums.InfoCategory.TUTORIAL
            ),
            "guides": InfoPage.objects.filter(
                is_published=True, category=enums.InfoCategory.GUIDE
            ),
            "config": AllocationSettings.load(),
        },
    )


def info_index(request, category=None):
    pages = InfoPage.objects.filter(is_published=True)
    if category is not None:
        if category not in enums.InfoCategory.values:
            raise Http404
        pages = pages.filter(category=category)
    q = request.GET.get("q", "").strip()
    if q:
        pages = pages.filter(
            Q(title__icontains=q) | Q(summary__icontains=q) | Q(body__icontains=q)
        )
    counts = dict(
        InfoPage.objects.filter(is_published=True)
        .values_list("category")
        .annotate(n=Count("pk"))
    )
    context = {
        "page": _paginate(request, pages),
        "category": category,
        "category_label": (
            enums.InfoCategory(category).label if category else _("Semua informasi")
        ),
        "categories": [
            (v, label, counts.get(v, 0)) for v, label in enums.InfoCategory.choices
        ],
        "q": q,
        "querystring": urlencode({"q": q}) if q else "",
    }
    return render(request, "alokasi/portal/info_list.html", context)


def info_detail(request, slug):
    page = get_object_or_404(InfoPage, slug=slug, is_published=True)
    InfoPage.objects.filter(pk=page.pk).update(view_count=F("view_count") + 1)
    page.view_count += 1
    related = InfoPage.objects.filter(
        is_published=True, category=page.category
    ).exclude(pk=page.pk)[:5]
    return render(
        request, "alokasi/portal/info_detail.html", {"item": page, "related": related}
    )


def info_attachment(request, slug):
    page = get_object_or_404(InfoPage, slug=slug, is_published=True)
    return serve_file(page.attachment)


def info_image(request, slug):
    page = get_object_or_404(InfoPage, slug=slug, is_published=True)
    if not page.image:
        raise Http404
    return serve_file(page.image, inline=True)


def _other_document_url(token) -> str | None:
    """Halaman keaslian untuk kode milik modul lain: dokumen bertanda tangan
    elektronik atau surat keluar."""
    from dokumen.enums import SigningStatus
    from dokumen.models import SigningDocument
    from persuratan.enums import Status as LetterStatus
    from persuratan.models import Letter

    signed = SigningDocument.objects.filter(verify_token=token)
    if signed.exclude(status=SigningStatus.DRAFT).exists():
        return reverse("dokumen_portal:verify_token", args=[token])
    if Letter.objects.filter(
        verify_token=token, status=LetterStatus.PUBLISHED
    ).exists():
        return reverse("persuratan-verify", args=[token])
    return None


def verify_document(request, token=None):
    """Satu pintu cek keaslian: dokumen alokasi, dokumen bertanda tangan
    elektronik, dan surat keluar memakai kotak kode yang sama."""
    document = None
    form = VerifyCodeForm(request.GET or None)
    if token is None and form.is_valid():
        token = form.cleaned_data["code"]
    searched = token is not None
    if token is not None:
        document = (
            IssuedDocument.objects.select_related(
                "allocation", "allocation__plot", "application", "replaced_by"
            )
            .filter(token=token)
            .first()
        )
        other = None if document else _other_document_url(token)
        if other:
            return redirect(other)
    # Setelah peralihan hak, KPT/PPT (atau IPH) sebelumnya tetap terdaftar
    # tetapi tidak lagi menunjukkan pemegang hak yang berlaku.
    transfer = None
    if document is not None:
        transfer = (
            IssuedDocument.objects.filter(
                allocation=document.allocation,
                kind="iph",
                issued_at__gt=document.issued_at,
            )
            .order_by("-issued_at")
            .first()
        )
    return render(
        request,
        "alokasi/portal/verify.html",
        {
            "form": form,
            "document": document,
            "searched": searched,
            "transfer": transfer,
        },
        status=404 if searched and document is None else 200,
    )


# --------------------------------------------------------------------------
# Akun
# --------------------------------------------------------------------------


def _send_activation(request, user) -> None:
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    url = _absolute_url(
        request,
        reverse("portal:activate", args=[uid, activation_token.make_token(user)]),
    )
    services.send_email(
        [user.email],
        _("Aktivasi akun portal alokasi lahan"),
        _(
            "Terima kasih telah mendaftar.\n\nAktifkan akun Anda melalui tautan berikut "
            "(berlaku 3 hari):\n%(url)s\n\nAbaikan surel ini bila Anda tidak mendaftar."
        )
        % {"url": url},
    )


@transaction.atomic
def create_account(form, *, investor: bool = False):
    """Akun pemohon nonaktif dari formulir pendaftaran yang sudah valid; aktif
    setelah tautan di surel dibuka."""
    email = form.cleaned_data["email"]
    user = User(
        username=email,
        email=email,
        first_name=form.cleaned_data["pic_name"][:150],
        is_active=False,
    )
    user.set_password(form.cleaned_data["password1"])
    user.save()
    applicant = form.save(commit=False)
    applicant.user = user
    applicant.is_investor = investor
    applicant.save()
    form.save_m2m()
    return applicant


def register(request, investor=False):
    if request.user.is_authenticated and hasattr(request.user, "pemohon"):
        return redirect("portal:dashboard")
    form = RegistrationForm(request.POST or None, investor=investor)
    if request.method == "POST":
        if _throttled(request, "register", limit=5, window=300):
            return _too_many(request)
        if form.is_valid():
            user = create_account(form, investor=investor).user
            _send_activation(request, user)
            return render(
                request, "alokasi/portal/register_done.html", {"email": user.email}
            )
    return render(
        request, "alokasi/portal/register.html", {"form": form, "investor": investor}
    )


def activate(request, uidb64, token):
    try:
        user = User.objects.get(pk=force_str(urlsafe_base64_decode(uidb64)))
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None
    if (
        user is not None
        and hasattr(user, "pemohon")
        and not user.pemohon.email_activation_closed
        and activation_token.check_token(user, token)
    ):
        if request.method != "POST":
            # GET hanya menampilkan konfirmasi: pemindai tautan surel yang
            # membuka tautan otomatis tidak boleh mengaktifkan akun.
            return render(request, "alokasi/portal/activation_confirm.html")
        user.is_active = True
        user.save(update_fields=["is_active"])
        messages.success(request, _("Akun berhasil diaktifkan. Silakan masuk."))
        return redirect("portal:login")
    return render(request, "alokasi/portal/activation_invalid.html", status=400)


def resend_activation(request):
    form = ResendActivationForm(request.POST or None)
    if request.method == "POST":
        if _throttled(request, "resend", limit=3, window=300):
            return _too_many(request)
        if form.is_valid():
            user = User.objects.filter(
                email__iexact=form.cleaned_data["email"],
                is_active=False,
                pemohon__isnull=False,
                # Akun yang dinonaktifkan petugas tidak dikirimi tautan aktivasi.
                pemohon__email_activation_closed=False,
            ).first()
            if user:
                _send_activation(request, user)
            # Jawaban sama untuk surel terdaftar maupun tidak (cegah enumerasi akun).
            return render(
                request,
                "alokasi/portal/register_done.html",
                {"email": form.cleaned_data["email"]},
            )
    return render(request, "alokasi/portal/resend_activation.html", {"form": form})


class PortalLoginView(auth_views.LoginView):
    template_name = "alokasi/portal/login.html"
    authentication_form = PortalLoginForm
    redirect_authenticated_user = False

    def get(self, request, *args, **kwargs):
        user = request.user
        if user.is_authenticated and (
            hasattr(user, "pemohon") or officer_home(user) is not None
        ):
            return redirect(self.get_success_url())
        return super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        if _throttled(request, "login", limit=10, window=60):
            return _too_many(request)
        return super().post(request, *args, **kwargs)

    def get_success_url(self):
        """Pemohon ke halaman yang diminta atau dasbornya; petugas ke aplikasi
        petugas (halaman pemohon di portal bukan untuk petugas)."""
        target = self.get_redirect_url()
        user = self.request.user
        if hasattr(user, "pemohon"):
            return target or reverse("portal:dashboard")
        if target and not target.startswith(reverse("portal:home")):
            return target
        return officer_home(user) or reverse("portal:home")


def logout_view(request):
    from django.contrib.auth import logout

    if request.method != "POST":
        # Keluar hanya lewat formulir (CSRF). Alamat yang diketik langsung
        # diarahkan kembali, bukan halaman 405 kosong.
        return redirect("portal:home")
    logout(request)
    messages.info(request, _("Anda sudah keluar."))
    return redirect("portal:home")


class ApplicantPasswordResetForm(PasswordResetForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Samakan istilah dengan halaman masuk dan pendaftaran portal.
        self.fields["email"].label = "Surel"

    def get_users(self, email):
        return (user for user in super().get_users(email) if hasattr(user, "pemohon"))


class PortalPasswordResetView(auth_views.PasswordResetView):
    form_class = ApplicantPasswordResetForm
    template_name = "alokasi/portal/password_reset.html"
    email_template_name = "alokasi/portal/email/password_reset.txt"
    subject_template_name = "alokasi/portal/email/password_reset_subject.txt"
    success_url = reverse_lazy("portal:password_reset_done")

    def form_valid(self, form):
        self.extra_email_context = {
            "site_base": (getattr(settings, "OFFICER_UI_URL", "") or "").rstrip("/")
        }
        return super().form_valid(form)

    def post(self, request, *args, **kwargs):
        if _throttled(request, "reset", limit=5, window=300):
            return _too_many(request)
        return super().post(request, *args, **kwargs)


class PortalPasswordResetDoneView(auth_views.PasswordResetDoneView):
    template_name = "alokasi/portal/password_reset_done.html"


class PortalPasswordResetConfirmView(auth_views.PasswordResetConfirmView):
    template_name = "alokasi/portal/password_reset_confirm.html"
    success_url = reverse_lazy("portal:password_reset_complete")


class PortalPasswordResetCompleteView(auth_views.PasswordResetCompleteView):
    template_name = "alokasi/portal/password_reset_complete.html"


class PortalPasswordChangeView(auth_views.PasswordChangeView):
    template_name = "alokasi/portal/password_change.html"
    success_url = reverse_lazy("portal:dashboard")

    def form_valid(self, form):
        messages.success(self.request, _("Kata sandi berhasil diubah."))
        return super().form_valid(form)


password_change = applicant_required(PortalPasswordChangeView.as_view())


# --------------------------------------------------------------------------
# Dasbor pemohon
# --------------------------------------------------------------------------


def _report_due(allocation: Allocation, config: AllocationSettings) -> bool:
    if allocation.status != enums.AllocationStatus.ACTIVE:
        return False
    last = allocation.last_report_date or allocation.start_date
    return timezone.localdate() >= report_deadline(last, config.report_interval_months)


def _own_lots(requests) -> dict:
    """Lembar peta kawasan dengan lot permintaan berjalan ditonjolkan."""
    from kawasan.public_views import home_data

    codes = {plot.code for r in requests for plot in r.plots.all()}
    area = home_data() if codes else {"lots": []}
    own = codes & {lot["code"] for lot in area["lots"]}
    if not own:
        return {}
    return {"area": area, "area_lots": _light_lots(area), "own_codes": own}


@applicant_required
def dashboard(request):
    from alokasi.investment_views import investment_summary, recommended_plots
    from dokumen.views import portal_summary

    applicant = request.applicant
    config = AllocationSettings.load()
    allocations = list(
        applicant.allocations.select_related("plot").order_by("-issued_date")
    )
    for allocation in allocations:
        allocation.report_due = _report_due(allocation, config)
    context = {
        "applicant": applicant,
        "applications": applicant.applications.select_related(
            "plot", "source_allocation"
        )[:50],
        "incoming_transfers": applicant.incoming_transfers.exclude(
            status=S.DRAFT
        ).select_related("source_allocation"),
        "allocations": allocations,
        "open_invoices": Invoice.objects.filter(
            application__applicant=applicant,
            status__in=(enums.InvoiceStatus.UNPAID, enums.InvoiceStatus.PROOF_UPLOADED),
        ).select_related("application"),
        "config": config,
        **investment_summary(applicant),
        "dokumen": portal_summary(applicant, request.user),
    }
    if applicant.is_investor:
        context["recommended"] = recommended_plots(applicant, context["saved_codes"])
        context["interest_sectors"] = applicant.interest_sectors.filter(is_active=True)
        context["running_requests"] = running = [
            r for r in context["investment_requests"] if not r.is_final
        ]
        context.update(_own_lots(running))
        return render(request, "alokasi/portal/dashboard_investor.html", context)
    return render(request, "alokasi/portal/dashboard.html", context)


@applicant_required
def profile(request):
    applicant = request.applicant
    identity_locked = Application.objects.filter(
        Q(applicant=applicant) | Q(recipient=applicant),
        status__in=enums.IDENTITY_LOCK_STATUSES,
    ).exists()
    form = ApplicantProfileForm(
        request.POST or None, instance=applicant, identity_locked=identity_locked
    )
    if request.method == "POST" and form.is_valid():
        applicant = form.save()
        user = applicant.user
        user.first_name = applicant.pic_name[:150]
        user.save(update_fields=["first_name"])
        messages.success(request, _("Profil disimpan."))
        return redirect("portal:dashboard")
    return render(request, "alokasi/portal/profile.html", {"form": form})


# --------------------------------------------------------------------------
# Permohonan
# --------------------------------------------------------------------------


def _own_application(request, number, *, allow_recipient=False) -> Application:
    application = get_object_or_404(
        Application.objects.select_related(
            "plot", "applicant", "recipient", "source_allocation"
        ),
        number=number,
    )
    applicant = request.applicant
    if application.applicant_id == applicant.pk:
        return application
    if (
        allow_recipient
        and application.recipient_id == applicant.pk
        and application.status != S.DRAFT
    ):
        return application
    raise Http404


@applicant_required
@require_POST
def application_create(request, code):
    from kawasan.enums import PublicStatus
    from kawasan.services import held_plots

    plot = get_object_or_404(LandPlot, code=code, is_published=True)
    if held_plots().get(plot.pk, PublicStatus.INFO) != PublicStatus.INFO:
        messages.error(request, _("Lot ini sudah dipesan dalam kerja sama kawasan."))
        return redirect("portal:plot_detail", code=code)
    try:
        application = services.create_allocation_application(request.applicant, plot)
    except ValidationError as error:
        for message in _form_errors(error):
            messages.error(request, message)
        return redirect("portal:plot_detail", code=code)
    messages.success(
        request, _("Draf permohonan dibuat. Lengkapi data dan dokumen, lalu ajukan.")
    )
    return redirect("portal:application_detail", number=application.number)


@applicant_required
def application_detail(request, number):
    application = _own_application(request, number, allow_recipient=True)
    is_owner = application.applicant_id == request.applicant.pk
    upload_form = None
    if is_owner and application.is_editable:
        upload_form = DocumentUploadForm(application=application)
    invoices = list(application.invoices.all())
    context = {
        "application": application,
        "is_owner": is_owner,
        # Penerima hak hanya melihat ringkasan peralihan: dokumen persyaratan,
        # tagihan, dan catatan petugas milik pemegang hak tidak ditampilkan.
        "documents": (
            application.documents.select_related("doc_type") if is_owner else []
        ),
        "required_docs": RequirementDocType.for_application(application),
        "missing": (
            application.missing_required_documents() if application.is_editable else []
        ),
        "events": application.events.all(),
        "invoices": invoices if is_owner else [],
        "transfer_in_review": application.is_transfer
        and application.status in (S.SUBMITTED, S.VERIFYING),
        "can_accept": not is_owner
        and application.status in (S.SUBMITTED, S.VERIFYING)
        and application.recipient_accepted_at is None,
        "proof_forms": {
            invoice.pk: PaymentProofForm()
            for invoice in invoices
            if is_owner
            and invoice.status
            in (enums.InvoiceStatus.UNPAID, enums.InvoiceStatus.PROOF_UPLOADED)
        },
        "issued": application.issued_documents.all(),
        "upload_form": upload_form,
        "submission_errors": (
            services.validate_for_submission(application)
            if is_owner and application.is_editable
            else []
        ),
        "can_cancel": is_owner
        and application.status in (S.DRAFT, S.SUBMITTED, S.REVISION),
        "config": AllocationSettings.load(),
    }
    return render(request, "alokasi/portal/application_detail.html", context)


def _lock_application(application) -> Application:
    """Kunci baris permohonan (dalam transaksi) dan muat ulang statusnya, agar
    simpan/unggah tidak menimpa pengajuan yang berjalan bersamaan."""
    return Application.objects.select_for_update().get(pk=application.pk)


@applicant_required
@transaction.atomic
def application_edit(request, number):
    application = _own_application(request, number)
    if request.method == "POST":
        application = _lock_application(application)
    if not application.is_editable:
        messages.error(request, _("Permohonan ini tidak dapat diubah lagi."))
        return redirect("portal:application_detail", number=number)
    if application.is_allocation:
        form_class = AllocationApplicationForm
    elif application.is_transfer:
        form_class = TransferEditForm
    else:
        # Perpanjangan, pembaruan, pecah PL, pengukuran ulang: hanya uraian.
        form_class = ServiceReasonEditForm
    form = form_class(request.POST or None, instance=application)
    if request.method == "POST" and form.is_valid():
        if application.is_transfer and form.recipient.pk == request.applicant.pk:
            form.add_error(
                "recipient_email", _("Penerima hak tidak boleh pemohon sendiri.")
            )
        else:
            form.save()
            messages.success(request, _("Data permohonan disimpan."))
            return redirect("portal:application_detail", number=number)
    return render(
        request,
        "alokasi/portal/application_edit.html",
        {"application": application, "form": form},
    )


@applicant_required
@require_POST
@transaction.atomic
def document_upload(request, number):
    application = _lock_application(_own_application(request, number))
    if not application.is_editable:
        messages.error(
            request, _("Dokumen hanya dapat diunggah pada draf atau saat perbaikan.")
        )
        return redirect("portal:application_detail", number=number)
    if application.documents.count() >= MAX_DOCUMENTS_PER_APPLICATION:
        messages.error(
            request,
            _("Maksimal %d dokumen per permohonan. Hapus dokumen yang tidak perlu.")
            % MAX_DOCUMENTS_PER_APPLICATION,
        )
        return redirect(
            f"{reverse('portal:application_detail', args=[number])}#dokumen"
        )
    form = DocumentUploadForm(request.POST, request.FILES, application=application)
    if form.is_valid():
        form.save()
        messages.success(request, _("Dokumen diunggah."))
    else:
        for field_errors in form.errors.values():
            for error in field_errors:
                messages.error(request, error)
    return redirect(f"{reverse('portal:application_detail', args=[number])}#dokumen")


@applicant_required
@require_POST
@transaction.atomic
def document_delete(request, number, pk):
    application = _lock_application(_own_application(request, number))
    document = get_object_or_404(ApplicationDocument, pk=pk, application=application)
    if not application.is_editable:
        messages.error(request, _("Dokumen tidak dapat dihapus pada tahap ini."))
    else:
        document.file.delete(save=False)
        document.delete()
        messages.success(request, _("Dokumen dihapus."))
    return redirect(f"{reverse('portal:application_detail', args=[number])}#dokumen")


@applicant_required
def document_download(request, number, pk):
    application = _own_application(request, number)
    document = get_object_or_404(ApplicationDocument, pk=pk, application=application)
    return serve_file(document.file, filename=document.original_name or None)


@applicant_required
@require_POST
def application_submit(request, number):
    application = _own_application(request, number)
    if _throttled(request, "ajukan-permohonan", limit=20, window=3600):
        return _too_many(request)
    try:
        services.submit(application, request.user)
    except ValidationError as error:
        for message in _form_errors(error):
            messages.error(request, message)
    else:
        messages.success(
            request, _("Permohonan diajukan. Status akan dikabarkan melalui surel.")
        )
    return redirect("portal:application_detail", number=number)


@applicant_required
@require_POST
def application_accept_transfer(request, number):
    application = _own_application(request, number, allow_recipient=True)
    try:
        services.accept_transfer(application, request.applicant, request.user)
    except ValidationError as error:
        for message in _form_errors(error):
            messages.error(request, message)
    else:
        messages.success(
            request, _("Terima kasih. Persetujuan Anda atas peralihan ini tercatat.")
        )
    return redirect("portal:application_detail", number=number)


@applicant_required
@require_POST
def application_cancel(request, number):
    application = _own_application(request, number)
    try:
        services.cancel(
            application, request.user, note=request.POST.get("note", "").strip()
        )
    except ValidationError as error:
        for message in _form_errors(error):
            messages.error(request, message)
    else:
        messages.success(request, _("Permohonan dibatalkan."))
    return redirect("portal:application_detail", number=number)


# --------------------------------------------------------------------------
# Tagihan
# --------------------------------------------------------------------------


def _own_invoice(request, number) -> Invoice:
    return get_object_or_404(
        Invoice.objects.select_related("application", "application__applicant"),
        number=number,
        application__applicant=request.applicant,
    )


@applicant_required
def invoice_pdf(request, number):
    invoice = _own_invoice(request, number)
    pdf = documents.invoice_pdf(invoice)
    response = HttpResponse(pdf, content_type="application/pdf")
    response["Content-Disposition"] = (
        f'attachment; filename="tagihan-{invoice.number}.pdf"'
    )
    response["Cache-Control"] = "private, no-store"
    return response


@applicant_required
@require_POST
def invoice_proof_upload(request, number):
    invoice = _own_invoice(request, number)
    form = PaymentProofForm(request.POST, request.FILES, instance=invoice)
    if form.is_valid():
        try:
            services.upload_payment_proof(
                invoice, form.cleaned_data["payment_proof"], request.user
            )
        except ValidationError as error:
            for message in _form_errors(error):
                messages.error(request, message)
        else:
            messages.success(
                request, _("Bukti bayar diunggah dan menunggu verifikasi petugas.")
            )
    else:
        for field_errors in form.errors.values():
            for error in field_errors:
                messages.error(request, error)
    return redirect(
        f"{reverse('portal:application_detail', args=[invoice.application.number])}#tagihan"
    )


@applicant_required
def invoice_proof(request, number):
    invoice = _own_invoice(request, number)
    return serve_file(invoice.payment_proof)


# --------------------------------------------------------------------------
# Dokumen terbit
# --------------------------------------------------------------------------


@applicant_required
def issued_download(request, token):
    document = get_object_or_404(
        IssuedDocument.objects.select_related("application", "allocation"), token=token
    )
    me = request.applicant.pk
    allowed = {
        document.application.applicant_id,
        document.allocation.holder_id,
        document.application.recipient_id,
    }
    if me not in allowed:
        raise Http404
    return serve_file(
        document.file, filename=f"{document.kind.upper()}-{document.number}.pdf"
    )


# --------------------------------------------------------------------------
# Alokasi, pelaporan, peralihan hak
# --------------------------------------------------------------------------


def _own_allocation(request, pk) -> Allocation:
    return get_object_or_404(
        Allocation.objects.select_related("plot", "application", "holder"),
        pk=pk,
        holder=request.applicant,
    )


@applicant_required
def allocation_detail(request, pk):
    return _render_allocation(request, _own_allocation(request, pk))


def _render_allocation(request, allocation, *, development_form=None):
    from dokumen.models import LandUse

    config = AllocationSettings.load()
    land_use = LandUse.objects.filter(allocation=allocation).first()
    is_active = allocation.status == enums.AllocationStatus.ACTIVE
    open_transfer = allocation.transfer_applications.exclude(
        status__in=enums.FINAL_STATUSES
    ).first()
    today = timezone.localdate()
    context = {
        "allocation": allocation,
        "plot": allocation.plot,
        "config": config,
        "geometry": (
            allocation.plot.geometry.geojson if allocation.plot.geometry else ""
        ),
        "issued": allocation.issued_documents.all(),
        "land_use": land_use,
        "land_use_progress": land_use.progress() if land_use else None,
        "permit_records": (
            land_use.records.select_related("permit_type") if land_use else []
        ),
        "development_reports": allocation.development_reports.all(),
        "development_form": (
            (
                development_form
                or DevelopmentReportForm(
                    prefix="progres", initial={"report_date": today}
                )
            )
            if is_active
            else None
        ),
        "is_active": is_active,
        "service_options": [
            (value, label, SERVICE_HINTS.get(value, ""))
            for value, label in service_choices(allocation)
        ],
        "is_idle": allocation.is_idle,
        "has_started": allocation.has_started_development,
        "idle_days_left": (allocation.idle_deadline - today).days,
        "report_due": _report_due(allocation, config),
        "open_transfer": open_transfer,
    }
    return render(request, "alokasi/portal/allocation_detail.html", context)


@applicant_required
@require_POST
def development_report_create(request, pk):
    allocation = _own_allocation(request, pk)
    if allocation.status != enums.AllocationStatus.ACTIVE:
        raise PermissionDenied
    form = DevelopmentReportForm(request.POST, request.FILES, prefix="progres")
    if form.is_valid():
        report = form.save(commit=False)
        report.allocation = allocation
        report.reported_by = request.user
        report.save()
        messages.success(request, _("Laporan progres pembangunan disimpan."))
    else:
        return _render_allocation(request, allocation, development_form=form)
    return redirect(f"{reverse('portal:allocation_detail', args=[pk])}#pembangunan")


@applicant_required
def development_attachment(request, pk, report_pk):
    allocation = _own_allocation(request, pk)
    report = get_object_or_404(DevelopmentReport, pk=report_pk, allocation=allocation)
    return serve_file(report.photo)


@applicant_required
def transfer_create(request, pk):
    allocation = _own_allocation(request, pk)
    form = TransferApplicationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            application = services.create_transfer_application(
                request.applicant,
                allocation,
                form.recipient,
                form.cleaned_data["transfer_reason"],
            )
        except ValidationError as error:
            for message in _form_errors(error):
                form.add_error(None, message)
        else:
            messages.success(
                request,
                _("Draf permohonan peralihan hak dibuat. Unggah dokumen lalu ajukan."),
            )
            return redirect("portal:application_detail", number=application.number)
    return render(
        request,
        "alokasi/portal/transfer_form.html",
        {"allocation": allocation, "form": form},
    )


@applicant_required
def service_create(request, pk):
    """Ajukan layanan atas alokasi sendiri: perpanjangan, pembaruan, pecah
    PL, atau pengukuran ulang (alur permohonan sama dengan peralihan)."""
    allocation = _own_allocation(request, pk)
    form = ServiceApplicationForm(
        request.POST or None,
        allocation=allocation,
        initial={"service_type": request.GET.get("jenis", "")},
    )
    if request.method == "POST" and form.is_valid():
        try:
            application = services.create_service_application(
                request.applicant,
                allocation,
                form.cleaned_data["service_type"],
                form.cleaned_data["reason"],
            )
        except ValidationError as error:
            for message in _form_errors(error):
                form.add_error(None, message)
        else:
            messages.success(
                request,
                _("Draf permohonan %s dibuat. Unggah dokumen lalu ajukan.")
                % application.get_service_type_display(),
            )
            return redirect("portal:application_detail", number=application.number)
    return render(
        request,
        "alokasi/portal/service_form.html",
        {"allocation": allocation, "form": form},
    )
