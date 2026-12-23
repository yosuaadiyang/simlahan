from django.core.exceptions import ValidationError
from django.db.models import ForeignObjectRel


def _required_columns(model):
    """Kolom wajib (NOT NULL, tidak boleh kosong, tanpa nilai bawaan)."""
    for field in model._meta.concrete_fields:
        if (
            field.null
            or field.blank
            or field.primary_key
            or field.has_default()
            or getattr(field, "auto_now", False)
            or getattr(field, "auto_now_add", False)
            or not field.editable
        ):
            continue
        yield field


class FieldPermissionsAdminMixin:
    """Makes fields readonly or excluded according to the field permissions"""

    # Isian wajib yang tidak diisi pengguna karena diisi otomatis di save_model.
    autofilled_fields: tuple[str, ...] = ()

    def get_form(self, request, obj=None, change=False, **kwargs):
        form_class = super().get_form(request, obj, change=change, **kwargs)
        if obj is not None:
            return form_class
        model = self.model
        autofilled_fields = self.autofilled_fields

        class GuardedForm(form_class):
            # Tanpa hak ubah atas isian wajib, menambah data dari panel admin
            # akan gagal di basis data (galat 500). Laporkan sebagai galat
            # formulir agar pengguna tahu harus memakai aplikasi utama.
            def clean(self):
                cleaned = super().clean()
                missing = [
                    str(field.verbose_name)
                    for field in _required_columns(model)
                    if field.name not in self.fields
                    and field.name not in autofilled_fields
                    and getattr(self.instance, field.attname, None) in (None, "")
                ]
                if missing:
                    raise ValidationError(
                        "Data ini tidak bisa ditambahkan dari panel admin dengan "
                        "hak akses Anda karena isian wajib berikut tidak dapat "
                        "Anda isi: {}. Tambahkan lewat aplikasi utama atau minta "
                        "administrator.".format(", ".join(missing))
                    )
                return cleaned

        GuardedForm.__name__ = form_class.__name__
        return GuardedForm

    def get_readonly_fields(self, request, obj=None):
        from .registry import field_permissions

        if not field_permissions.in_registry(self.model):
            return self.readonly_fields

        result = list(self.readonly_fields) if self.readonly_fields else []

        for field in field_permissions.get_model_fields(self.model):
            field_name = field.name

            # Relasi balik (termasuk ManyToManyRel) bukan kolom formulir; menjadikannya
            # readonly membuat admin gagal (500) saat menampilkan nilainya.
            if isinstance(field, ForeignObjectRel):
                continue

            if not request.user.has_perm(
                "{}.view_{}_{}".format(
                    self.model._meta.app_label, self.model._meta.model_name, field_name
                )
            ):
                continue

            if not request.user.has_perm(
                "{}.change_{}_{}".format(
                    self.model._meta.app_label, self.model._meta.model_name, field_name
                )
            ):
                result.append(field_name)

        return result

    def get_exclude(self, request, obj=None):
        from .registry import field_permissions

        if not field_permissions.in_registry(self.model):
            return self.exclude

        result = list(self.exclude) if self.exclude else []

        for field in field_permissions.get_model_fields(self.model):
            field_name = field.name

            if request.user.has_perm(
                "{}.change_{}_{}".format(
                    self.model._meta.app_label, self.model._meta.model_name, field_name
                )
            ):
                continue

            if not request.user.has_perm(
                "{}.view_{}_{}".format(
                    self.model._meta.app_label, self.model._meta.model_name, field_name
                )
            ):
                result.append(field_name)

        return result

    def get_fields(self, request, obj=None):
        from .registry import field_permissions

        fields = super().get_fields(request, obj)

        # Hanya model yang terdaftar memiliki izin per isian. Untuk model lain
        # (mis. tabel master nama) izin view_<model>_<isian> tidak pernah ada,
        # sehingga dulu semua isian hilang bagi pengguna bukan superuser.
        if not self.model or not field_permissions.in_registry(self.model):
            return fields

        controlled = {f.name for f in field_permissions.get_model_fields(self.model)}
        field_names = [name for name in fields if name in controlled]

        app_label, model_name = self.model._meta.app_label, self.model._meta.model_name
        for field_name in field_names:
            # Sama seperti serializer API: hak ubah isian juga berarti boleh
            # melihatnya. Tanpa ini grup yang hanya diberi hak ubah (mis.
            # Administrator) mendapat formulir admin kosong dan menyimpan baris
            # tanpa isian wajib (galat 500).
            if not request.user.has_perm(
                f"{app_label}.view_{model_name}_{field_name}"
            ) and not request.user.has_perm(
                f"{app_label}.change_{model_name}_{field_name}"
            ):
                fields.remove(field_name)

        return fields
