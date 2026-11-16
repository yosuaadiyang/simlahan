"""Hapus akun atas permintaan pemiliknya (syarat App Store & Google Play).

Permintaan dibuat lewat aplikasi mobile (``/v1/mobile/auth/hapus-akun/``) atau
portal web (``/portal/hapus-akun/``). Akun langsung dikunci: tidak bisa masuk
lagi dan semua token dicabut. Superuser kemudian menghapus akun serta data
pribadinya, kecuali arsip yang wajib disimpan, lalu menandai permintaan
selesai di panel admin.
"""

from django import forms
from django.conf import settings
from django.contrib.auth import logout
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import render
from django.views.decorators.cache import never_cache

from users.credentials import revoke_api_credentials
from users.models import AccountDeletionRequest
from utils import ratelimit

MAX_FAILED_ATTEMPTS = 10
FAILED_WINDOW_SECONDS = 3600


def account_type(user) -> str:
    applicant = getattr(user, "pemohon", None)
    if applicant is None:
        return "petugas"
    return "investor" if applicant.is_investor else "pemohon"


def request_deletion(user, *, channel: str, reason: str = "") -> AccountDeletionRequest:
    if user.is_superuser:
        # Mencegah superuser terakhir mengunci dirinya sendiri.
        raise ValidationError(
            "Akun superuser tidak dapat dihapus sendiri. "
            "Minta superuser lain untuk menghapusnya."
        )
    with transaction.atomic():
        record = AccountDeletionRequest.objects.create(
            user=user,
            username=user.get_username(),
            email=user.email or "",
            full_name=user.get_full_name()[:300],
            account_type=account_type(user),
            channel=channel,
            reason=(reason or "").strip()[:2000],
        )
        user.is_active = False
        user.save(update_fields=["is_active"])
        revoke_api_credentials(user)
    return record


def password_budget_key(user) -> str:
    # Anggaran salah sandi yang sama dengan halaman ganti sandi.
    return f"akun-sandi-gagal:{user.pk}"


TOO_MANY = "Terlalu banyak kata sandi yang salah. Coba lagi dalam 1 jam."
WRONG = "Kata sandi salah."


def check_password_with_budget(user, password) -> tuple[str, int] | None:
    """Kembalikan (pesan galat, status HTTP), atau None bila sandi benar."""
    key = password_budget_key(user)
    if ratelimit.throttled(key, MAX_FAILED_ATTEMPTS, FAILED_WINDOW_SECONDS):
        return TOO_MANY, 429
    if not isinstance(password, str) or not user.check_password(password):
        return WRONG, 400
    ratelimit.reset(key)
    return None


class DeletionForm(forms.Form):
    password = forms.CharField(
        label="Kata sandi", widget=forms.PasswordInput, strip=False
    )
    reason = forms.CharField(
        label="Alasan (opsional)", widget=forms.Textarea, required=False
    )
    confirm = forms.BooleanField(
        label="Saya mengerti akun ini langsung dikunci dan akan dihapus.",
    )


@never_cache
def portal_page(request):
    """Informasi publik + formulir hapus akun bagi pengguna yang sedang masuk."""
    user = request.user
    form = None
    done = False
    status = 200
    if user.is_authenticated:
        form = DeletionForm(request.POST or None)
        if request.method == "POST" and form.is_valid():
            error = check_password_with_budget(user, form.cleaned_data["password"])
            if error:
                form.add_error("password", error[0])
                status = error[1]
            else:
                try:
                    request_deletion(
                        user,
                        channel=AccountDeletionRequest.CHANNEL_PORTAL,
                        reason=form.cleaned_data["reason"],
                    )
                except ValidationError as exc:
                    form.add_error(None, exc)
                    status = 400
                else:
                    logout(request)
                    done, form = True, None
        elif request.method == "POST":
            status = 400
    return render(
        request,
        "alokasi/portal/account_delete.html",
        {"form": form, "done": done},
        status=status,
    )


def privacy_page(request):
    return render(
        request,
        "alokasi/portal/privacy.html",
        {"ai_enabled": bool(getattr(settings, "ANTHROPIC_API_KEY", ""))},
    )
