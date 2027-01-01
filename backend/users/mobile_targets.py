"""Where a page address leads inside the native apps.

Officer pages that list, add or change a record have a native screen, so the
apps open that screen instead of a converted web page. Links the signed-in user
cannot open are left out.
"""

import re
from functools import lru_cache
from urllib.parse import parse_qs, parse_qsl, urlsplit

from django.contrib import admin
from django.contrib.admin.utils import unquote
from django.urls import Resolver404, resolve

OPERATIONS = ("changelist", "add", "change")


@lru_cache(maxsize=1)
def _model_pages():
    """``{"alokasi_invoice_change": (Invoice, "change")}`` for the admin."""
    from users.mobile_api import APPS

    return {
        f"{model._meta.app_label}_{model._meta.model_name}_{operation}": (
            model,
            operation,
        )
        for model in admin.site._registry
        if model._meta.app_label in APPS
        for operation in OPERATIONS
    }


def _match(path):
    try:
        return resolve(path)
    except Resolver404:
        return None


def _model_page(match):
    if match is None or match.namespace != "admin":
        return None
    return _model_pages().get(match.url_name)


def _allowed(request, model, operation):
    model_admin = admin.site._registry[model]
    if operation == "add":
        return model_admin.has_add_permission(request)
    return model_admin.has_view_permission(request)


def reachable(request, path):
    """False for links the server would answer with "no access"."""
    from operasi.auth_views import has_command_access

    user = request.user
    if path.startswith("/komando/"):
        return user.is_authenticated and has_command_access(user)
    match = _match(path)
    if match is None:
        return False
    if user.is_authenticated and getattr(match.func, "applicant_only", False):
        return hasattr(user, "pemohon")
    page = _model_page(match)
    if page:
        if not user.is_authenticated or hasattr(user, "pemohon"):
            return False
        return _allowed(request, *page)
    return True


FILE_NAME = re.compile(r"(?:^|[-_])(?:pdf|kml|download|file|attachment|photo|export)$")


def is_file(path):
    """Whether a link gives a file, so the app needs no screen for it."""
    parts = urlsplit(path)
    formats = parse_qs(parts.query).get("format", [])
    if set(formats) & {"csv", "kml", "pdf", "xlsx"}:
        return True
    name = getattr(_match(parts.path), "url_name", None) or ""
    return not name.startswith("request_") and FILE_NAME.search(name) is not None


def native_target(request, path):
    """The native screen for an address, or ``None`` for a service page."""
    from users.mobile_api import LABELS, native_id

    parts = urlsplit(path)
    if parts.path == "/komando/":
        return {"screen": "command"}
    match = _match(parts.path)
    if match is None or match.namespace != "admin":
        return None
    if match.url_name == "app_list":
        module = LABELS.get(match.kwargs.get("app_label"))
        return {"screen": "module", "module": module} if module else None
    page = _model_page(match)
    if not page:
        return None
    model, operation = page
    target = {
        "key": model._meta.label_lower,
        "label": str(model._meta.verbose_name_plural),
        "module": LABELS[model._meta.app_label],
    }
    if operation == "change":
        return {
            "screen": "record",
            **target,
            "id": native_id(unquote(match.kwargs["object_id"])),
        }
    if operation == "add":
        return {"screen": "new", **target, "initial": dict(parse_qsl(parts.query))}
    filters = [pair for pair in parse_qsl(parts.query) if pair[0] != "q"]
    search = dict(parse_qsl(parts.query)).get("q", "")
    return {"screen": "records", **target, "filters": dict(filters), "query": search}
