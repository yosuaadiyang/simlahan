from django.contrib import admin, messages
from django.contrib.admin.utils import quote
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.db.models import Exists, OuterRef
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from rest_framework.authtoken.models import Token

from users.models import AccountDeletionRequest

User = get_user_model()


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    fieldsets = DjangoUserAdmin.fieldsets + (
        (None, {"fields": ("service_units",)}),
        (None, {"fields": ("department_name",)}),
    )
    list_display = (
        "username",
        "email",
        "first_name",
        "last_name",
        "is_staff",
        "token_exists",
    )

    def get_queryset(self, request):
        # Satu subkueri, bukan satu kueri token per baris daftar.
        return (
            super()
            .get_queryset(request)
            .annotate(_has_token=Exists(Token.objects.filter(user=OuterRef("pk"))))
        )

    @admin.display(boolean=True, description=_("Token exists"))
    def token_exists(self, obj) -> bool:
        if hasattr(obj, "_has_token"):
            return obj._has_token
        return obj.has_token()


@admin.register(AccountDeletionRequest)
class AccountDeletionRequestAdmin(admin.ModelAdmin):
    """Antrean hapus akun. Akunnya sudah terkunci; superuser menghapus akun
    (beserta data pribadi yang tidak wajib disimpan) lalu menandai selesai."""

    list_display = (
        "username",
        "full_name",
        "account_type",
        "channel",
        "requested_at",
        "completed_at",
    )
    list_filter = (
        "account_type",
        "channel",
        ("completed_at", admin.EmptyFieldListFilter),
    )
    search_fields = ("username", "email", "full_name")
    readonly_fields = (
        "account_link",
        "username",
        "email",
        "full_name",
        "account_type",
        "channel",
        "reason",
        "requested_at",
        "completed_at",
        "completed_by",
    )
    fields = readonly_fields + ("note",)
    actions = ("mark_completed",)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        # Jejak permintaan tetap disimpan walau akunnya sudah dihapus.
        return False

    @admin.display(description="Akun")
    def account_link(self, obj):
        if obj.user_id is None:
            return "Sudah dihapus"
        url = reverse("admin:users_user_change", args=[quote(obj.user_id)])
        return format_html('<a href="{}">Buka akun</a>', url)

    @admin.action(description="Tandai selesai diproses", permissions=["change"])
    def mark_completed(self, request, queryset):
        count = queryset.filter(completed_at__isnull=True).update(
            completed_at=timezone.now(), completed_by=request.user
        )
        self.message_user(
            request, f"{count} permintaan ditandai selesai.", messages.SUCCESS
        )
