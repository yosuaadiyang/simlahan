"""Native clients: permission-aware schemas over the existing business forms.

No client-supplied model/field names bypass a ModelAdmin's queryset, forms,
object permissions, or save hooks. Mobile tokens cannot authenticate to the
older officer API (a different token_type is deliberately used).
"""

import json
import re
from datetime import date, datetime
from decimal import Decimal

from django import forms
from django.contrib import admin
from django.contrib.admin.utils import flatten_fieldsets, lookup_field, quote
from django.contrib.auth import authenticate, get_user_model, password_validation
from django.contrib.auth.signals import user_logged_in
from django.contrib.gis.forms import GeometryField as GISGeometryField
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.forms.formsets import all_valid
from django.http import Http404, QueryDict
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404
from django.urls import NoReverseMatch, path, resolve, reverse
from django.utils import timezone
from django.utils.cache import patch_vary_headers
from django.utils.html import strip_tags
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework import permissions
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.exceptions import ValidationError as APIValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken
from rest_framework_simplejwt.utils import get_md5_hash_password

from users import otp
from users.auth_views import UsernameRateThrottle
from users.mobile_geometry import geometry_json, prepare_form, prepare_formsets
from users.models import LoginOTP
from utils import ratelimit

APPS = {
    "leasing",
    "pengadaan",
    "alokasi",
    "asetlahan",
    "dokumen",
    "operasi",
    "persuratan",
    "kawasan",
    "users",
    "auth",
    "plotsearch",
    "forms",
    "batchrun",
}
LABELS = {
    "leasing": "Sewa & penagihan",
    "pengadaan": "Pengadaan tanah",
    "alokasi": "Alokasi & investasi",
    "asetlahan": "Aset lahan",
    "dokumen": "Dokumen & perizinan",
    "operasi": "Pusat komando",
    "persuratan": "Persuratan",
    "kawasan": "Kerja Sama Kawasan",
    "users": "Pengguna",
    "auth": "Hak akses",
    "plotsearch": "Pencarian lahan",
    "forms": "Formulir",
    "batchrun": "Tugas terjadwal",
}


# Apps whose admin change pages open in the native workflow renderer.
WORKFLOW_APPS = {
    "alokasi",
    "asetlahan",
    "dokumen",
    "users",
    "operasi",
    "persuratan",
    "kawasan",
}


def _module_workspaces(user):
    """Working pages of the letter and area-cooperation modules.

    Each view keeps its own access check; this list only hides links the
    user could not open anyway.
    """
    from kawasan import services as kawasan_services
    from persuratan import access as persuratan_access

    pages = []
    if persuratan_access.can_use(user):
        pages += [
            {"label": "Surat saya", "path": "/admin/persuratan/surat-saya/"},
            {"label": "Persetujuan surat", "path": "/admin/persuratan/persetujuan/"},
            {"label": "Tulis surat", "path": "/admin/persuratan/tulis/"},
        ]
    if kawasan_services.can_view(user):
        pages += [
            {"label": "Ruang kerja kawasan", "path": "/admin/kawasan/peta/"},
            {"label": "Papan permohonan kawasan", "path": "/admin/kawasan/papan/"},
            {"label": "Tugas tim kawasan", "path": "/admin/kawasan/tugas-tim/"},
            {"label": "Rekap kawasan", "path": "/admin/kawasan/rekap/"},
        ]
    return pages


class MobileAccess(AccessToken):
    token_type = "mobile_access"


class MobileRefresh(RefreshToken):
    token_type = "mobile_refresh"
    access_token_class = MobileAccess


class NativeAuthentication(BaseAuthentication):
    def authenticate(self, request):
        header = request.headers.get("Authorization", "")
        if not header:
            return None
        if not header.startswith("Bearer "):
            raise AuthenticationFailed("Autentikasi tidak valid.")
        try:
            token = MobileAccess(header[7:])
            user = get_user_model().objects.get(pk=token["user_id"], is_active=True)
        except (TokenError, KeyError, ValueError, get_user_model().DoesNotExist):
            raise AuthenticationFailed("Sesi berakhir. Silakan masuk kembali.")
        if token.get("hash_password") != get_md5_hash_password(user.password):
            raise AuthenticationFailed("Kata sandi berubah. Silakan masuk kembali.")
        return user, token

    def authenticate_header(self, request):
        return "Bearer"


def identity(user):
    applicant = getattr(user, "pemohon", None)
    return {
        "id": user.pk,
        "name": user.get_full_name() or user.get_username(),
        "username": user.get_username(),
        "email": user.email,
        "roles": list(user.groups.values_list("name", flat=True)),
        "account_type": (
            "investor"
            if applicant and applicant.is_investor
            else ("applicant" if applicant else "officer")
        ),
    }


def tokens(user):
    refresh = MobileRefresh.for_user(user)
    # Explicitly retain password revocation even if a deployment changes its
    # default SimpleJWT configuration.
    refresh["hash_password"] = get_md5_hash_password(user.password)
    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
        "user": identity(user),
    }


class Login(APIView):
    permission_classes = (permissions.AllowAny,)
    authentication_classes = ()
    throttle_classes = (ScopedRateThrottle, UsernameRateThrottle)
    throttle_scope = "login"

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        patch_vary_headers(response, ("Authorization",))
        return response

    def initial(self, request, *args, **kwargs):
        if request.method == "POST" and not isinstance(request.data, (dict, QueryDict)):
            raise APIValidationError({"detail": "Kirim objek JSON yang valid."})
        super().initial(request, *args, **kwargs)

    def post(self, request):
        username, password = request.data.get("username"), request.data.get("password")
        if not isinstance(username, str) or not isinstance(password, str):
            return Response({"detail": "Isi nama pengguna dan kata sandi."}, status=400)
        from alokasi.views import _throttled
        from users.middleware import LoginThrottleMiddleware, throttle_username

        account = throttle_username(username)
        if _throttled(request, "login-sesi", limit=10, window=60) or (
            account
            and ratelimit.throttled(
                f"users:login-throttle:{account}",
                LoginThrottleMiddleware.ACCOUNT_ATTEMPTS,
                LoginThrottleMiddleware.ACCOUNT_WINDOW,
            )
        ):
            return Response(
                {
                    "detail": "Terlalu banyak percobaan masuk. "
                    "Coba lagi dalam satu menit."
                },
                status=429,
            )
        user = authenticate(request, username=username.strip(), password=password)
        if user is None or not user.is_active:
            return Response(
                {"detail": "Nama pengguna atau kata sandi salah."}, status=401
            )
        if otp.required_for(user):
            try:
                challenge = otp.issue(user, LoginOTP.PURPOSE_API)
            except otp.OTPError as exc:
                return Response({"detail": str(exc)}, status=403)
            return Response(
                {
                    "otp_required": True,
                    "otp_token": str(challenge.token),
                    "email": otp.mask_email(user.email),
                }
            )
        return login_response(request, user)


def login_response(request, user):
    # Keep group-to-service-unit synchronization identical to browser login.
    # Native authentication does not create a browser session.
    user_logged_in.send(sender=user.__class__, request=request, user=user)
    return Response(tokens(user))


class VerifyOTP(Login):
    def post(self, request):
        if not isinstance(request.data.get("code"), str) or not isinstance(
            request.data.get("otp_token"), str
        ):
            return Response(
                {"detail": "Isi token dan kode OTP yang valid."}, status=400
            )
        try:
            challenge = (
                LoginOTP.objects.select_related("user")
                .filter(
                    token=request.data.get("otp_token", ""),
                    purpose=LoginOTP.PURPOSE_API,
                )
                .first()
            )
        except (ValueError, ValidationError):
            challenge = None
        with transaction.atomic():
            if challenge:
                challenge = (
                    LoginOTP.objects.select_for_update()
                    .select_related("user")
                    .get(pk=challenge.pk)
                )
            if not otp.verify(challenge, request.data.get("code", "")):
                return Response(
                    {"detail": "Kode OTP salah atau kedaluwarsa."}, status=401
                )
            if not challenge.user.is_active:
                return Response({"detail": "Akun tidak aktif."}, status=401)
        return login_response(request, challenge.user)


class Refresh(Login):
    def post(self, request):
        if not isinstance(request.data.get("refresh"), str):
            return Response({"detail": "Token sesi tidak valid."}, status=400)
        try:
            old = MobileRefresh(request.data.get("refresh", ""))
            from rest_framework_simplejwt.token_blacklist.models import OutstandingToken

            with transaction.atomic():
                record = (
                    OutstandingToken.objects.select_for_update()
                    .filter(jti=old["jti"])
                    .first()
                )
                if record is None:
                    raise TokenError("Token removed")
                old.check_blacklist()
                user = get_user_model().objects.get(pk=old["user_id"], is_active=True)
                if old.get("hash_password") != get_md5_hash_password(user.password):
                    raise TokenError("Password changed")
                old.blacklist()
                result = tokens(user)
            return Response(result)
        except (TokenError, KeyError, ValueError, get_user_model().DoesNotExist):
            return Response(
                {"detail": "Sesi berakhir. Silakan masuk kembali."}, status=401
            )


class NativeView(APIView):
    authentication_classes = (NativeAuthentication,)
    permission_classes = (permissions.IsAuthenticated,)
    parser_classes = (JSONParser, MultiPartParser, FormParser)

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        patch_vary_headers(response, ("Authorization",))
        return response

    def initial(self, request, *args, **kwargs):
        # Cache JSON before the outer parser consumes its stream, allowing
        # existing JSON business endpoints to be dispatched without losing it.
        if request.content_type == "application/json":
            request._request.body
        super().initial(request, *args, **kwargs)
        if request.method in {"POST", "PUT", "PATCH"} and not isinstance(
            request.data, (dict, QueryDict)
        ):
            raise APIValidationError({"detail": "Kirim objek JSON yang valid."})


class Logout(NativeView):
    def post(self, request):
        try:
            token = MobileRefresh(request.data.get("refresh", ""))
            if str(token["user_id"]) != str(request.user.pk):
                raise TokenError("Wrong owner")
            token.blacklist()
        except (TokenError, KeyError, ValueError):
            pass
        return Response(status=204)


def native_request(request):
    raw = request._request
    raw.user = request.user
    raw._native_request = request
    return raw


def registered_admins():
    result = dict(admin.site._registry)
    # Some acquisition resources are nested in the browser UI but have their
    # own API permissions (notably Satgas milestones and entitled parties).
    from pengadaan.admin import ProjectScopedAdmin
    from users.mobile_pengadaan import viewsets

    for model in viewsets():
        if model not in result:
            result[model] = ProjectScopedAdmin(model, admin.site)
    return result


def native_id(value):
    text = str(value)
    return (
        text
        if re.fullmatch(r"[A-Za-z0-9_-]+", text) and text != "new"
        else "~" + urlsafe_base64_encode(text.encode())
    )


def readable_field(user, model, name):
    from field_permissions.registry import field_permissions

    if not field_permissions.in_registry(model):
        return True
    if not isinstance(name, str):
        return False
    if name in field_permissions.get_exclude_fields_for(model):
        return True
    return user.has_perm(
        f"{model._meta.app_label}.view_{model._meta.model_name}_{name}"
    ) or user.has_perm(
        f"{model._meta.app_label}.change_{model._meta.model_name}_{name}"
    )


def apply_field_permissions(form, user):
    """Mirror FieldPermissionsAdminMixin for every native form.

    Some registered admins (and their inlines) do not use the mixin because the
    browser admin is limited to staff. Native forms reach every officer with the
    model permission, so hide unreadable fields and lock read-only ones here.
    """
    from django.forms.models import InlineForeignKeyField

    from field_permissions.registry import field_permissions

    model = getattr(getattr(form, "_meta", None), "model", None)
    if model is None or not field_permissions.in_registry(model):
        return form
    guarded = {
        f.name
        for f in field_permissions.get_model_fields(model)
        if not getattr(f, "primary_key", False)
    }
    for name in list(form.fields):
        if name not in guarded or isinstance(form.fields[name], InlineForeignKeyField):
            continue
        if not readable_field(user, model, name):
            form.fields.pop(name)
        elif not user.has_perm(
            f"{model._meta.app_label}.change_{model._meta.model_name}_{name}"
        ):
            form.fields[name].disabled = True
    return form


def object_label(obj, user):
    from field_permissions.registry import field_permissions

    if not field_permissions.in_registry(obj.__class__):
        return strip_tags(str(obj))
    names = {f.name for f in obj._meta.fields}
    personal = [
        str(getattr(obj, n) or "")
        for n in ("first_name", "last_name")
        if n in names and readable_field(user, obj.__class__, n)
    ]
    if any(personal):
        return " ".join(s for s in personal if s)
    for name in ("name", "title", "identifier", "number", "code", "username"):
        if name in names and readable_field(user, obj.__class__, name):
            value = getattr(obj, name)
            if value:
                return strip_tags(str(value))
    return str(obj._meta.verbose_name) + " #" + str(obj.pk)


def _native_object(ma, raw, pk):
    if pk is None:
        return None
    if pk.startswith("~"):
        try:
            pk = urlsafe_base64_decode(pk[1:]).decode()
        except (ValueError, UnicodeError):
            raise Http404
    try:
        return ma.get_queryset(raw).get(pk=pk)
    except (ma.model.DoesNotExist, ValueError, ValidationError):
        raise Http404


def _browser_page(ma, obj):
    """The admin page of a record. Some admin classes read the record's id from
    its address to limit related choices, e.g. the parent of an heir."""
    opts = ma.model._meta
    name = f"admin:{opts.app_label}_{opts.model_name}_{'change' if obj else 'add'}"
    try:
        return resolve(reverse(name, args=[quote(obj.pk)] if obj else []))
    except NoReverseMatch:
        return None  # Acquisition models without their own admin page.


def model_admin(request, key, pk=None, operation="view"):
    if hasattr(request.user, "pemohon"):
        raise PermissionDenied
    ma = next(
        (
            a
            for m, a in registered_admins().items()
            if m._meta.app_label in APPS and m._meta.label_lower == key
        ),
        None,
    )
    if ma is None:
        raise Http404
    raw = native_request(request)
    if not ma.has_module_permission(raw):
        raise PermissionDenied
    obj = _native_object(ma, raw, pk)
    raw.resolver_match = _browser_page(ma, obj) or raw.resolver_match
    check = getattr(ma, f"has_{operation}_permission")
    if not (check(raw) if operation == "add" else check(raw, obj)):
        raise PermissionDenied
    return ma, obj, raw


def clean(value, *, display=True):
    if value is None:
        return ""
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, (list, tuple)):
        return [clean(item, display=display) for item in value]
    if isinstance(value, dict):
        return {str(key): clean(item, display=display) for key, item in value.items()}
    if hasattr(value, "geojson"):
        return geometry_json(value)
    return strip_tags(str(value)) if display else str(value)


def list_value(value):
    """Nilai kolom daftar untuk dibaca orang: tanggal dd-mm-yyyy, waktu lokal tanpa detik."""
    if isinstance(value, datetime):
        if timezone.is_aware(value):
            value = timezone.localtime(value)
        return value.strftime("%d-%m-%Y %H:%M")
    if isinstance(value, date):
        return value.strftime("%d-%m-%Y")
    if isinstance(value, (Decimal, float)) and not isinstance(value, bool):
        # Angka pecahan (luas, nilai) dengan pemisah Indonesia: 17.712,78.
        text = f"{value:,.2f}".rstrip("0").rstrip(".")
        return text.replace(",", "\u2009").replace(".", ",").replace("\u2009", ".")
    return clean(value)


def private_field(name):
    return isinstance(name, str) and (
        name in {"password", "code_hash", "password_hash"}
        or name.endswith(("_password", "_secret", "_token", "_key"))
        or name.startswith("secret_")
    )


def _field_kind(field, widget):
    if widget.__class__.__name__ == "ReadOnlyPasswordHashWidget":
        return None
    checks = [
        (isinstance(widget, forms.PasswordInput), "password"),
        (isinstance(field, forms.FileField), "file"),
        (isinstance(field, forms.BooleanField), "boolean"),
        (
            isinstance(
                field, (forms.ModelMultipleChoiceField, forms.MultipleChoiceField)
            ),
            "multiple",
        ),
        (isinstance(field, (forms.ModelChoiceField, forms.ChoiceField)), "choice"),
        (
            isinstance(field, (forms.DateTimeField, forms.SplitDateTimeField)),
            "datetime",
        ),
        (isinstance(field, forms.DateField), "date"),
        (
            isinstance(
                field, (forms.IntegerField, forms.DecimalField, forms.FloatField)
            ),
            "number",
        ),
        (isinstance(widget, forms.Textarea), "multiline"),
    ]
    return next((kind for match, kind in checks if match), "text")


def _field_choices(bound):
    field = bound.field
    if not isinstance(field, forms.ModelChoiceField):
        result = []
        for value, label in field.choices:
            if isinstance(label, (tuple, list)):
                result.extend({"value": str(v), "label": str(l)} for v, l in label)
            else:
                result.append({"value": str(value), "label": str(label)})
        return result
    value = bound.value()
    selected = value if isinstance(value, (tuple, list)) else [value]
    selected = [x for x in selected if x not in (None, "")]
    items = list(field.queryset[:50])
    seen = {str(x.pk) for x in items}
    if selected:
        try:
            items.extend(
                x
                for x in field.queryset.filter(
                    **{(field.to_field_name or "pk") + "__in": selected}
                )
                if str(x.pk) not in seen
            )
        except (ValueError, ValidationError):
            pass
    user = getattr(bound.form, "_native_user", None)
    return [
        {
            "value": str(field.prepare_value(x)),
            "label": (
                object_label(x, user)
                if user is not None
                else str(field.label_from_instance(x))
            ),
        }
        for x in items
    ]


def _stored_upload(bound):
    widget = bound.field.widget
    instance = getattr(bound.form, "instance", None)
    if (
        not isinstance(bound.field, forms.FileField)
        or not bound.value()
        or instance is None
        or not instance.pk
        or not getattr(widget, "kind", None)
    ):
        return None

    module = widget.__class__.__module__
    route = (
        "operasi-file"
        if module.startswith("operasi.")
        else "asetlahan-file" if module.startswith("asetlahan.") else None
    )
    if route:
        return {
            "path": reverse(route, args=[widget.kind, instance.pk]),
            "transport": "workflow",
        }
    return None


def field_schema(bound):
    field, widget = bound.field, bound.field.widget
    kind = _field_kind(field, widget)
    if kind is None:
        return None
    value = "" if kind in {"password", "file"} else bound.value()
    if widget.is_hidden:
        kind = "signature" if bound.name == "signature" else "hidden"
    if isinstance(field, GISGeometryField):
        kind = "geometry"
    output = {
        "name": bound.html_name,
        "label": str(bound.label or bound.name),
        "type": kind,
        "required": field.required,
        "value": clean(value, display=False),
        "geometry_type": getattr(field, "geom_type", ""),
        "accept": widget.attrs.get("accept", ""),
        "help": strip_tags(str(field.help_text)),
        "choices": _field_choices(bound) if kind in {"choice", "multiple"} else [],
        "disabled": field.disabled,
        "errors": [str(e) for e in bound.errors],
    }
    download = _stored_upload(bound)
    if download:
        output["download"] = download
    return output


def schema_fields(form):
    return [
        s
        for bound in form
        if not private_field(bound.name) and (s := field_schema(bound)) is not None
    ]


def _guard_forms(ma, raw, form, formsets):
    """Field permissions and the acquisition API rules for a form and its
    inline rows (also used for an inline's empty template form)."""
    candidates = [form] + [child for fs in formsets for child in fs.forms]
    for candidate in candidates:
        apply_field_permissions(candidate, raw.user)
    if ma.model._meta.app_label == "pengadaan":
        from users.mobile_pengadaan import protect

        for candidate in candidates:
            protect(candidate, raw._native_request)


def form_bundle(ma, raw, obj, data=None, files=None):
    Form = ma.get_form(raw, obj, change=obj is not None)
    form = Form(
        data=data,
        files=files,
        instance=obj,
        initial=ma.get_changeform_initial_data(raw) if obj is None else None,
    )
    prepare_form(form)
    form._native_user = raw.user
    for name in list(form.fields):
        if private_field(name):
            form.fields.pop(name)
    # Use Django's own inline construction and validation rules.
    formsets, inlines = ma._create_formsets(raw, form.instance, change=obj is not None)
    prepare_formsets(formsets)
    _guard_forms(ma, raw, form, formsets)
    if data is not None:
        _normalize_native_dates(form, formsets)
        form.is_valid()
    fields = schema_fields(form)
    sections = []
    for fs, inline in zip(formsets, inlines):
        fields.extend(schema_fields(fs.management_form))
        rows = []
        for inline_form in fs.forms:
            inline_form._native_user = raw.user
            row = schema_fields(inline_form)
            fields.extend(row)
            rows.append([f["name"] for f in row])
        empty = fs.empty_form
        prepare_form(empty)
        empty._native_user = raw.user
        _guard_forms(ma, raw, empty, [])
        sections.append(
            {
                "prefix": fs.prefix,
                "label": str(inline.model._meta.verbose_name_plural),
                "rows": rows,
                "can_add": inline.has_add_permission(raw, obj),
                "template": schema_fields(empty),
                "max_num": fs.max_num,
            }
        )
    return (
        form,
        formsets,
        {
            "fields": fields,
            "inlines": sections,
            "errors": list(form.non_field_errors())
            + [str(err) for fs in formsets for err in fs.non_form_errors()],
        },
    )


def post_data(request):
    data = QueryDict("", mutable=True)
    for key, value in request.data.items():
        if hasattr(value, "read"):
            continue
        values = (
            request.data.getlist(key)
            if hasattr(request.data, "getlist")
            else value if isinstance(value, list) else [value]
        )
        data.setlist(
            key,
            [
                (
                    "on"
                    if v is True
                    else (
                        ""
                        if v is False or v is None
                        else json.dumps(v) if isinstance(v, dict) else str(v)
                    )
                )
                for v in values
            ],
        )
    raw = native_request(request)
    raw._post, raw._files = data, request.FILES
    return data


class Catalog(NativeView):
    def get(self, request):
        raw = native_request(request)
        resources = []
        if hasattr(request.user, "pemohon"):
            from users.mobile_portal import catalog

            resources = catalog(request)
        if not hasattr(request.user, "pemohon"):
            for model, ma in registered_admins().items():
                if model._meta.app_label not in APPS or not ma.has_module_permission(
                    raw
                ):
                    continue
                if not ma.has_view_permission(raw):
                    continue
                resources.append(
                    {
                        "key": model._meta.label_lower,
                        "label": str(model._meta.verbose_name_plural),
                        "module": LABELS[model._meta.app_label],
                        "can_add": ma.has_add_permission(raw),
                    }
                )
        workspaces = [
            {"label": "Portal publik", "path": "/portal/"},
            {"label": "Peta kawasan", "path": "/portal/kawasan/peta/"},
            {"label": "Peluang investasi", "path": "/portal/investasi/"},
        ]
        if hasattr(request.user, "pemohon"):
            workspaces.extend(
                [
                    {"label": "Layanan pemohon & investor", "path": "/portal/akun/"},
                    {"label": "Dokumen saya", "path": "/portal/dokumen/"},
                ]
            )
        else:
            available_apps = {r["key"].split(".")[0] for r in resources}
            for app, label, target in [
                ("alokasi", "Alokasi & persetujuan", "/admin/alokasi/"),
                ("asetlahan", "Dasbor aset lahan", "/admin/asetlahan/dasbor/"),
                ("dokumen", "Dokumen & tanda tangan", "/admin/dokumen/dasbor/"),
            ]:
                if app in available_apps and request.user.is_staff:
                    workspaces.append({"label": label, "path": target})
            workspaces.extend(_module_workspaces(request.user))
            workspaces.append({"label": "Panduan peran", "path": "/akun/panduan/"})
        from operasi.auth_views import has_command_access

        return Response(
            {
                "version": 1,
                "user": identity(request.user),
                "workspaces": workspaces,
                "has_command": has_command_access(request.user),
                "resources": resources,
                "csrf_token": get_token(raw),
                "features": {
                    "native_forms": True,
                    "inline_forms": True,
                    "multipart_upload": True,
                    "command_api": True,
                },
            }
        )


class Records(NativeView):
    def get(self, request, key):
        if key.startswith("portal."):
            from users.mobile_portal import listing

            return listing(request, key)
        ma, _, raw = model_admin(request, key)
        qs = ma.get_queryset(raw)
        search = request.query_params.get("q", "")[:200]
        if search:
            qs, distinct = ma.get_search_results(raw, qs, search)
            if distinct:
                qs = qs.distinct()
        try:
            page = max(1, min(int(request.query_params.get("page", 1)), 10000))
        except ValueError:
            return Response({"detail": "Nomor halaman tidak valid."}, status=400)
        count, size = qs.count(), 30
        if not qs.ordered:
            qs = qs.order_by("-pk")
        rows = _record_rows(
            ma, raw, request, _with_list_related(ma, raw, qs), page, size
        )
        return Response(
            {
                "label": str(ma.model._meta.verbose_name_plural),
                "count": count,
                "page": page,
                "has_next": page * size < count,
                "results": rows,
                "can_add": ma.has_add_permission(raw),
            }
        )


class Record(NativeView):
    def get(self, request, key, pk=None):
        if key.startswith("portal."):
            from users.mobile_portal import record

            return record(request, key, pk)
        ma, obj, raw = model_admin(request, key, pk, "view" if pk else "add")
        native_form, _, schema = form_bundle(ma, raw, obj)
        readonly = _record_readonly(ma, raw, obj, request)
        schema.update(
            {
                "title": (
                    object_label(obj, request.user)
                    if obj
                    else "Tambah " + str(ma.model._meta.verbose_name)
                ),
                "id": str(obj.pk) if obj else None,
                "readonly": readonly,
                "can_save": (
                    ma.has_change_permission(raw, obj)
                    if obj
                    else ma.has_add_permission(raw)
                )
                and getattr(native_form, "_native_can_save", True),
                "can_delete": bool(obj and ma.has_delete_permission(raw, obj)),
            }
        )
        if obj:
            from users.mobile_actions import available

            schema["actions"] = [
                {"name": name, "label": label}
                for name, (_, label) in available(ma, raw, obj).items()
            ]
            app = ma.model._meta.app_label
            if app in WORKFLOW_APPS and request.user.is_staff:

                schema["workflows"] = [
                    {
                        "label": "Lampiran & proses terkait",
                        "path": (
                            f"/admin/{app}/{ma.model._meta.model_name}/"
                            f"{quote(obj.pk)}/change/"
                        ),
                    }
                ]
            schema["downloads"] = _record_downloads(ma, obj)
        return Response(schema)

    def post(self, request, key, pk=None):
        if key.startswith("portal."):
            from users.mobile_portal import record

            return record(request, key, pk, post=True)
        ma, obj, raw = model_admin(request, key, pk, "change" if pk else "add")
        data = post_data(request)
        with transaction.atomic():
            if obj:
                # Lock the plain row: admin querysets may join or group, which
                # PostgreSQL refuses to combine with FOR UPDATE.
                locked = ma.model._base_manager.select_for_update(of=("self",))
                get_object_or_404(locked, pk=obj.pk)
                obj = get_object_or_404(ma.get_queryset(raw), pk=obj.pk)
                if not ma.has_change_permission(raw, obj):
                    raise PermissionDenied
            form, formsets, schema = form_bundle(ma, raw, obj, data, request.FILES)
            if not form.is_valid() or not all_valid(formsets):
                # Evaluate every inline so the native client receives its errors.
                for fs in formsets:
                    fs.is_valid()
                _, _, schema = form_bundle(ma, raw, obj, data, request.FILES)
                return Response(schema, status=400)
            if ma.model._meta.app_label == "pengadaan":
                from users.mobile_pengadaan import save

                instance = save(form, formsets, request)
            else:
                instance = ma.save_form(raw, form, change=obj is not None)
                ma.save_model(raw, instance, form, change=obj is not None)
                ma.save_related(raw, form, formsets, change=obj is not None)
            change_message = ma.construct_change_message(
                raw, form, formsets, add=obj is None
            )
            if obj is None:
                ma.log_addition(raw, instance, change_message)
            else:
                ma.log_change(raw, instance, change_message)
        return Response(
            {"id": str(instance.pk), "detail": "Data berhasil disimpan."},
            status=200 if obj else 201,
        )

    def delete(self, request, key, pk):
        ma, obj, raw = model_admin(request, key, pk, "delete")
        # A cascade may require additional permissions; mirror Django admin.
        _, _, missing, protected = ma.get_deleted_objects([obj], raw)
        if missing or protected:
            return Response(
                {"detail": "Data masih terkait atau izin penghapusan belum lengkap."},
                status=409,
            )
        with transaction.atomic():
            ma.log_deletions(raw, [obj])
            ma.delete_model(raw, obj)
        return Response(status=204)


class Choices(NativeView):
    def get(self, request, key, field, pk=None):
        if key.startswith("portal."):
            from users.mobile_portal import get_form

            form, _, _ = get_form(request, key, pk)
        else:
            ma, obj, raw = model_admin(request, key, pk, "view" if pk else "add")
            form = ma.get_form(raw, obj, change=obj is not None)(instance=obj)
            apply_field_permissions(form, request.user)
            if ma.model._meta.app_label == "pengadaan":
                from users.mobile_pengadaan import protect

                protect(form, request)
        selected = form.fields.get(field)
        if not isinstance(selected, forms.ModelChoiceField) or private_field(field):
            raise Http404
        qs = selected.queryset
        query = request.query_params.get("q", "")[:100]
        if query:
            qs = _search_choices(qs, query, request.user)
        return Response(
            {
                "results": [
                    {
                        "value": str(selected.prepare_value(o)),
                        "label": object_label(o, request.user),
                    }
                    for o in qs[:50]
                ]
            }
        )


# Only the columns a choice label can show are searchable. Matching every text
# column would let a substring search reveal values the user cannot see, such
# as password hashes on User or identity numbers on registered models.
CHOICE_SEARCH_FIELDS = (
    "first_name",
    "last_name",
    "name",
    "title",
    "identifier",
    "number",
    "code",
    "username",
)


def _search_choices(qs, query, user):
    from django.db.models import Q

    condition = Q()
    for f in qs.model._meta.fields:
        if (
            f.name in CHOICE_SEARCH_FIELDS
            and f.get_internal_type() in {"CharField", "TextField"}
            and readable_field(user, qs.model, f.name)
        ):
            condition |= Q(**{f.name + "__icontains": query})
    return qs.filter(condition) if condition else qs.none()


class RPC(NativeView):
    """Expose existing JSON/file business endpoints with their own access rules.

    No arbitrary URLs, admin pages or cross-host forwarding are accepted.
    Applicants never acquire an officer token through this adapter.
    """

    def dispatch_endpoint(self, request):
        from users.mobile_workflows import safe_resolve as resolve

        if hasattr(request.user, "pemohon"):
            raise PermissionDenied
        target = request.query_params.get("path", "")
        if not target.startswith(("/komando/api/", "/v1/pengadaan/", "/v1/aset/")):
            if not (
                request.method == "GET"
                and target.startswith("/v1/")
                and getattr(resolve(target).func, "actions", {}).get("get")
                == "download"
            ):
                raise Http404
        if (
            "?" in target
            or "#" in target
            or ".." in target
            or "//" in target
            or "\\" in target
        ):
            raise Http404
        match = resolve(target)
        raw = native_request(request)
        if request.method == "POST":
            post_data(request)
        raw.META["HTTP_AUTHORIZATION"] = "Bearer " + str(
            AccessToken.for_user(request.user)
        )
        raw.path = target
        raw.path_info = target
        # Query parameters for the downstream operation are carried separately.
        query = request.query_params.copy()
        query.pop("path", None)
        raw.GET = query
        response = match.func(raw, *match.args, **match.kwargs)
        if (
            not isinstance(response, Response)
            and response.status_code == 200
            and "application/json" not in response.get("Content-Type", "")
        ):
            from users.mobile_actions import file_ticket

            return file_ticket(response, request.user)
        from users.mobile_command import decorate

        return decorate(request, response, match.url_name, target)

    def get(self, request):
        return self.dispatch_endpoint(request)

    def post(self, request):
        return self.dispatch_endpoint(request)


class Password(NativeView):
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = "login"

    def post(self, request):
        user = request.user
        if not isinstance(request.data.get("old_password"), str) or not isinstance(
            request.data.get("new_password"), str
        ):
            return Response(
                {"detail": "Isi kata sandi lama dan baru yang valid."}, status=400
            )
        from users.account_views import FAILED_WINDOW_SECONDS, MAX_FAILED_ATTEMPTS

        key = f"akun-sandi-gagal:{user.pk}"
        if ratelimit.throttled(key, MAX_FAILED_ATTEMPTS, FAILED_WINDOW_SECONDS):
            return Response(
                {
                    "detail": "Terlalu banyak kata sandi lama yang salah. "
                    "Coba lagi nanti."
                },
                status=429,
            )
        if not user.check_password(request.data.get("old_password", "")):
            return Response({"detail": "Kata sandi lama salah."}, status=400)
        try:
            password_validation.validate_password(
                request.data.get("new_password", ""), user
            )
        except ValidationError as exc:
            ratelimit.refund(key)
            return Response({"detail": " ".join(exc.messages)}, status=400)
        user.set_password(request.data["new_password"])
        # The shared password-change signal revokes JWT, static and OAuth tokens.
        user.save(update_fields=["password"])
        ratelimit.reset(key)
        return Response(tokens(user))


class DeleteAccount(NativeView):
    """Owner-initiated account deletion (App Store / Google Play requirement)."""

    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = "login"

    def post(self, request):
        from users.account_deletion import check_password_with_budget, request_deletion
        from users.models import AccountDeletionRequest

        error = check_password_with_budget(
            request.user, request.data.get("password", "")
        )
        if error:
            return Response({"detail": error[0]}, status=error[1])
        reason = request.data.get("reason", "")
        try:
            request_deletion(
                request.user,
                channel=AccountDeletionRequest.CHANNEL_APP,
                reason=reason if isinstance(reason, str) else "",
            )
        except ValidationError as exc:
            return Response({"detail": " ".join(exc.messages)}, status=400)
        return Response(
            {
                "detail": "Permintaan hapus akun diterima. Akun sudah dikunci "
                "dan akan dihapus petugas."
            }
        )


class Action(NativeView):
    def get(self, request, key, pk, name):
        from users.mobile_actions import execute

        return execute(request, key, pk, name)

    def post(self, request, key, pk, name):
        from users.mobile_actions import execute

        return execute(request, key, pk, name, post=True)


class Download(NativeView):
    permission_classes = (permissions.AllowAny,)

    def get(self, request, ticket):
        from users.mobile_actions import download

        return download(request, ticket)


class Workflow(NativeView):
    permission_classes = (permissions.AllowAny,)

    def get(self, request):
        from users.mobile_workflows import dispatch

        return dispatch(request)

    def post(self, request):
        from users.mobile_workflows import dispatch

        return dispatch(request, post=True)


class Command(NativeView):
    def get(self, request):
        from users.mobile_command import config, lookup

        result = (
            lookup(request) if request.query_params.get("lookup") else config(request)
        )
        return Response(result) if isinstance(result, dict) else result


urlpatterns = [
    path("auth/login/", Login.as_view()),
    path("auth/otp/", VerifyOTP.as_view()),
    path("auth/refresh/", Refresh.as_view()),
    path("auth/logout/", Logout.as_view()),
    path("auth/password/", Password.as_view()),
    path("auth/hapus-akun/", DeleteAccount.as_view()),
    path("catalog/", Catalog.as_view()),
    path("resources/<str:key>/", Records.as_view()),
    path("resources/<str:key>/new/", Record.as_view()),
    path("resources/<str:key>/new/choices/<str:field>/", Choices.as_view()),
    path("resources/<str:key>/<str:pk>/", Record.as_view()),
    path("resources/<str:key>/<str:pk>/choices/<str:field>/", Choices.as_view()),
    path("resources/<str:key>/<str:pk>/actions/<str:name>/", Action.as_view()),
    path("downloads/<uuid:ticket>/", Download.as_view()),
    path("workflow/", Workflow.as_view()),
    path("command/", Command.as_view()),
    path("rpc/", RPC.as_view()),
]


def _normalize_native_dates(form, formsets):
    # Admin's SplitDateTimeWidget expects two inputs. Native date pickers
    # submit one ISO value, split here before validation, including inlines.
    # Each formset validates its own copy of the submitted data.
    for candidate in [form] + [f for fs in formsets for f in fs.forms]:
        data = candidate.data
        for bound in candidate:
            if (
                isinstance(bound.field, forms.SplitDateTimeField)
                and bound.html_name in data
            ):
                value = data[bound.html_name].replace("T", " ")
                from django.utils import timezone
                from django.utils.dateparse import parse_datetime

                parsed = parse_datetime(value) if value else None
                if parsed is not None and timezone.is_aware(parsed):
                    value = timezone.localtime(parsed).strftime("%Y-%m-%d %H:%M:%S")
                parts = value.split(" ", 1) if value else ["", ""]
                data[bound.html_name + "_0"] = parts[0]
                data[bound.html_name + "_1"] = (
                    parts[1].rstrip("Z") if len(parts) > 1 else ""
                )


def _with_list_related(ma, raw, qs):
    """Relasi yang dipakai kolom daftar dan judul baris diambil dalam satu
    kueri, seperti daftar panel admin (tanpa ini 30 baris = 30+ kueri)."""
    related = ma.get_list_select_related(raw)
    if related is True:
        return qs.select_related()
    if related:
        return qs.select_related(*related)
    columns = {
        name for name in list(ma.get_list_display(raw))[:5] if isinstance(name, str)
    }
    relations = [
        f for f in ma.model._meta.concrete_fields if f.many_to_one or f.one_to_one
    ]
    if not any(f.null and f.name in columns for f in relations):
        # Semua ForeignKey wajib, bertingkat (yang biasa dipakai __str__).
        return qs.select_related()
    # ForeignKey opsional tidak ikut select_related() tanpa argumen, jadi
    # semua relasi tingkat pertama disebut namanya.
    return qs.select_related(*(f.name for f in relations))


def _record_rows(ma, raw, request, qs, page, size):
    columns = list(ma.get_list_display(raw))[:5]
    rows = []
    for obj in qs[(page - 1) * size : page * size]:
        values = []
        for name in columns:
            if private_field(name) or not readable_field(request.user, ma.model, name):
                continue
            try:
                _, _, value = lookup_field(name, obj, ma)
                from django.db.models import Model

                values.append(
                    object_label(value, request.user)
                    if isinstance(value, Model)
                    else list_value(value)
                )
            except (AttributeError, TypeError, ValueError):
                values.append("")
        rows.append(
            {
                "id": native_id(obj.pk),
                "title": object_label(obj, request.user),
                "values": values,
            }
        )
    return rows


def _record_readonly(ma, raw, obj, request):
    readonly = []
    excluded = set(ma.get_exclude(raw, obj) or ())
    visible = set(flatten_fieldsets(ma.get_fieldsets(raw, obj)))
    for name in ma.get_readonly_fields(raw, obj):
        if (
            not obj
            or name in excluded
            or name not in visible
            or private_field(name)
            or not readable_field(request.user, ma.model, name)
        ):
            continue
        try:
            _, attr, value = lookup_field(name, obj, ma)
            readonly.append(
                {
                    "label": str(getattr(attr, "short_description", name)),
                    "value": clean(value),
                }
            )
        except (AttributeError, TypeError, ValueError):
            continue
    return readonly


def _record_downloads(ma, obj):
    schema = {}
    from django.db.models import FileField

    existing_files = [
        f
        for f in ma.model._meta.fields
        if isinstance(f, FileField) and getattr(obj, f.name)
    ]
    schema["downloads"] = []
    if existing_files:
        if getattr(ma, "file_kind", ""):

            schema["downloads"].append(
                {
                    "label": "Buka lampiran",
                    "path": reverse("asetlahan-file", args=[ma.file_kind, obj.pk]),
                    "transport": "workflow",
                }
            )
        for f in existing_files:
            kind = getattr(ma, "file_kinds", {}).get(f.name)
            if kind:

                schema["downloads"].append(
                    {
                        "label": "Buka " + str(f.verbose_name),
                        "path": reverse("operasi-file", args=[kind, obj.pk]),
                        "transport": "workflow",
                    }
                )
        from file_operations.viewsets.mixins import FileDownloadMixin
        from mvj.urls import router as main_router
        from pengadaan.urls import router as acquisition_router

        for prefix, cls, _ in main_router.registry + acquisition_router.registry:
            qs = getattr(cls, "queryset", None)
            if (
                getattr(qs, "model", None) == ma.model
                and issubclass(cls, FileDownloadMixin)
                and cls.download != FileDownloadMixin.download
            ):
                schema["downloads"].append(
                    {
                        "label": "Unduh lampiran",
                        "path": f"/v1/{prefix}/{obj.pk}/download/",
                        "transport": "rpc",
                    }
                )
                break
    return schema["downloads"]
