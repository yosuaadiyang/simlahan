"""Siapa boleh memakai persuratan dan melihat/menindaklanjuti surat apa."""

from django.contrib.auth import get_user_model
from django.db.models import Q

from persuratan import enums
from persuratan.models import Letter, Official
from utils.group_permissions import UserGroup

USER_GROUPS = (UserGroup.PAAKAYTTAJA, UserGroup.STAF_PERSURATAN)


def _group_ids(user) -> set[int]:
    cached = getattr(user, "_persuratan_groups", None)
    if cached is None:
        cached = set(user.groups.values_list("pk", flat=True))
        user._persuratan_groups = cached
    return cached


def is_admin(user) -> bool:
    """Administrator SimLahan mengelola data induk persuratan."""
    if not (user and user.is_authenticated and user.is_active):
        return False
    return user.is_superuser or UserGroup.PAAKAYTTAJA in _group_ids(user)


def can_use(user) -> bool:
    if not (user and user.is_authenticated and user.is_active and user.is_staff):
        return False
    if user.is_superuser:
        return True
    if not _group_ids(user).intersection(USER_GROUPS):
        return False
    profile = Official.objects.filter(user=user).first()
    return profile is None or profile.is_active


def official(user) -> Official:
    """Profil persuratan pengguna (dibuat otomatis untuk pengguna yang berhak)."""
    profile, _created = Official.objects.get_or_create(user=user)
    return profile


def is_control(user) -> bool:
    if not can_use(user):
        return False
    if is_admin(user):
        return True
    return Official.objects.filter(
        user=user, is_document_control=True, is_active=True
    ).exists()


def sees_all(user) -> bool:
    return is_control(user) or (
        can_use(user) and user.has_perm("persuratan.view_all_letter")
    )


def visible_letters(user):
    if not can_use(user):
        return Letter.objects.none()
    if sees_all(user):
        return Letter.objects.all()
    # Draf hanya terlihat pembuatnya; pejabat di jalur melihatnya setelah dikirim.
    involved = (Q(steps__user=user) | Q(signer1=user) | Q(signer2=user)) & ~Q(
        status=enums.Status.DRAFT
    )
    return Letter.objects.filter(Q(creator=user) | involved).distinct()


def can_view(user, letter: Letter) -> bool:
    return visible_letters(user).filter(pk=letter.pk).exists()


def can_edit(user, letter: Letter) -> bool:
    return can_use(user) and letter.creator_id == user.pk and letter.is_editable


def approvers():
    """Akun yang boleh dipilih sebagai pemeriksa atau penanda tangan."""
    return (
        get_user_model()
        .objects.filter(
            is_active=True,
            is_staff=True,
            pejabat__is_active=True,
            pejabat__can_approve=True,
        )
        .filter(Q(is_superuser=True) | Q(groups__in=USER_GROUPS))
        .distinct()
        .select_related("pejabat")
        .order_by("first_name", "last_name", "username")
    )


def control_users():
    User = get_user_model()
    return User.objects.filter(is_active=True).filter(
        Q(pejabat__is_active=True, pejabat__is_document_control=True)
    )


def waiting_for(user):
    """Surat yang sedang menunggu keputusan ``user`` (gilirannya sekarang)."""
    candidates = Letter.objects.filter(
        status__in=enums.ROUTING_STATUSES,
        steps__user=user,
        steps__status=enums.StepStatus.WAITING,
    ).distinct()
    return [
        letter
        for letter in candidates.select_related("letter_type", "creator")
        if (step := letter.current_step()) is not None and step.user_id == user.pk
    ]
