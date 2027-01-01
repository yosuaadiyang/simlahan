from django.utils.encoding import force_str
from django.utils.translation import gettext_lazy as _
from enumfields.drf import EnumField
from rest_framework.fields import ChoiceField, DecimalField
from rest_framework.metadata import SimpleMetadata
from rest_framework.relations import PrimaryKeyRelatedField

from field_permissions.metadata import FieldPermissionsMetadataMixin
from leasing.models.contact import Contact
from leasing.models.decision import Decision
from leasing.models.inspection import Inspection
from leasing.models.invoice import Invoice, InvoiceSet
from leasing.models.land_area import LeaseArea
from leasing.models.lease import Lease
from leasing.models.tenant import Tenant
from leasing.permissions import PerMethodPermission
from users.models import User

ALL_METHODS = {
    "GET": False,
    "OPTIONS": False,
    "HEAD": False,
    "POST": False,
    "PUT": False,
    "PATCH": False,
    "DELETE": False,
}


class FieldsMetadata(FieldPermissionsMetadataMixin, SimpleMetadata):
    """Returns metadata for all the fields and the possible choices in the
    serializer even when the fields are read only.

    Additionally adds decimal_places and max_digits info for DecimalFields."""

    def determine_metadata(self, request, view, serializer=None):
        metadata = super().determine_metadata(request, view)

        if not serializer and hasattr(view, "get_serializer"):
            serializer = view.get_serializer()

        if serializer:
            metadata["fields"] = self.get_serializer_info(serializer)

            # Determine allowed methods for model views
            if hasattr(serializer, "Meta") and serializer.Meta.model:

                method_permissions = ALL_METHODS.copy()

                for permission in view.get_permissions():
                    if not hasattr(permission, "get_required_permissions"):
                        continue

                    for method in method_permissions.keys():
                        perms = permission.get_required_permissions(
                            method, serializer.Meta.model
                        )
                        method_permissions[method] = request.user.has_perms(perms)

                metadata["methods"] = method_permissions

        # Determine methods the user has permission to for custom views
        # and viewsets that are using PerMethodPermission (or a subclass of it).
        for permission_class in view.permission_classes:
            if not (
                isinstance(permission_class, type)
                and issubclass(permission_class, PerMethodPermission)
            ):
                continue
            permission = permission_class()
            metadata["methods"] = {
                method.upper(): permission.allows_method(request, method.upper(), view)
                for method in {*view.allowed_methods, *_detail_methods(view)}
            }

        return metadata

    def get_field_info(self, field):
        field_info = super().get_field_info(field)

        if isinstance(field, DecimalField):
            field_info["decimal_places"] = field.decimal_places
            field_info["max_digits"] = field.max_digits

        # Kludge for translating language names
        if isinstance(field, ChoiceField) and field.field_name == "language":
            field_info["choices"] = [
                {"value": choice_value, "display_name": _(choice_name).capitalize()}
                for choice_value, choice_name in field.choices.items()
            ]

            field_info["choices"].sort(key=lambda x: x["display_name"])

        if isinstance(field, PrimaryKeyRelatedField) and (
            getattr(field, "queryset", None) is None or _is_pengadaan_serializer(field)
        ):
            # Field read-only (tanpa queryset) atau modul pengadaan: pilihan
            # dimuat UI melalui endpoint daftar masing-masing (bisa ribuan
            # entri, mis. 7.285 kecamatan).
            return field_info

        if isinstance(field, PrimaryKeyRelatedField) or isinstance(field, EnumField):
            # TODO: Make configurable
            if hasattr(field, "queryset") and field.queryset.model in (
                User,
                Lease,
                Contact,
                Decision,
                Invoice,
                InvoiceSet,
                LeaseArea,
                Tenant,
                Inspection,
            ):
                return field_info

            field_info["choices"] = [
                {
                    "value": choice_value,
                    "display_name": force_str(choice_name, strings_only=True),
                }
                for choice_value, choice_name in field.choices.items()
            ]

        return field_info


def _detail_methods(view) -> set[str]:
    """Metode ubah/hapus satu baris. OPTIONS dipanggil di alamat daftar, padahal
    halaman detail memakai metadata yang sama untuk tombol Ubah dan Hapus."""
    handlers = {"PUT": "update", "PATCH": "partial_update", "DELETE": "destroy"}
    return {method for method, name in handlers.items() if hasattr(view, name)}


def _is_pengadaan_serializer(field) -> bool:
    model = getattr(getattr(field.parent, "Meta", None), "model", None)
    return model is not None and model._meta.app_label == "pengadaan"
