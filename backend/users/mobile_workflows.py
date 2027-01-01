"""Present existing server workflows as JSON consumed by native controls.

The original Django view performs every authorization check and transition.
HTML is parsed on the server; the clients never load a browser or run scripts.
"""

import json
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from django.conf import settings
from django.contrib.messages import get_messages
from django.http import Http404, QueryDict
from django.middleware.csrf import get_token
from django.urls import Resolver404, resolve
from rest_framework.response import Response

from users.middleware import SESSION_LOGIN_PATHS
from users.mobile_actions import file_ticket
from users.mobile_blocks import BlockBuilder, Links
from users.mobile_targets import native_target

PREFIXES = (
    "/portal/",
    "/admin/alokasi/",
    "/admin/asetlahan/",
    "/admin/dokumen/",
    "/admin/users/",
    "/admin/operasi/",
    "/admin/persuratan/",
    "/admin/kawasan/",
    "/komando/",
    "/aset/",
    "/akun/",
)
VOID = {
    "input",
    "img",
    "br",
    "hr",
    "meta",
    "link",
    "source",
    "area",
    "base",
    "embed",
    "param",
    "track",
    "wbr",
}
# JSON blocks handed to the apps as they are: the layered map every version
# understands, and the dedicated screen (1.0.7+) that replaces the plain page.
DATA_SCRIPTS = {"map-config": "map", "native-screen": "screen"}
EXCLUDED = {"script", "style", "nav", "header", "footer", "noscript", "template"}


@dataclass
class Node:
    tag: str
    attrs: dict = field(default_factory=dict)
    children: list = field(default_factory=list)

    def text(self):
        if self.tag in EXCLUDED:
            return ""
        return _joined(x.text() if isinstance(x, Node) else x for x in self._parts())

    def _parts(self):
        """Children without the optional line breaks inside long amounts."""
        return (x for x in self.children if getattr(x, "tag", "") != "wbr")

    def find(self, tag=None):
        if self.tag in EXCLUDED:
            return
        if tag is None or self.tag == tag:
            yield self
        for child in self.children:
            if isinstance(child, Node):
                yield from child.find(tag)

    def safe_text(self):
        if self.tag in EXCLUDED | {"input", "select", "textarea"}:
            return ""
        return _joined(
            x.safe_text() if isinstance(x, Node) else x for x in self._parts()
        )


def _joined(parts):
    """Words of neighbouring nodes, except an amount that a ``<wbr>`` split in
    two ("Rp6." + "642." + "208") and punctuation after a link."""
    text = " ".join(" ".join(parts).split())
    text = re.sub(r"(?<=\d\.) (?=\d{3}(?!\d))", "", text)
    return re.sub(r" (?=[,.;:)](?:\s|$))", "", text)


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("document")
        self.stack = [self.root]
        self.data = {}

    def handle_starttag(self, tag, attrs):
        node = Node(tag, dict(attrs))
        self.stack[-1].children.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                node = self.stack[i]
                if (
                    tag == "script"
                    and node.attrs.get("id") in DATA_SCRIPTS
                    and node.attrs.get("type") == "application/json"
                ):
                    try:
                        value = json.loads("".join(node.children))
                        if isinstance(value, dict):
                            self.data[node.attrs["id"]] = value
                    except (ValueError, TypeError):
                        pass
                self.stack = self.stack[:i]
                break

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def safe_resolve(path):
    # Resolver404 carries the whole URL pattern list, which DRF would publish
    # as the 404 body even with DEBUG off.
    try:
        return resolve(path)
    except Resolver404:
        raise Http404


def target_path(request, value, base="/"):
    if (
        not isinstance(value, str)
        or len(value) > 3000
        or "\\" in value
        or "\x00" in value
    ):
        raise Http404
    target = urlsplit(urljoin(base, value))
    host = urlsplit(request.build_absolute_uri("/")).netloc
    if target.netloc and target.netloc != host:
        raise Http404
    if target.scheme and target.scheme not in {"http", "https"}:
        raise Http404
    if (
        not target.path.startswith(PREFIXES)
        or ".." in target.path
        or "//" in target.path
        # Browser sign-in pages rely on LoginThrottleMiddleware, which only sees
        # the outer /v1/mobile/ path. Native sign-in uses /v1/mobile/auth/.
        or target.path.rstrip("/") + "/" in SESSION_LOGIN_PATHS
    ):
        raise Http404
    return target.path + ("?" + target.query if target.query else "")


def field_metadata(node, labels):
    a = node.attrs
    name = a.get("name")
    if not name or name == "csrfmiddlewaretoken":
        return None
    kind = a.get("type", "text").lower()
    if kind in {"submit", "button", "reset", "image"}:
        return None
    kind = {
        "checkbox": "boolean",
        "radio": "choice",
        "number": "number",
        "password": "password",
        "file": "file",
        "hidden": "hidden",
        "date": "date",
        "datetime-local": "datetime",
        "email": "email",
        "url": "url",
        "tel": "tel",
    }.get(kind, "text")
    value = a.get("value", "")
    choices = []
    if node.tag == "textarea":
        kind = "multiline"
        value = node.text()
    if node.tag == "select":
        kind = "multiple" if "multiple" in a else "choice"
        choices, value = _select_options(node, kind)
    if kind == "boolean":
        value = "checked" in a
    if kind == "password":
        value = ""
    if name == "signature" and kind == "hidden":
        kind = "signature"
    if a.get("data-geometri"):
        # Filled by the page's map script; the apps have their own map editor.
        kind = "geometry"
    label = (
        labels.get(a.get("id"))
        or labels.get("name:" + name)
        or a.get("data-label")
        or a.get("aria-label")
        or a.get("placeholder")
        or name.replace("_", " ")
    )
    if name == "signature":
        label = "Tanda tangan"
    return {
        "name": name,
        "label": label,
        "type": kind,
        "required": "required" in a,
        "value": value,
        "help": "",
        "choices": choices,
        "geometry_type": a.get("data-geometri", ""),
        "disabled": "disabled" in a,
        "errors": [],
        "accept": a.get("accept", ""),
        "multiple_upload": node.tag == "input" and kind == "file" and "multiple" in a,
        "maximum_files": 10,
    }


def _option_key(control):
    return f"option:{control.attrs.get('name', '')}:{control.attrs.get('value', 'on')}"


def _controls(node):
    return (n for n in node.find() if n.tag in {"input", "select", "textarea"})


def _control_names(node):
    """Names of the visible controls inside ``node``, in page order."""
    return list(
        dict.fromkeys(
            n.attrs["name"]
            for n in _controls(node)
            if n.attrs.get("name")
            and (
                n.attrs.get("type") not in {"hidden", "submit", "button"}
                or n.attrs.get("data-geometri")
            )
        )
    )


def _group_labels(content):
    """Names of option groups: <fieldset><legend> or role=group/radiogroup."""
    labels = {}
    for group in content.find():
        if group.tag == "fieldset":
            text = next((n.text() for n in group.find("legend")), "")
        elif group.attrs.get("role") in {"group", "radiogroup"}:
            text = group.attrs.get("aria-label", "")
        else:
            continue
        names = _control_names(group) if text else []
        if len(names) == 1:
            labels["group:" + names[0]] = text
    return labels


def _note_owner(chain):
    """The one control a note belongs to: its nearest wrapper with a control."""
    for node in reversed(chain[-3:]):
        names = _control_names(node)
        if names:
            return names[0] if len(names) == 1 else None
    return None


def _notes(node, chain=()):
    """``(control name, css class, note node)`` below ``node``."""
    classes = (node.attrs.get("class") or "").split()
    for kind in ("errorlist", "helptext"):
        if kind in classes:
            name = _note_owner(chain)
            if name:
                yield name, kind, node
            return
    for child in node.children:
        if isinstance(child, Node) and child.tag not in EXCLUDED:
            yield from _notes(child, (*chain, node))


def _notes_for(form):
    """Help text and validation errors printed next to each control."""
    texts, errors = {}, {}
    for name, kind, node in _notes(form):
        if kind == "helptext":
            texts.setdefault(name, node.text())
        else:
            errors.setdefault(name, []).extend(
                item.text() for item in node.find("li") if item.text()
            )
    return texts, errors


def _label_text(node):
    """Text of a label without the text of the control it wraps."""
    return " ".join(
        " ".join(
            child.text() if isinstance(child, Node) else child
            for child in node.children
            if not isinstance(child, Node)
            or child.tag not in {"input", "select", "textarea"}
        ).split()
    )


def labels_for(content):
    labels = _group_labels(content)
    for node in content.find("label"):
        text = _label_text(node)
        if node.attrs.get("for"):
            labels[node.attrs["for"]] = text
        for control in _controls(node):
            if control.attrs.get("type") in {"radio", "checkbox"}:
                labels.setdefault(_option_key(control), text)
            if control.attrs.get("id"):
                labels.setdefault(control.attrs["id"], text)
            if control.attrs.get("name"):
                labels.setdefault("name:" + control.attrs["name"], text)
    for row in content.find("tr"):
        for control in row.find("input"):
            if control.attrs.get("type") == "checkbox" and control.attrs.get("name"):
                labels[_option_key(control)] = row.safe_text()
    return labels


def parse_page(request, html, target):
    parser = PageParser()
    parser.feed(html)
    nodes = list(parser.root.find())
    content = next(
        (n for n in nodes if n.tag == "main" or n.attrs.get("id") == "content"),
        parser.root,
    )
    labels = labels_for(content)
    forms, form_index = _page_forms(request, content, labels, target)
    links = _page_links(request, content, target)
    external_links = _external_links(request, content)
    paragraphs = [
        n.safe_text()
        for n in content.find()
        if n.tag in {"p", "h2", "h3", "li", "dt", "dd"} and n.safe_text()
    ]
    tables = _page_tables(content)
    title = next((n.text() for n in content.find("h1") if n.text()), "SimLahan")
    builder = BlockBuilder(Links(request, target, target_path), forms, form_index)
    header = builder.header(content)
    return {
        "title": title,
        "path": target,
        "paragraphs": list(dict.fromkeys(paragraphs)),
        "links": links,
        # Tautan https ke situs lain (mis. sumber resmi pemerintah); aplikasi
        # membukanya di peramban, bukan lewat workflow.
        "external_links": external_links,
        "forms": forms,
        "tables": tables,
        # Isi halaman sebagai blok berurutan untuk aplikasi 1.1.0 ke atas.
        "header": header,
        "blocks": builder.page(content),
        **{key: parser.data.get(name) for name, key in DATA_SCRIPTS.items()},
    }


def _select_options(node, kind):
    choices, selected = [], []
    for option in node.find("option"):
        value = option.attrs.get("value", option.text())
        choices.append({"value": value, "label": option.text()})
        if "selected" in option.attrs:
            selected.append(value)
    if kind == "multiple":
        return choices, selected
    value = selected[0] if selected else choices[0]["value"] if choices else ""
    return choices, value


def _form_controls(content, node):
    """Elements that belong to a form, as a browser sees it: a ``form``
    attribute wins over the form the element is written in."""
    form_id = node.attrs.get("id")
    yield from (n for n in node.find() if n.attrs.get("form", form_id) == form_id)
    if form_id:
        inside = {id(n) for n in node.find()}
        yield from (
            n
            for n in content.find()
            if n.attrs.get("form") == form_id and id(n) not in inside
        )


def _options_of(controls, kind):
    """Radio buttons or checkboxes of a form, grouped by name."""
    groups = {}
    for n in controls:
        if n.tag == "input" and n.attrs.get("type") == kind and n.attrs.get("name"):
            groups.setdefault(n.attrs["name"], []).append(n)
    return groups


def _option_choices(options, labels):
    return [
        {
            "value": n.attrs.get("value", "on"),
            "label": labels.get(_option_key(n))
            or labels.get(n.attrs.get("id"))
            or n.attrs.get("value", ""),
        }
        for n in options
    ]


def _radio_field(name, options, labels):
    """Radio controls are a single native choice field."""
    item = field_metadata(options[0], labels)
    item["label"] = labels.get("group:" + name) or item["label"]
    item["choices"] = _option_choices(options, labels)
    item["value"] = next(
        (n.attrs.get("value", "") for n in options if "checked" in n.attrs), ""
    )
    return item


def _checkbox_field(name, options, labels):
    item = field_metadata(options[0], labels)
    item["type"] = "multiple"
    item["choices"] = _option_choices(options, labels)
    item["label"] = labels.get("group:" + name) or item["label"]
    if name == "_selected_action":
        item["label"] = "Pilih data yang akan diproses"
    item["value"] = [
        n.attrs.get("value", "on") for n in options if "checked" in n.attrs
    ]
    return item


def _form_fields(content, node, labels):
    controls = list(_form_controls(content, node))
    fields = {
        item["name"]: item
        for n in controls
        if n.tag in {"input", "select", "textarea"}
        and (item := field_metadata(n, labels)) is not None
    }
    for name, options in _options_of(controls, "radio").items():
        fields[name] = _radio_field(name, options, labels)
    for name, options in _options_of(controls, "checkbox").items():
        if len(options) > 1 or options[0].attrs.get("value", "on") != "on":
            fields[name] = _checkbox_field(name, options, labels)
    helps, errors = _notes_for(node)
    for item in fields.values():
        item["help"] = helps.get(item["name"], "")
        item["errors"] = errors.get(item["name"], [])
    return list(fields.values())


def _is_submit(node):
    if "disabled" in node.attrs:
        return False
    kind = node.attrs.get("type", "submit" if node.tag == "button" else "text")
    return node.tag in {"button", "input"} and kind == "submit"


def _step_sections(form):
    """Sections marked ``data-langkah-judul`` are the steps of a wizard."""
    return [n for n in form.find("section") if n.attrs.get("data-langkah-judul")]


def _form_steps(form):
    return [
        {
            "title": section.attrs["data-langkah-judul"],
            "heading": next((n.text() for n in section.find("h2")), ""),
            "intro": section.attrs.get("data-langkah-pengantar")
            or next((n.text() for n in section.find("p")), ""),
            "fields": _control_names(section),
        }
        for section in _step_sections(form)
    ]


EXTRA_KEYS = ("title", "path", "method", "submit", "label", "attach")


def _submit_entry(request, submit, fields, action, method, target):
    """One way of sending a form; ``None`` when it leads outside this site."""
    try:
        path = target_path(request, submit.attrs.get("formaction") or action, target)
    except Http404:
        return None
    if "formnovalidate" in submit.attrs:
        # E.g. printing a draft from a half-filled form.
        fields = [{**f, "required": False, "errors": []} for f in fields]
    return {
        "title": submit.text() or submit.attrs.get("value") or "Lanjutkan",
        "path": path,
        "method": submit.attrs.get("formmethod", method).upper(),
        "fields": fields,
        "submit": {
            "name": submit.attrs.get("name", ""),
            "value": submit.attrs.get("value", ""),
        },
        "extra": "formaction" in submit.attrs,
        # Newer apps: their own wording, and the file field the result fills.
        "label": submit.attrs.get("data-label", ""),
        "attach": submit.attrs.get("data-lampirkan", ""),
    }


def _form_messages(content):
    """Errors about the whole form, printed in the page's error box."""
    return [
        text
        for n in content.find("div")
        if "alert-danger" in (n.attrs.get("class") or "").split()
        and (text := n.safe_text())
    ]


def _step_of(form, title):
    """Index of the wizard step whose section holds the button, else -1."""
    for index, section in enumerate(_step_sections(form)):
        if any(n.text() == title and _is_submit(n) for n in section.find()):
            return index
    return -1


def _form_entries(request, content, node, labels, action, target):
    """Entries for every submit button of one form, main buttons first.

    Side actions (print a draft, download a map) reuse the same answers. Newer
    apps offer them inside the form (``extras``); older apps list them as
    separate forms (``extra`` is true).
    """
    fields = _form_fields(content, node, labels)
    submits = [n for n in _form_controls(content, node) if _is_submit(n)]
    if not submits:
        if all(f["type"] == "hidden" or f["disabled"] for f in fields):
            return []  # A page that may only be read offers nothing to send.
        submits = [Node("button", {"value": "Simpan"}, ["Simpan"])]
    method = node.attrs.get("method", "get")
    entries = [
        entry
        for submit in submits
        if (entry := _submit_entry(request, submit, fields, action, method, target))
    ]
    main = [e for e in entries if not e["extra"]]
    extras = [e for e in entries if e["extra"]]
    messages = _form_messages(content)
    for entry in main:
        entry["steps"] = _form_steps(node)
        entry["has_errors"] = bool(messages) or any(f["errors"] for f in fields)
        entry["messages"] = messages
        entry["extras"] = [
            {
                **{k: extra[k] for k in EXTRA_KEYS},
                "step": _step_of(node, extra["title"]),
            }
            for extra in extras
        ]
    return main + extras


def _page_forms(request, content, labels, target):
    """All forms, and which entries belong to each ``<form>`` node."""
    forms, index = [], {}
    for node in content.find("form"):
        if not node.attrs.get("action") and not node.attrs.get("method"):
            continue  # JavaScript-only controls are handled by native API screens.
        try:
            action = target_path(request, node.attrs.get("action") or target, target)
        except Http404:
            continue
        if urlsplit(action).path.endswith(("/keluar/", "/logout/")):
            continue
        entries = _form_entries(request, content, node, labels, action, target)
        index[id(node)] = list(range(len(forms), len(forms) + len(entries)))
        forms += entries
    return forms, index


def _page_links(request, content, target):
    links = []
    seen = set()
    for node in content.find("a"):
        href = node.attrs.get("href", "")
        if not href or href.startswith("#") or not node.text():
            continue
        try:
            path = target_path(request, href, target)
        except Http404:
            continue
        if urlsplit(path).path.endswith(("/keluar/", "/logout/", "/masuk/")):
            continue
        if path in seen:
            continue
        seen.add(path)
        links.append({"label": node.text(), "path": path})
    return links


def _external_links(request, content):
    host = urlsplit(request.build_absolute_uri("/")).netloc
    links = []
    seen = set()
    for node in content.find("a"):
        href = node.attrs.get("href", "")
        if not isinstance(href, str) or len(href) > 2000:
            continue
        parts = urlsplit(href)
        if parts.scheme != "https" or not parts.netloc or parts.netloc == host:
            continue
        if parts.username or parts.password or href in seen or not node.text():
            continue
        seen.add(href)
        links.append({"label": node.text(), "url": href})
    return links


def _page_tables(content):
    tables = []
    for table in content.find("table"):
        rows = []
        for tr in table.find("tr"):
            cells = [
                n.text()
                for n in tr.children
                if isinstance(n, Node) and n.tag in {"td", "th"}
            ]
            if cells:
                rows.append(cells)
        if rows:
            tables.append(rows)
    return tables


def _outcome(raw):
    """What the page would show after the redirect, e.g. "Laporan dikirim".

    Apps that send ``hasil=1`` show it themselves. For older apps it stays
    unread, so the next page still says it.
    """
    if not hasattr(raw, "_messages"):
        return []
    tones = {"error": "danger", "warning": "warning", "success": "success"}
    return [
        {"text": str(m), "tone": tones.get(m.level_tag, "info")}
        for m in get_messages(raw)
    ]


def dispatch(request, post=False, value=None):
    from users.mobile_api import native_request, post_data

    value = value or request.query_params.get("path", "/portal/")
    told = "hasil" in request.query_params
    target = target_path(request, value)
    parsed = urlsplit(target)
    match = safe_resolve(parsed.path)
    raw = native_request(request)
    raw.path = raw.path_info = parsed.path
    raw.resolver_match = match
    raw.GET = QueryDict(parsed.query)
    if post:
        post_data(request)
        # This boundary accepts a validated bearer identity, never cookie-based
        # authentication. Supply a server-owned CSRF pair to the legacy view's
        # csrf_protect decorator rather than disabling its verification.
        proof = get_token(raw)
        raw.COOKIES[settings.CSRF_COOKIE_NAME] = raw.META["CSRF_COOKIE"]
        raw.META["HTTP_X_CSRFTOKEN"] = proof
        raw.META["HTTP_ORIGIN"] = request.build_absolute_uri("/").rstrip("/")
        raw.META["HTTP_REFERER"] = request.build_absolute_uri(target)
    response = match.func(raw, *match.args, **match.kwargs)
    if response.status_code in {301, 302, 303, 307, 308}:
        location = urlsplit(response.get("Location", "")).path
        if location in {"/admin/login/", "/portal/masuk/", "/komando/masuk/"}:
            return Response(
                {
                    "detail": (
                        "Akun ini tidak memiliki akses ke layanan tersebut."
                        if request.user.is_authenticated
                        else (
                            "Masuk melalui tombol Masuk aplikasi "
                            "untuk membuka layanan ini."
                        )
                    )
                },
                status=403 if request.user.is_authenticated else 401,
            )
        try:
            redirected = target_path(request, response.get("Location", ""), target)
        except Http404:
            return Response(
                {"detail": "Tindakan selesai. Buka kembali halaman terkait."}
            )
        # Newer apps show the outcome and may open a native screen instead.
        answer = {"redirect": redirected, "messages": _outcome(raw) if told else []}
        native = native_target(request, redirected)
        if native:
            answer["open"] = native
        return Response(answer)
    if hasattr(response, "render"):
        response.render()
    content_type = response.get("Content-Type", "")
    if "application/json" in content_type:
        import json

        return Response(
            {"data": json.loads(response.content)}, status=response.status_code
        )
    if "text/html" not in content_type and response.status_code == 200:
        return file_ticket(response, request.user)
    payload = parse_page(request, response.content.decode(errors="replace"), target)
    payload["http_status"] = response.status_code
    # Form validation pages often deliberately return 200; retain all feedback.
    return Response(payload, status=response.status_code)
