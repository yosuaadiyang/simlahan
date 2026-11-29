"""Halaman tanpa login: daftar akun pegawai, aktivasi akun, verifikasi surat."""

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, render
from django.utils.http import urlsafe_base64_decode
from django.views.decorators.cache import never_cache

from persuratan import accounts, enums
from persuratan.forms import ActivationForm, SignupForm
from persuratan.models import Letter, PersuratanSettings
from utils import ratelimit

WINDOW = 3600


def _client(request) -> str:
    return request.META.get("REMOTE_ADDR") or "?"


def _throttled(request, name: str, limit: int) -> bool:
    return ratelimit.throttled(f"persuratan-{name}:{_client(request)}", limit, WINDOW)


def _page(request, template, context, status=200):
    return render(
        request,
        f"persuratan/akun/{template}",
        {
            "title": context.pop("title"),
            "site_header": admin.site.site_header,
            "site_title": admin.site.site_title,
            "has_permission": False,
            "is_nav_sidebar_enabled": False,
            "signup_open": bool(PersuratanSettings.load().domain_list()),
            **context,
        },
        status=status,
    )


@never_cache
def signup(request):
    open_ = bool(PersuratanSettings.load().domain_list())
    form = SignupForm(request.POST or None)
    done = False
    if request.method == "POST" and open_:
        if _throttled(request, "daftar", 10):
            return _page(
                request,
                "signup.html",
                {"title": "Daftar akun", "form": form, "open": open_, "blocked": True},
                status=429,
            )
        if form.is_valid():
            data = form.cleaned_data
            try:
                accounts.register(
                    email=data["email"],
                    name=data["name"],
                    position=data["position"],
                    unit=data["unit"],
                    password=data["password1"],
                )
            except ValidationError as error:
                form.add_error(None, error)
            else:
                done = True
    return _page(
        request,
        "signup.html",
        {
            "title": "Daftar akun",
            "form": form,
            "open": open_,
            "done": done,
            "domains": PersuratanSettings.load().domain_list(),
        },
    )


@never_cache
def activate(request):
    form = ActivationForm(request.POST or None)
    sent = False
    if request.method == "POST":
        if _throttled(request, "aktivasi", 10):
            return _page(
                request,
                "activate.html",
                {"title": "Aktivasi akun", "form": form, "blocked": True},
                status=429,
            )
        if form.is_valid():
            accounts.send_activation(form.cleaned_data["email"])
            sent = True
    return _page(
        request, "activate.html", {"title": "Aktivasi akun", "form": form, "sent": sent}
    )


def _user_from(uidb64: str):
    try:
        pk = urlsafe_base64_decode(uidb64).decode()
        return get_user_model().objects.get(pk=pk, is_active=True)
    except (ValueError, TypeError, OverflowError, get_user_model().DoesNotExist):
        return None


@never_cache
def activate_confirm(request, uidb64, token):
    user = _user_from(uidb64)
    valid = (
        user is not None
        and not user.has_usable_password()
        and default_token_generator.check_token(user, token)
    )
    form = SetPasswordForm(user, request.POST or None) if valid else None
    done = False
    if valid and request.method == "POST" and form.is_valid():
        form.save()
        done = True
    return _page(
        request,
        "activate_confirm.html",
        {"title": "Buat sandi", "form": form, "valid": valid, "done": done},
    )


def verify(request, token):
    letter = get_object_or_404(
        Letter.objects.select_related("final_letterhead", "letterhead", "letter_type"),
        verify_token=token,
        status=enums.Status.PUBLISHED,
    )
    signers = letter.steps.filter(
        kind__in=enums.SIGNER_KINDS, status=enums.StepStatus.APPROVED
    ).order_by("order")
    return render(
        request,
        "persuratan/verify.html",
        {"letter": letter, "signers": signers, "kop": letter.final_letterhead},
    )
