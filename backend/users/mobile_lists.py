"""Record lists for the native apps: the officer's list, filters and order.

Django's own change list decides what a filter or an order means and which
parameters are allowed, so the apps and the office pages always agree.
"""

import copy
from enum import Enum
from urllib.parse import parse_qsl

from django.contrib.admin.options import IncorrectLookupParameters
from django.contrib.admin.utils import label_for_field, lookup_field
from django.core.exceptions import FieldDoesNotExist, SuspiciousOperation
from django.db.models import DateField, DecimalField, Model
from django.http import QueryDict
from enumfields.admin import EnumFieldListFilter
from enumfields.fields import EnumFieldMixin
from rest_framework.exceptions import ValidationError

from users.mobile_blocks import plain, tone_of
from users.mobile_details import acquisition_fields, is_status

OLD_COLUMNS = 5  # Apps before 1.1.0 print these values in one line.
COLUMNS = 7
MAX_FACTS = 3
MAX_CHOICES = 300
OWN_PARAMETERS = {"page", "q"}
EMPTY = {"", "-", "–", "—", "None"}


def _with_list_related(ma, raw, qs):
    """Relasi yang dipakai kolom daftar dan judul baris diambil dalam satu
    kueri, seperti daftar panel admin (tanpa ini 30 baris = 30+ kueri)."""
    related = ma.get_list_select_related(raw)
    if related is True:
        return qs.select_related()
    if related:
        return qs.select_related(*related)
    columns = {
        name
        for name in list(ma.get_list_display(raw))[:COLUMNS]
        if isinstance(name, str)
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


# Fields of a record type without its own office list (leases, acquisition):
# housekeeping is left out, and only these relations make a useful filter.
HOUSEKEEPING = {"id", "created_at", "modified_at", "deleted", "deleted_at"}
GROUPING = {"type", "state", "project", "service_unit", "municipality", "category"}


def _default_columns(model, visible):
    """Status, relations, dates and amounts, in that order."""
    fields = [
        f
        for f in model._meta.concrete_fields
        if f.name not in HOUSEKEEPING and not f.primary_key and visible(f.name)
    ]
    picked = [f.name for f in fields if f.choices][:2]
    picked += [
        f.name
        for f in fields
        if f.many_to_one and f.related_model._meta.label_lower != "users.user"
    ][:2]
    picked += [f.name for f in fields if isinstance(f, DateField)][:2]
    picked += [f.name for f in fields if isinstance(f, DecimalField)][:1]
    filters = [
        (f.name, EnumFieldListFilter) if isinstance(f, EnumFieldMixin) else f.name
        for f in fields
        if f.choices
    ]
    filters += [f.name for f in fields if f.many_to_one and f.name in GROUPING]
    return list(dict.fromkeys(picked)), list(dict.fromkeys(filters))


class RecordList:
    def __init__(self, request, raw, ma):
        self.request = request
        self.raw = raw
        self.ma = ma
        self._allowed = None
        if ma.model._meta.app_label == "pengadaan":
            self._allowed = acquisition_fields(ma.model, request)
        if tuple(ma.get_list_display(raw)) == ("__str__",):
            columns, filters = _default_columns(ma.model, self.visible)
            self.ma = copy.copy(ma)
            self.ma.list_display = ("__str__", *columns)
            self.ma.list_filter = ma.list_filter or filters
        self.params = {
            key: value
            for key, value in request.query_params.items()
            if key not in OWN_PARAMETERS
        }
        ma = self.ma
        self._fields = {f.name: f for f in ma.model._meta.fields}
        self.changelist = self._changelist()
        self._check_parameters()
        self.queryset = _with_list_related(ma, raw, self.changelist.queryset)

    def _changelist(self):
        query = QueryDict(mutable=True)
        query.update(self.params)
        search = self.request.query_params.get("q", "")[:200]
        if search:
            query["q"] = search
        self.raw.GET = query
        try:
            return self.ma.get_changelist_instance(self.raw)
        except (IncorrectLookupParameters, SuspiciousOperation):
            raise ValidationError({"detail": "Saringan tidak dikenal."})

    def _check_parameters(self):
        """Only filters that the app offers: a hidden field may not be guessed
        by filtering on it."""
        offered = {"o"}
        for spec in self._specs():
            offered.update(spec.expected_parameters())
        if set(self.params) - offered - self._linked_parameters():
            raise ValidationError({"detail": "Saringan tidak dikenal."})

    def _linked_parameters(self):
        """Relations that office pages link with, e.g. ``?asset__id__exact=2``."""
        names = set()
        for field in self.ma.model._meta.concrete_fields:
            if field.is_relation and self.visible(field.name):
                names |= {f"{field.name}__id__exact", f"{field.name}__exact"}
                names |= {field.name, f"{field.name}__id"}
        return names

    def visible(self, name):
        from users.mobile_api import private_field, readable_field

        if self._allowed is not None and name in self._model_names():
            if name not in self._allowed:
                return False
        return not private_field(name) and readable_field(
            self.request.user, self.ma.model, name
        )

    def _model_names(self):
        return {f.name for f in self.ma.model._meta.get_fields()}

    # ------------------------------------------------------------ tools
    def _specs(self):
        for spec in self.changelist.filter_specs:
            field = getattr(spec, "field", None)
            path = getattr(spec, "field_path", "") or ""
            name = path.split("__")[0] or getattr(field, "name", "")
            if not name or self.visible(name):
                yield spec

    def filters(self):
        found = []
        for spec in self._specs():
            names = set(spec.expected_parameters())
            choices, active = [], False
            for choice in spec.choices(self.changelist):
                if "query_string" not in choice:
                    continue
                pairs = parse_qsl(choice["query_string"].lstrip("?"), True)
                params = {k: v for k, v in pairs if k in names}
                choices.append({"label": plain(choice["display"]), "params": params})
                if choice["selected"]:
                    choices[-1]["selected"] = True
                    active = active or bool(params)
            if 1 < len(choices) <= MAX_CHOICES:
                title = plain(spec.title)
                found.append(
                    {
                        "label": title[:1].upper() + title[1:],
                        "params": sorted(names),
                        "choices": choices,
                        "active": active,
                    }
                )
        return found

    def sorts(self):
        """``o=2`` orders by column 2, ``o=-2`` the other way round."""
        found = []
        current = self.params.get("o", "")
        for index, name in enumerate(self.changelist.list_display):
            if index > COLUMNS or name == "action_checkbox" or not self.visible(name):
                continue
            if self.changelist.get_ordering_field(name) is None:
                continue
            label = self._label(name)
            if not label:
                continue
            entry = {"value": str(index), "label": label}
            if current.lstrip("-") == str(index):
                entry["selected"] = "desc" if current.startswith("-") else "asc"
            found.append(entry)
        return found

    def _label(self, name):
        try:
            text = plain(label_for_field(name, self.ma.model, self.ma))
        except (AttributeError, FieldDoesNotExist):
            return ""
        return text[:1].upper() + text[1:]

    # ------------------------------------------------------------ rows
    def rows(self, page, size):
        from users.mobile_api import native_id, object_label

        columns = [
            name
            for name in list(self.ma.get_list_display(self.raw))[:COLUMNS]
            if self.visible(name)
        ]
        old = list(self.ma.get_list_display(self.raw))[:OLD_COLUMNS]
        rows = []
        for obj in self.queryset[(page - 1) * size : page * size]:
            title = object_label(obj, self.request.user)
            values = {name: self._value(obj, name) for name in columns}
            rows.append(
                {
                    "id": native_id(obj.pk),
                    "title": title,
                    "values": [values[name] for name in old if name in values],
                    "item": self._item(obj, plain(title), values),
                }
            )
        return rows

    def _value(self, obj, name):
        from users.mobile_api import list_value, object_label

        try:
            _, _, value = lookup_field(name, obj, self.ma)
        except (AttributeError, TypeError, ValueError):
            return ""
        if isinstance(value, Model):
            return object_label(value, self.request.user)
        if isinstance(value, Enum):
            return str(getattr(value, "label", value.value))
        return list_value(value)

    def _item(self, obj, title, values):
        """One list row: name, status, and the facts that the name lacks."""
        item, facts = {"title": title}, []
        for name, value in values.items():
            label, field = self._label(name), self._fields.get(name)
            if field is not None and field.choices:
                shown = getattr(obj, f"get_{field.name}_display", None)
                value = shown() if shown else value
            if isinstance(value, bool):
                value = "Ya" if value else "Tidak"
            text = plain(value)
            if text in EMPTY or text in title:
                continue
            if "badge" not in item and is_status(name, label):
                key = getattr(obj, field.name) if field is not None else ""
                item["badge"] = {"text": text, "tone": tone_of(key, text)}
            elif name != "__str__":
                facts.append({"label": label, "value": text})
        item["facts"] = facts[:MAX_FACTS]
        return item
