"""Readable view of a record for the native apps.

The apps open a record as a page to read, with the form one tap away. The same
fields as the officer's page are shown, under the same field permissions, with
display values, and everything that has a record of its own can be tapped.
"""

import re
from enum import Enum
from html import unescape

from django.contrib import admin
from django.contrib.admin.utils import (
    flatten_fieldsets,
    label_for_field,
    lookup_field,
)
from django.core.exceptions import FieldDoesNotExist
from django.db.models import FileField, JSONField, Manager, Model, QuerySet
from django.forms.models import _get_foreign_key
from django.utils.safestring import SafeString

from users.mobile_blocks import plain, plain_lines, tone_of

MAX_RELATED = 30
MAX_FACTS = 6
UNNAMED = re.compile(r"\w object \(\d+\)$")  # A model without a readable name.
HREF = re.compile(r"""href=["']([^"']+)["']""")


def _model_field(model, name):
    try:
        return model._meta.get_field(name)
    except (FieldDoesNotExist, TypeError):
        return None


def is_status(name, label):
    """True for the field that says how far a record is."""
    return str(name).startswith(("status", "state")) or label.lower().startswith(
        "status"
    )


def capitalized(text):
    return text[:1].upper() + text[1:]


class Reader:
    """Values of one record as the signed-in user may see them."""

    def __init__(self, request, raw):
        self.request = request
        self.raw = raw

    def visible(self, model, name):
        from users.mobile_api import private_field, readable_field

        return not private_field(name) and readable_field(
            self.request.user, model, name
        )

    def text(self, value):
        """A value as a person reads it; empty when there is nothing to show."""
        from users.mobile_api import list_value, object_label

        if value is None or value == "":
            return ""
        if isinstance(value, bool):
            return "Ya" if value else "Tidak"
        if isinstance(value, Enum):
            return str(getattr(value, "label", value.value))
        if isinstance(value, Model):
            return plain(object_label(value, self.request.user))
        if isinstance(value, (Manager, QuerySet)):
            labels = [self.text(o) for o in value.all()[:MAX_RELATED]]
            return ", ".join(labels)
        if isinstance(value, dict):
            pairs = ((capitalized(str(k)), self.text(v)) for k, v in value.items())
            return "\n".join(f"{k}: {v}" for k, v in pairs if v)
        if isinstance(value, (list, tuple, set)):
            return ", ".join(t for v in value if (t := self.text(v)))
        return plain_lines(str(list_value(value)))

    def link(self, value):
        """The record screen of a related object, when the user may open it."""
        from users.mobile_api import APPS, LABELS, native_id

        if not isinstance(value, Model):
            return {}
        meta = value._meta
        model_admin = admin.site._registry.get(type(value))
        if model_admin is None or meta.app_label not in APPS:
            return {}
        if not model_admin.has_view_permission(self.raw, value):
            return {}
        if not model_admin.get_queryset(self.raw).filter(pk=value.pk).exists():
            return {}
        target = {
            "screen": "record",
            "key": meta.label_lower,
            "label": capitalized(str(meta.verbose_name_plural)),
            "module": LABELS[meta.app_label],
            "id": native_id(value.pk),
        }
        return {"open": target}

    def look_up(self, owner, obj, name):
        """``(field, label, value)`` or ``None`` when it can't be read."""
        try:
            field, _, value = lookup_field(name, obj, owner)
            label = label_for_field(name, type(obj), owner)
        except (AttributeError, TypeError, ValueError, FieldDoesNotExist):
            return None
        if field is not None and getattr(field, "choices", None):
            value = getattr(obj, f"get_{field.name}_display", lambda: value)()
        return field, capitalized(plain(label)), value

    def page_link(self, value):
        """Address inside a cell that the office page prints as a link."""
        from users.mobile_blocks import Links
        from users.mobile_workflows import target_path

        match = HREF.search(value) if isinstance(value, SafeString) else None
        if not match:
            return {}
        links = Links(self.request, "/admin/", target_path)
        return links.to(unescape(match.group(1))) or {}

    def fact(self, owner, obj, name, linked=True):
        """``{label, value, open?, tone?}``, or a map, or ``None`` if empty."""
        from users.mobile_api import geometry_json

        found = self.look_up(owner, obj, name)
        if found is None:
            return None
        field, label, value = found
        if isinstance(field, FileField):
            return None  # Opened through the record's attachments.
        if hasattr(value, "geojson"):
            return {"type": "map", "label": label, "geometry": geometry_json(value)}
        if isinstance(field, JSONField) and not isinstance(value, (dict, list, str)):
            return None
        text = self.text(value)
        if not text or text in {"-", "–", "—"} or UNNAMED.search(text):
            return None
        fact = {"label": label, "value": text, **self.page_link(value)}
        if linked:
            fact.update(self.link(value))
        if is_status(name, label):
            fact["tone"] = tone_of(getattr(obj, str(name), ""), text)
        return fact


def _names(ma, raw, obj, fields):
    excluded = set(ma.get_exclude(raw, obj) or ())
    return [
        n for n in flatten_fieldsets([("", {"fields": fields})]) if n not in excluded
    ]


def acquisition_fields(model, request):
    """Fields the acquisition API would show this user, ``None`` elsewhere."""
    from users.mobile_pengadaan import view

    service = view(model, request)
    if service is None:
        return None
    serializer = service.get_serializer()
    names = set(serializer.fields)
    if not request.user.has_perm("pengadaan.view_sensitive_personal_data"):
        names -= set(getattr(serializer, "sensitive_fields", ()))
    return names


def _section(reader, ma, obj, title, names):
    facts, maps = [], []
    for name in names:
        fact = reader.fact(ma, obj, name)
        if fact is None:
            continue
        (maps if fact.get("type") == "map" else facts).append(fact)
    blocks = [*maps, *([{"type": "facts", "items": facts}] if facts else [])]
    if not blocks:
        return None
    section = {"type": "section", "blocks": blocks}
    if title:
        section["title"] = capitalized(plain(title))
    return section


def _related_rows(reader, ma, obj, inline):
    """Rows of an inline table, or ``None`` when it is not a plain relation."""
    if not inline.has_view_permission(reader.raw, obj) or not hasattr(
        inline, "fk_name"
    ):
        return None
    try:
        relation = _get_foreign_key(ma.model, inline.model, fk_name=inline.fk_name)
    except ValueError:
        return None
    queryset = inline.get_queryset(reader.raw).filter(**{relation.name: obj})
    names = [
        name
        for name in flatten_fieldsets(inline.get_fieldsets(reader.raw, obj))
        if name != relation.name and reader.visible(inline.model, name)
    ]
    if ma.model._meta.app_label == "pengadaan":
        allowed = acquisition_fields(inline.model, reader.request)
        names = [n for n in names if allowed is None or n in allowed]
    return queryset, _names(inline, reader.raw, obj, names)


def _short_title(title, parent):
    """A row's name without the record it belongs to."""
    rest = title[len(parent) :] if title.startswith(parent) else ""
    rest = rest.strip(" –—-/:·")
    return capitalized(rest) if re.search(r"\w", rest) else title


def _related_item(reader, inline, row, names, parent):
    from users.mobile_api import object_label

    title = _short_title(plain(object_label(row, reader.request.user)), parent)
    item = {"title": title, "subtitle": "", **reader.link(row)}
    facts = []
    for name in names:
        fact = reader.fact(inline, row, name, linked=False)
        if fact is None or fact.get("type") == "map":
            continue
        if "open" not in item and "path" not in item and "path" in fact:
            item["path"] = fact["path"]
        if fact["value"] in title or title.split(": ")[0] in fact["value"]:
            continue
        if "tone" in fact and "badge" not in item:
            item["badge"] = {"text": fact["value"], "tone": fact["tone"]}
            continue
        facts.append(fact)
    if facts:
        item["facts"] = facts[:MAX_FACTS]
    return item


def _related_sections(reader, ma, obj):
    from users.mobile_api import object_label

    sections, parent = [], plain(object_label(obj, reader.request.user))
    for inline in ma.get_inline_instances(reader.raw, obj):
        found = _related_rows(reader, ma, obj, inline)
        if found is None:
            continue
        queryset, names = found
        rows = list(queryset[:MAX_RELATED])
        if not rows:
            continue
        count = len(rows) if len(rows) < MAX_RELATED else queryset.count()
        items = [_related_item(reader, inline, row, names, parent) for row in rows]
        title = str(
            inline.verbose_name_plural or inline.model._meta.verbose_name_plural
        )
        sections.append(
            {
                "type": "section",
                "title": capitalized(plain(title)),
                "badge": {"text": str(count), "tone": "neutral"},
                "blocks": [{"type": "list", "items": items}],
            }
        )
    return sections


def status_of(reader, ma, obj):
    """The record's status as a badge: its first ``status`` field."""
    for field in ma.model._meta.fields:
        if field.name in {"status", "state"} and field.choices:
            if not reader.visible(ma.model, field.name):
                continue
            text = reader.text(reader.look_up(ma, obj, field.name)[2])
            if text:
                return {
                    "text": text,
                    "tone": tone_of(getattr(obj, field.name), text),
                }
    return None


def details(request, raw, ma, obj):
    """Blocks that show ``obj``; the same sections as the officer's page."""
    reader = Reader(request, raw)
    allowed = None
    if ma.model._meta.app_label == "pengadaan":
        allowed = acquisition_fields(ma.model, request)
    sections = []
    for title, options in ma.get_fieldsets(raw, obj):
        names = [
            name
            for name in _names(ma, raw, obj, options.get("fields", ()))
            if reader.visible(ma.model, name) and (allowed is None or name in allowed)
        ]
        section = _section(reader, ma, obj, title, names)
        if section:
            sections.append(section)
    return sections + _related_sections(reader, ma, obj)


def process_page(ma, obj, user):
    """The officer's page, when it offers more than the fields: decisions,
    messages, file versions. Plain forms have nothing to add."""
    from urllib.parse import quote

    from users.mobile_api import WORKFLOW_APPS

    meta = ma.model._meta
    if not ma.change_form_template or meta.app_label not in WORKFLOW_APPS:
        return None
    if not user.is_staff:
        return None
    return f"/admin/{meta.app_label}/{meta.model_name}/{quote(str(obj.pk))}/change/"
