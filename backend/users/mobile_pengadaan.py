"""Preserve acquisition API business rules for native forms and inlines."""

import copy
import json
from functools import lru_cache

from django import forms
from django.db.models import Model, QuerySet
from rest_framework.exceptions import ValidationError
from rest_framework.relations import ManyRelatedField


@lru_cache(maxsize=1)
def viewsets():
    from pengadaan.urls import router

    return {v.queryset.model: v for _, v, _ in router.registry}


def view(model, request, instance=None, operation="view"):
    cls = viewsets().get(model)
    if cls is None:
        return None
    local = copy.copy(request)
    local._request = copy.copy(request._request)
    local._request.method = {
        "view": "GET",
        "add": "POST",
        "change": "PATCH",
        "delete": "DELETE",
    }[operation]
    v = cls()
    v.request = local
    v.format_kwarg = None
    v.kwargs = {"pk": str(instance.pk)} if instance and instance.pk else {}
    v.action = {
        "view": "retrieve",
        "add": "create",
        "change": "partial_update",
        "delete": "destroy",
    }[operation]
    v.check_permissions(local)
    if instance and instance.pk:
        v.check_object_permissions(local, instance)
    return v


def protect(form, request):
    v = view(form._meta.model, request, form.instance)
    if v is None:
        return
    serializer = v.get_serializer(instance=form.instance if form.instance.pk else None)
    sensitive = set(getattr(serializer, "sensitive_fields", ()))
    milestone_limits = (
        hasattr(serializer, "TASK_FORCE_FIELDS")
        and form.instance.pk
        and not request.user.has_perm("pengadaan.add_acquisitionmilestone")
    )
    if milestone_limits and form.instance.code not in serializer.TASK_FORCE_CODES:
        form._native_can_save = False
    for name in list(form.fields):
        if name in sensitive and not request.user.has_perm(
            "pengadaan.view_sensitive_personal_data"
        ):
            form.fields.pop(name)
            continue
        field = serializer.fields.get(name)
        if field is None:
            if name not in {"id", "DELETE"}:
                form.fields.pop(name)
            continue
        if field.read_only:
            form.fields[name].disabled = True
        if milestone_limits and (
            name not in serializer.TASK_FORCE_FIELDS
            or getattr(form, "_native_can_save", True) is False
        ):
            form.fields[name].disabled = True
        relation = (
            field.child_relation if isinstance(field, ManyRelatedField) else field
        )
        if (
            isinstance(form.fields[name], forms.ModelChoiceField)
            and getattr(relation, "queryset", None) is not None
        ):
            form.fields[name].queryset = relation.queryset


def primitive(value):
    if isinstance(value, Model):
        return value.pk
    if isinstance(value, QuerySet):
        return [o.pk for o in value]
    if hasattr(value, "geojson"):
        return json.loads(value.geojson)
    return value


def save_form(form, request):
    instance = form.instance if form.instance.pk else None
    if instance is not None:
        # ModelForm validation mutates its Python instance. Compare business
        # changes against the persisted row, never that already-mutated object.
        reader = view(form._meta.model, request, instance)
        instance = reader.get_queryset().get(pk=instance.pk)
    v = view(form._meta.model, request, instance, "change" if instance else "add")
    serializer = v.get_serializer(instance=instance)
    values = {
        name: primitive(value)
        for name, value in form.cleaned_data.items()
        if name in serializer.fields and not serializer.fields[name].read_only
    }
    for name, field in form.fields.items():
        if isinstance(field, forms.FileField) and name not in form.files:
            values.pop(name, None)
    serializer = v.get_serializer(
        instance=instance, data=values, partial=instance is not None
    )
    try:
        serializer.is_valid(raise_exception=True)
    except ValidationError as exc:
        descriptions = []
        for name, errors in (
            exc.detail.items()
            if isinstance(exc.detail, dict)
            else [("data", exc.detail)]
        ):
            label = (
                str(form.fields[name].label or name) if name in form.fields else name
            )
            descriptions.append(label + ": " + str(errors))
        raise ValidationError({"detail": "Periksa isian. " + " ".join(descriptions)})
    if instance:
        v.perform_update(serializer)
    else:
        v.perform_create(serializer)
    form.instance = serializer.instance
    return serializer.instance


def save(form, formsets, request):
    instance = save_form(form, request)
    for fs in formsets:
        fs.instance = instance
        fs.new_objects = []
        fs.changed_objects = []
        fs.deleted_objects = []
        for child in fs.forms:
            if not child.cleaned_data:
                continue
            if child.cleaned_data.get("DELETE"):
                if child.instance.pk:
                    v = view(child._meta.model, request, child.instance, "delete")
                    fs.deleted_objects.append(child.instance)
                    v.perform_destroy(child.instance)
                continue
            if not child.has_changed():
                continue
            child.cleaned_data[fs.fk.name] = instance
            setattr(child.instance, fs.fk.name, instance)
            existing = child.instance.pk is not None
            obj = save_form(child, request)
            if existing:
                fs.changed_objects.append((obj, child.changed_data))
            else:
                fs.new_objects.append(obj)
    return instance
