"""Owned applicant/investor records for the native form renderer."""

from django import forms
from django.core.exceptions import FieldDoesNotExist, PermissionDenied, ValidationError
from django.db import transaction
from django.http import Http404
from rest_framework.response import Response

from alokasi import enums
from alokasi import forms as pf
from alokasi import investment_services as inv
from alokasi import services
from alokasi.investment_forms import InvestmentRequestForm
from alokasi.models import Application, InvestmentRequest, Invoice, LandPlot
from users.mobile_geometry import prepare_form

RESOURCES = [
    ("profile", "Profil pemohon", False),
    ("applications", "Permohonan saya", True),
    ("investments", "Permintaan investasi", True),
    ("invoices", "Tagihan & bukti bayar", False),
]


def _throttled(request, scope, limit, window):
    # Same per-IP budgets as the browser portal views, shared with them.
    from alokasi.views import _throttled as portal_throttled

    return portal_throttled(request, scope, limit=limit, window=window)


def _too_many():
    return Response(
        {"detail": "Terlalu banyak permintaan. Coba lagi beberapa saat lagi."},
        status=429,
    )


def applicant(request):
    me = getattr(request.user, "pemohon", None)
    if not me:
        raise PermissionDenied
    return me


def catalog(request):
    applicant(request)
    return [
        {
            "key": "portal." + key,
            "label": label,
            "module": "Portal pemohon & investor",
            "can_add": add,
        }
        for key, label, add in RESOURCES
    ]


def queryset(request, key):
    me = applicant(request)
    if key == "portal.profile":
        return me.__class__.objects.filter(pk=me.pk)
    if key == "portal.applications":
        return Application.objects.filter(applicant=me).select_related("plot")
    if key == "portal.investments":
        return InvestmentRequest.objects.filter(applicant=me)
    if key == "portal.invoices":
        return Invoice.objects.filter(application__applicant=me).select_related(
            "application"
        )
    raise Http404


def listing(request, key):
    from users.mobile_api import clean

    qs = queryset(request, key).order_by("-pk")
    search = request.query_params.get("q", "").lower()[:100]
    try:
        page = max(1, min(int(request.query_params.get("page", 1)), 10000))
    except ValueError:
        return Response({"detail": "Nomor halaman tidak valid."}, status=400)
    # Number/name searching is constrained to the already owned queryset.
    if search and key != "portal.profile":
        qs = qs.filter(number__icontains=search)
    size = 30
    count = qs.count()
    rows = [
        {
            "id": str(obj.pk),
            "title": str(obj),
            "values": [clean(getattr(obj, "get_status_display", lambda: "")())],
        }
        for obj in qs[(page - 1) * size : page * size]
    ]
    return Response(
        {
            "count": count,
            "results": rows,
            "page": page,
            "has_next": page * size < count,
            "can_add": key in {"portal.applications", "portal.investments"},
        }
    )


def get_form(request, key, pk=None, data=None, files=None):
    applicant(request)
    obj = None
    if pk is not None:
        try:
            obj = queryset(request, key).get(pk=pk)
        except (queryset(request, key).model.DoesNotExist, ValueError):
            raise Http404
    writable = True
    if key == "portal.profile":
        if obj is None:
            raise PermissionDenied
        form = pf.ApplicantProfileForm(data=data, instance=obj)
    elif key == "portal.applications":
        form, writable = _application_form(obj, data)
    elif key == "portal.investments":
        form = InvestmentRequestForm(data=data, files=files, instance=obj)
        writable = obj is None
    elif key == "portal.invoices":
        if obj is None:
            raise PermissionDenied
        form = pf.PaymentProofForm(data=data, files=files, instance=obj)
        writable = obj.status in (
            enums.InvoiceStatus.UNPAID,
            enums.InvoiceStatus.PROOF_UPLOADED,
        )
    else:
        raise Http404
    return prepare_form(form), obj, writable


def record(request, key, pk=None, post=False):
    from users.mobile_api import post_data, schema_fields

    data = post_data(request) if post else None
    form, obj, writable = get_form(
        request, key, pk, data, request.FILES if post else None
    )
    if post:
        if not writable:
            raise PermissionDenied
        if (
            key == "portal.investments"
            and obj is None
            and _throttled(request, "investasi-ajukan", limit=10, window=3600)
        ):
            return _too_many()
        if not form.is_valid():
            return Response(
                {
                    "fields": schema_fields(form),
                    "errors": list(form.non_field_errors()),
                },
                status=400,
            )
        try:
            with transaction.atomic():
                saved = _save_portal_form(request, key, obj, form)
        except ValidationError as exc:
            return Response({"detail": " ".join(exc.messages)}, status=400)
        return Response(
            {"id": str(saved.pk), "detail": "Data berhasil disimpan."},
            status=200 if obj else 201,
        )
    readonly = _record_readonly(obj)
    actions = []
    if obj and key == "portal.applications":
        actions = [
            {"name": "submit", "label": "Ajukan permohonan"},
            {"name": "cancel", "label": "Batalkan permohonan"},
        ]
    if obj and key == "portal.investments":
        actions = [
            {"name": "accept", "label": "Terima penawaran"},
            {"name": "decline", "label": "Tolak penawaran"},
            {"name": "cancel", "label": "Batalkan permintaan"},
        ]
    return Response(
        {
            "id": str(obj.pk) if obj else None,
            "title": str(obj) if obj else "Tambah data",
            "fields": schema_fields(form),
            "inlines": [],
            "readonly": readonly,
            "can_save": writable,
            "can_delete": False,
            "actions": actions,
        }
    )


def action(request, key, pk, name, post=False):
    from users.mobile_api import schema_fields

    try:
        obj = queryset(request, key).get(pk=pk)
    except (queryset(request, key).model.DoesNotExist, ValueError):
        raise Http404
    if key not in {"portal.applications", "portal.investments"}:
        raise Http404
    if name not in (
        {"submit", "cancel"}
        if key == "portal.applications"
        else {"accept", "decline", "cancel"}
    ):
        raise Http404
    form = _action_form(key, name, obj, request.data if post else None)
    if not post:
        return Response(
            {
                "title": "Konfirmasi tindakan",
                "fields": schema_fields(form),
                "inlines": [],
                "can_save": True,
                "readonly": [{"label": "Data", "value": str(obj)}]
                + (_record_readonly(obj) if name == "accept" else []),
            }
        )
    if not form.is_valid():
        return Response(
            {"fields": schema_fields(form), "errors": list(form.non_field_errors())},
            status=400,
        )
    if (
        key == "portal.applications"
        and name == "submit"
        and _throttled(request, "ajukan-permohonan", limit=20, window=3600)
    ):
        return _too_many()
    try:
        _perform_action(request, key, name, obj, form)
    except ValidationError as exc:
        return Response({"detail": " ".join(exc.messages)}, status=400)
    return Response({"detail": "Tindakan berhasil diproses."})


def _action_form(key, name, obj, data):
    form = forms.Form(data=data)
    if key == "portal.investments" and name == "accept":
        form.fields["offered_at"] = forms.CharField(
            label="Versi penawaran",
            widget=forms.HiddenInput,
            initial=obj.offered_at.isoformat() if obj.offered_at else "",
        )
    if name in {"decline", "cancel"}:
        form.fields["reason"] = forms.CharField(
            label="Alasan", required=name == "decline", widget=forms.Textarea
        )
    return form


def _save_portal_form(request, key, obj, form):
    if key == "portal.applications" and obj is None:
        saved = services.create_allocation_application(
            applicant(request), form.cleaned_data["plot"]
        )
    elif key == "portal.applications" and obj.is_transfer:
        if form.recipient.pk == applicant(request).pk:
            raise ValidationError("Penerima hak tidak boleh pemohon sendiri.")
        saved = form.save()
    elif key == "portal.investments":
        saved = inv.submit_request(applicant(request), form)
    elif key == "portal.invoices":
        saved = services.upload_payment_proof(
            obj, form.cleaned_data["payment_proof"], request.user
        )
    else:
        saved = form.save()
        if key == "portal.profile":
            request.user.first_name = saved.pic_name[:150]
            request.user.save(update_fields=["first_name"])
    return saved


def _application_form(obj, data):
    if obj:
        cls = (
            pf.AllocationApplicationForm
            if obj.is_allocation
            else pf.TransferEditForm if obj.is_transfer else pf.ServiceReasonEditForm
        )
        return cls(data=data, instance=obj), obj.is_editable
    form = forms.Form(data=data)
    form.fields["plot"] = forms.ModelChoiceField(
        queryset=LandPlot.objects.filter(is_published=True), label="Lahan yang dipilih"
    )
    return form, True


def _record_readonly(obj):
    from users.mobile_api import clean

    readonly = []
    if obj:
        names = ["number", "status", "plot", "amount", "total"]
        if isinstance(obj, InvestmentRequest):
            names += [
                "meeting_at",
                "meeting_place",
                "offer_scheme",
                "offer_plot",
                "offer_area_m2",
                "offer_rate_per_m2_year",
                "offer_term_years",
                "offer_total",
                "offer_valid_until",
                "offer_note",
                "offered_at",
            ]
        for name in names:
            if hasattr(obj, name):
                try:
                    label = str(obj._meta.get_field(name).verbose_name)
                except FieldDoesNotExist:
                    label = {"offer_total": "Total penawaran (Rp)"}.get(name, name)
                readonly.append(
                    {
                        "label": label,
                        "value": clean(
                            getattr(
                                obj,
                                "get_" + name + "_display",
                                lambda: getattr(obj, name),
                            )()
                        ),
                    }
                )
    return readonly


def _perform_action(request, key, name, obj, form):
    if key == "portal.applications":
        if name == "submit":
            services.submit(obj, request.user)
        else:
            services.cancel(obj, request.user, form.cleaned_data.get("reason", ""))
    elif name == "accept":
        inv.accept_offer(obj, request.user, offered_at=form.cleaned_data["offered_at"])
    elif name == "decline":
        inv.decline_offer(obj, request.user, form.cleaned_data["reason"])
    else:
        inv.cancel(obj, request.user, form.cleaned_data.get("reason", ""))
