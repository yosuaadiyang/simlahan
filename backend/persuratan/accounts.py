"""Akun pegawai persuratan: pendaftaran domain perusahaan, aktivasi akun yang
didaftarkan Administrator, dan gambar tanda tangan pejabat."""

import base64
import io

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import Group
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from django.utils.translation import gettext as _

from alokasi.services import send_email
from persuratan import enums
from persuratan.models import Official, PersuratanSettings, StaffSignup
from utils.group_permissions import UserGroup

MAX_SIGNATURE_UPLOAD = 2 * 1024 * 1024
SIGNATURE_BOX = (900, 400)
# Batas tanda tangan tersimpan modul dokumen (300 KB) dengan sedikit ruang.
MAX_SIGNATURE_PNG = 290 * 1024


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValidationError(message)


def _absolute(path: str) -> str:
    from django.conf import settings

    return (getattr(settings, "OFFICER_UI_URL", "") or "").rstrip("/") + path


def email_allowed(email: str) -> bool:
    domains = PersuratanSettings.load().domain_list()
    email = (email or "").strip().lower()
    return bool(domains) and any(email.endswith("@" + d) for d in domains)


def _split_name(name: str) -> tuple[str, str]:
    first, _sep, last = name.strip().partition(" ")
    return first[:150], last[:150]


def _email_taken(email: str) -> bool:
    User = get_user_model()
    return (
        User.objects.filter(email__iexact=email).exists()
        or User.objects.filter(username__iexact=email).exists()
    )


@transaction.atomic
def register(*, email, name, position, unit, password) -> StaffSignup:
    email = email.strip().lower()
    require(email_allowed(email), _("Gunakan surel domain perusahaan yang terdaftar."))
    require(
        not _email_taken(email), _("Surel ini sudah punya akun. Pakai Aktivasi akun.")
    )
    require(
        not StaffSignup.objects.filter(
            email__iexact=email, status=enums.SignupStatus.PENDING
        ).exists(),
        _("Pendaftaran surel ini sedang menunggu persetujuan Administrator."),
    )
    signup = StaffSignup.objects.create(
        email=email,
        name=name.strip()[:255],
        position=position.strip()[:255],
        unit=unit.strip()[:255],
        password=make_password(password),
    )
    admins = get_user_model().objects.filter(
        is_active=True, groups__pk=UserGroup.PAAKAYTTAJA
    )
    emails = sorted({u.email for u in admins if u.email})
    url = _absolute(reverse("admin:persuratan_staffsignup_changelist"))
    transaction.on_commit(
        lambda: send_email(
            emails,
            _("Pendaftaran akun persuratan baru"),
            _("%(name)s <%(email)s> mendaftar. Setujui atau tolak di %(url)s")
            % {"name": signup.name, "email": email, "url": url},
        )
    )
    return signup


def _staff_group() -> Group:
    group, _created = Group.objects.get_or_create(
        pk=UserGroup.STAF_PERSURATAN, defaults={"name": "Staf Persuratan"}
    )
    return group


@transaction.atomic
def approve_signup(signup: StaffSignup, admin_user):
    signup = StaffSignup.objects.select_for_update().get(pk=signup.pk)
    require(
        signup.status == enums.SignupStatus.PENDING, _("Pendaftaran sudah diputuskan.")
    )
    require(not _email_taken(signup.email), _("Surel ini sudah punya akun."))
    first, last = _split_name(signup.name)
    user = get_user_model().objects.create(
        username=signup.email,
        email=signup.email,
        first_name=first,
        last_name=last,
        password=signup.password,
        is_active=True,
    )
    user.groups.add(_staff_group())
    Official.objects.update_or_create(
        user=user, defaults={"position": signup.position, "unit": signup.unit}
    )
    signup.status = enums.SignupStatus.APPROVED
    signup.decided_at = timezone.now()
    signup.decided_by = admin_user
    signup.user = user
    signup.password = ""
    signup.save()
    login = _absolute(reverse("admin:login"))
    transaction.on_commit(
        lambda: send_email(
            [signup.email],
            _("Akun persuratan aktif"),
            _("Akun Anda sudah disetujui. Masuk di %s dengan surel dan sandi Anda.")
            % login,
        )
    )
    return user


@transaction.atomic
def reject_signup(signup: StaffSignup, admin_user, note: str = "") -> None:
    signup = StaffSignup.objects.select_for_update().get(pk=signup.pk)
    require(
        signup.status == enums.SignupStatus.PENDING, _("Pendaftaran sudah diputuskan.")
    )
    signup.status = enums.SignupStatus.REJECTED
    signup.decided_at = timezone.now()
    signup.decided_by = admin_user
    signup.note = note[:255]
    signup.password = ""
    signup.save()
    transaction.on_commit(
        lambda: send_email(
            [signup.email],
            _("Pendaftaran akun persuratan ditolak"),
            _("Pendaftaran Anda tidak disetujui. %s") % (note or ""),
        )
    )


# --------------------------------------------------------------------------
# Aktivasi akun (atur sandi pertama lewat tautan surel)
# --------------------------------------------------------------------------


def _activation_user(email: str):
    """Akun persuratan aktif yang belum pernah punya sandi."""
    user = (
        get_user_model()
        .objects.filter(email__iexact=(email or "").strip(), is_active=True)
        .first()
    )
    if user is None or user.has_usable_password():
        return None
    if not Official.objects.filter(user=user, is_active=True).exists():
        return None
    return user


def activation_link(user) -> str:
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    return _absolute(reverse("persuratan-activate-confirm", args=[uid, token]))


def send_activation(email: str) -> bool:
    """Kirim tautan atur sandi bila surel cocok; hasilnya tidak ditampilkan
    ke pemohon (agar keberadaan akun tidak bisa ditebak)."""
    user = _activation_user(email)
    if user is None:
        return False
    link = activation_link(user)
    send_email(
        [user.email],
        _("Aktivasi akun persuratan"),
        _("Buat sandi akun Anda lewat tautan berikut (berlaku terbatas):\n%s") % link,
    )
    return True


# --------------------------------------------------------------------------
# Gambar tanda tangan
# --------------------------------------------------------------------------


def _png_data_uri(data: bytes) -> str:
    from PIL import Image, UnidentifiedImageError

    require(len(data) <= MAX_SIGNATURE_UPLOAD, _("Maksimal 2 MB."))
    try:
        image = Image.open(io.BytesIO(data))
        require(image.format in ("PNG", "JPEG"), _("Berkas bukan PNG/JPG."))
        require(
            image.width <= 6000 and image.height <= 6000, _("Resolusi terlalu besar.")
        )
        image.load()
    except (UnidentifiedImageError, OSError) as error:
        raise ValidationError(_("Berkas bukan PNG/JPG.")) from error
    image = image.convert("RGBA")
    image.thumbnail(SIGNATURE_BOX)
    raw = _encode_png(image)
    if len(raw) > MAX_SIGNATURE_PNG:
        # Foto/scan berwarna: kecilkan palet agar muat batas tanda tangan.
        raw = _encode_png(image.quantize(colors=32))
    require(len(raw) <= MAX_SIGNATURE_PNG, _("Gambar tanda tangan terlalu rumit."))
    return "data:image/png;base64," + base64.b64encode(raw).decode()


def _encode_png(image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def save_signature_upload(user, upload, name: str = ""):
    """Simpan gambar tanda tangan unggahan (PNG/JPG) sebagai tanda tangan tersimpan."""
    from dokumen.signing import save_signature

    data = upload.read()
    data_uri = _png_data_uri(data)
    name = (name or user.get_full_name() or user.email or user.username).strip()
    return save_signature(user, name, data_uri)
