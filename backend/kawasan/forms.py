from django import forms
from django.contrib.auth import get_user_model
from django.utils.translation import gettext_lazy as _

from kawasan.models import Directorate, KawasanTask, Lot, LotLetter, Stage, Zone

DATE_INPUT = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")


def pic_choices(lot):
    """Petugas yang dapat menjadi PIC internal lot (PIC saat ini tetap ikut)."""
    users = get_user_model().objects
    staff = users.filter(is_active=True, is_staff=True)
    if lot.pic_internal_id:
        staff = staff | users.filter(pk=lot.pic_internal_id)
    return staff


class ErrorTextMixin:
    def errors_text(self) -> str:
        parts = []
        for name, errors in self.errors.items():
            label = self.fields[name].label if name in self.fields else ""
            for error in errors:
                parts.append(f"{label}: {error}" if label else str(error))
        return " ".join(parts)


class LetterForm(ErrorTextMixin, forms.ModelForm):
    class Meta:
        model = LotLetter
        fields = (
            "date",
            "direction",
            "number",
            "party",
            "subject",
            "stage",
            "link",
            "file",
        )
        widgets = {"date": DATE_INPUT}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["stage"].queryset = Stage.objects.all()
        self.fields["stage"].to_field_name = "order"


class LotEditForm(ErrorTextMixin, forms.ModelForm):
    """Data lot yang diubah dari ruang kerja. Tahap dan jalur HPL/PL/C&C punya
    aksi sendiri (tercatat di riwayat), jadi tidak ada di sini."""

    # Kolom selebar dialog; sisanya dua kolom berdampingan.
    WIDE = ("public_name", "utility_needs", "internal_note")

    class Meta:
        model = Lot
        fields = (
            "region",
            "zone",
            "sublot",
            "island",
            "land_use",
            "free_zone_status",
            "public_name",
            "public_visibility",
            "ipl_rate_per_m2_year",
            "investor_name",
            "business_field",
            "building_plan",
            "investment_value",
            "workforce",
            "start_date",
            "term_years",
            "pic_internal",
            "pic_investor",
            "investor_contact",
            "utility_needs",
            "internal_note",
        )
        widgets = {
            "start_date": DATE_INPUT,
            "internal_note": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["pic_internal"].queryset = pic_choices(self.instance)
        self.fields["zone"].queryset = Zone.objects.select_related("region")

    def clean(self):
        data = super().clean()
        zone, region = data.get("zone"), data.get("region")
        if zone is not None and region is None:
            data["region"] = zone.region
        elif zone is not None and zone.region_id != region.pk:
            self.add_error(
                "zone", _("Zona ini bukan bagian dari wilayah yang dipilih.")
            )
        return data


class TaskForm(ErrorTextMixin, forms.ModelForm):
    WIDE = ("title", "note")

    class Meta:
        model = KawasanTask
        fields = ("title", "lot", "directorate", "assignee", "due_date", "note")
        widgets = {"due_date": DATE_INPUT, "note": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["lot"].queryset = Lot.objects.select_related("plot")
        self.fields["directorate"].queryset = Directorate.objects.filter(is_active=True)
        self.fields["assignee"].queryset = get_user_model().objects.filter(
            is_active=True, is_staff=True
        )
        self.fields["assignee"].label = _("PIC")
