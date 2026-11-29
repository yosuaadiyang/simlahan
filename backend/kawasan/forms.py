from django import forms
from django.contrib.auth import get_user_model
from django.utils.translation import gettext_lazy as _

from kawasan.models import Directorate, KawasanTask, Lot, LotLetter, Stage

DATE_INPUT = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")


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


class TaskForm(ErrorTextMixin, forms.ModelForm):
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
