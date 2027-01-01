"""Turn a server page into an ordered list of semantic blocks.

The native apps draw each block with a platform component: a table becomes a
list of rows, a definition list becomes label/value pairs, a status badge keeps
its colour, and a link that leads to a record opens the native record screen.
Older apps ignore ``blocks`` and keep reading paragraphs, tables and links.

Block types: heading, text, notice, facts, stats, bars, list, bullets, steps,
progress, chips, thread, map, image, actions, filter, form, tabs, pager,
section and disclosure.
"""

import json
import re
from urllib.parse import urlsplit

from django.http import Http404

HIDDEN_TAGS = {
    "script",
    "style",
    "footer",
    "noscript",
    "template",
    "svg",
    "input",
    "select",
    "textarea",
    "option",
    "output",
    "canvas",
    "datalist",
}
HIDDEN_CLASSES = {
    "sr-only",
    "skip",
    "visually-hidden",
    "breadcrumbs",
    "official-disclaimer",
    "bd-catatan",
    "hanya-luas",
    "hanya-web",
    "legend",
    "akun-sisi",
    "mobile-cta",
    "compare-bar",
    "submit-row",
    "inline-group",
    "paginator-help",
    "ico",
    "sl-toc",
    "bd-simulasi",
    "al-legend",
}
INLINE_TAGS = {
    "a",
    "abbr",
    "b",
    "br",
    "code",
    "em",
    "i",
    "mark",
    "q",
    "s",
    "small",
    "span",
    "strong",
    "sub",
    "sup",
    "time",
    "u",
    "wbr",
    "button",
    "kbd",
    "del",
    "ins",
    "cite",
    "label",
}
BLOCK_BREAKS = {
    "p",
    "div",
    "li",
    "ul",
    "ol",
    "dl",
    "dt",
    "dd",
    "tr",
    "table",
    "section",
    "article",
    "aside",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "details",
    "summary",
    "blockquote",
    "pre",
    "form",
    "fieldset",
    "figure",
    "figcaption",
    "hr",
}
HEADINGS = {"h1": 1, "h2": 2, "h3": 3, "h4": 3, "h5": 3, "legend": 3}
BADGE_CLASSES = {"badge", "dk-status", "ps-status", "kw-badge", "tag", "kw-late"}
CHIP_CLASSES = {"chip", "dk-chip", "al-chip", "sl-chip"}
HINT_CLASSES = {"help", "helptext", "hint"}
BUTTON_CLASSES = {"btn", "button", "btn-icon", "cta", "dk-tool-btn"}
CARD_CLASSES = {
    "card",
    "al-card",
    "module",
    "dk-panel",
    "sp-panel",
    "sl-role",
    "dk-summary",
    "offer-card",
    "cta-band",
}
STAT_ROWS = {"stat-strip", "metric-row", "al-kpis", "kpis", "kw-kpis"}
STAT_VALUES = {"stat", "value", "al-kpi"}
NOTICE_TONES = {
    "alert-danger": "danger",
    "errornote": "danger",
    "dk-problems": "danger",
    "alert-warn": "warning",
    "dk-warn-text": "warning",
    "alert-ok": "success",
    "success": "success",
    "alert-info": "info",
    "alert": "info",
    "ps-note": "info",
    "dk-note": "info",
}
STEP_CLASSES = {
    "steps": "numbered",
    "timeline": "timeline",
    "dk-timeline": "timeline",
    "status-track": "track",
    "kw-stages": "track",
}
TAB_CLASSES = {"tabs", "ps-tabs", "dk-tabs", "al-tools", "pintu-tab", "dk-nav"}
# First match wins, so the exceptions stand above the general words.
TONES = (
    ("tidak aktif", "neutral"),
    ("nonaktif", "neutral"),
    ("tidak berlaku", "danger"),
    ("belum_diserahkan", "neutral"),
    ("terverifikasi", "success"),
    ("disetujui", "success"),
    ("tolak", "danger"),
    ("batal", "danger"),
    ("cabut", "danger"),
    ("hapus", "danger"),
    ("kedaluwarsa", "danger"),
    ("blokir", "danger"),
    ("terlambat", "danger"),
    ("lewat", "danger"),
    ("gagal", "danger"),
    ("darurat", "danger"),
    ("kritis", "danger"),
    ("sengketa", "danger"),
    ("okupasi", "danger"),
    ("perbaikan", "warning"),
    ("revisi", "warning"),
    ("belum", "warning"),
    ("menunggu", "warning"),
    ("dipesan", "warning"),
    ("giliran", "warning"),
    ("tinggi", "warning"),
    ("setuju", "success"),
    ("terbit", "success"),
    ("lunas", "success"),
    ("aktif", "success"),
    ("selesai", "success"),
    ("diterima", "success"),
    ("lengkap", "success"),
    ("tersedia", "success"),
    ("berlaku", "success"),
    ("hadir", "success"),
    ("diajukan", "info"),
    ("tinjau", "info"),
    ("verifikasi", "info"),
    ("konsultasi", "info"),
    ("tawar", "info"),
    ("proses", "info"),
    ("dikirim", "info"),
    ("berjalan", "info"),
    ("dilaporkan", "info"),
    ("dilihat", "info"),
)
# A web table starts with the reference number. A phone list reads better when
# it starts with the name, with the number as a small line above it.
CODE_HEADERS = ("nomor", "no", "no.", "#", "kode", "id", "nomor agenda", "no agenda")
NAME_HEADERS = (
    "judul/hal",
    "judul",
    "hal",
    "nama / lokasi",
    "nama",
    "proyek",
    "tugas",
    "dokumen",
    "lahan",
    "objek",
    "kegiatan",
    "uraian",
    "pejabat",
    "aset",
)
DESCRIPTION_HEADERS = {"ringkasan", "keterangan", "deskripsi", "uraian", "catatan"}
# A lone "details" button of a row is the row itself on a phone.
OPEN_LABELS = {
    "semua",
    "selengkapnya",
    "buka",
    "detail",
    "rincian",
    "lihat",
    "lihat detail",
}
EMPTY_VALUES = {"", "-", "–", "—", "None"}
ICON_HREF = re.compile(r"#ik-([a-z]+)")
STYLE_COLOR = re.compile(r"(?:--c|background(?:-color)?|color):\s*(#[0-9a-fA-F]{6})\b")
STYLE_WIDTH = re.compile(r"width:\s*([0-9]+(?:[.,][0-9]+)?)%")
STYLE_IMAGE = re.compile(r"background-image:\s*url\(['\"]?([^'\")]+)")
EMOJI = re.compile(
    "[\U0001f000-\U0001faff\u2600-\u27bf\u2190-\u21ff\u2300-\u23ff"
    "\u24d8\u2b00-\u2bff\u25a0-\u25ff\ufe0f\u200d\u20e3\u2297]+"
)
SHARE = re.compile(r"(.+?): (.+) \((\d+(?:[.,]\d+)?)%\)$")
STAMP = re.compile(r"\d{1,2}-\d{1,2}-\d{4} \d{1,2}[.:]\d{2}\s*")
YOUTUBE = re.compile(r"/embed/([A-Za-z0-9_-]{6,20})")


def tone_of(*names):
    """Colour meaning of a status, from its key first and its label second."""
    for name in names:
        text = str(name or "").lower()
        for word, tone in TONES:
            if word in text:
                return tone
    return "neutral"


def classes(node):
    return set((node.attrs.get("class") or "").split())


def is_node(value):
    return hasattr(value, "attrs")


def _hidden(node):
    return (
        node.tag in HIDDEN_TAGS
        or "hidden" in node.attrs
        or node.attrs.get("aria-hidden") == "true"
        or bool(classes(node) & HIDDEN_CLASSES)
        or "display:none" in (node.attrs.get("style") or "").replace(" ", "")
    )


def _raw(node, keep_lines=False):
    """Text as a browser lays it out: block tags and <br> start a new line."""
    parts = []
    for child in node.children:
        if not is_node(child):
            parts.append(child if keep_lines else re.sub(r"\s+", " ", child))
        elif child.tag == "br":
            parts.append("\n")
        elif child.tag == "wbr" or _hidden(child):
            continue
        elif child.tag in {"td", "th"}:
            parts.append(_raw(child, keep_lines) + " ")
        else:
            text = _raw(child, keep_lines or _keeps_lines(child))
            apart = child.tag in BLOCK_BREAKS or classes(child) & CHIP_CLASSES
            parts.append(f"\n{text}\n" if apart else text)
    return "".join(parts)


def _keeps_lines(node):
    return node.tag == "pre" or bool(
        classes(node) & {"prose", "text", "dk-pre", "teks"}
    )


def text_of(node):
    """Readable text of a node, one line per visual line."""
    lines = (
        re.sub(r"[ \t\u00a0]+", " ", line).strip()
        for line in _raw(node, _keeps_lines(node)).split("\n")
    )
    return "\n".join(line for line in lines if line)


def plain(text):
    """A label without decoration: emoji, arrows and repeated spaces."""
    text = EMOJI.sub("", str(text)).replace("‹", "").replace("›", "")
    return re.sub(r"\s+", " ", text).strip(" ·|\u00a0")


def one_line(node):
    return plain(text_of(node).replace("\n", " "))


def _elements(node):
    return [child for child in node.children if is_node(child)]


def _descendants(node, skip=()):
    for child in _elements(node):
        if _hidden(child) or child in skip:
            continue
        yield child
        yield from _descendants(child, skip)


def _first(node, test):
    return next((n for n in _descendants(node) if test(n)), None)


def _without(node, removed):
    """``node`` without some descendants (compared by identity).

    Untouched parts keep their identity, so a form in them is still known.
    """
    drop = {id(n) for n in removed if n is not None}
    kept = [
        _without(child, removed) if is_node(child) else child
        for child in node.children
        if id(child) not in drop
    ]
    if len(kept) == len(node.children) and all(map(_same, kept, node.children)):
        return node
    return type(node)(node.tag, node.attrs, kept)


def _same(left, right):
    return left is right


def _has_class(names):
    return lambda node: bool(classes(node) & names)


def _color(node):
    match = STYLE_COLOR.search(node.attrs.get("style") or "")
    return match.group(1).lower() if match else ""


def _percent(node):
    for candidate in [node, *_descendants(node)]:
        match = STYLE_WIDTH.search(candidate.attrs.get("style") or "")
        if match:
            return min(100.0, float(match.group(1).replace(",", ".")))
    return None


def badge_of(node):
    label = one_line(node)
    if not label:
        return None
    names = [
        re.sub(r"^(badge|dk-s|ps-s|kw-s)-", "", name)
        for name in classes(node)
        if re.match(r"^(badge|dk-s|ps-s|kw-s)-", name)
    ]
    tone = tone_of(*names, label)
    if "kw-late" in classes(node):
        tone = "danger"
    return {"text": label, "tone": tone}


class Links:
    """Decides where a link leads inside the app."""

    def __init__(self, request, target, resolve_path):
        self.request = request
        self.target = target
        self.resolve_path = resolve_path
        self.host = urlsplit(request.build_absolute_uri("/")).netloc

    def of(self, node):
        """``{"path"|"url", "open"?}`` for a link, or ``None``."""
        return self.to(node.attrs.get("href") or "")

    def to(self, href):
        if not isinstance(href, str) or not href or href.startswith("#"):
            return None
        parts = urlsplit(href)
        if parts.scheme in {"mailto", "tel"}:
            return {"url": href}
        if parts.netloc and parts.netloc != self.host:
            safe = parts.scheme == "https" and not (parts.username or parts.password)
            return {"url": href} if safe and len(href) < 2000 else None
        if parts.path.endswith("/masuk/"):
            anonymous = not self.request.user.is_authenticated
            return {"open": {"screen": "login"}} if anonymous else None
        try:
            path = self.resolve_path(self.request, href, self.target)
        except Http404:
            return None
        return self._internal(path)

    def _internal(self, path):
        from users.mobile_targets import is_file, native_target, reachable

        clean = urlsplit(path).path
        if clean.endswith(("/keluar/", "/logout/")):
            return None
        if not reachable(self.request, clean):
            return None
        link = {"path": path}
        target = native_target(self.request, path)
        if target:
            link["open"] = target
        elif is_file(path):
            link["download"] = True
        return link


class BlockBuilder:
    def __init__(self, links, forms, form_index):
        """``form_index`` maps ``id(form node)`` to positions in ``forms``."""
        self.links = links
        self.forms = forms
        self.form_index = form_index
        self.by_form_id = {}
        self.used = set()

    # ------------------------------------------------------------ page
    def page(self, content):
        for form in content.find("form"):
            if form.attrs.get("id") and id(form) in self.form_index:
                self.by_form_id[form.attrs["id"]] = form
        blocks = []
        self.walk(content, blocks)
        return _tidy(_group_sections(blocks))

    def header(self, content):
        """Title without its badge, the status, and the line under the title."""
        title = next((n for n in content.find("h1") if one_line(n)), None)
        if title is None:
            return {}
        badge = _first(title, _has_class(BADGE_CLASSES))
        header = {"title": one_line(_without(title, [badge]) if badge else title)}
        if badge is not None:
            header["badge"] = badge_of(badge)
        return header

    # ------------------------------------------------------------ containers
    def walk(self, node, out):
        run = []
        for child in node.children:
            if is_node(child) and not self._inline(child):
                self.flush(run, out)
                run = []
                self.element(child, out)
            else:
                run.append(child)
        self.flush(run, out)

    def _inline(self, node):
        if node.tag == "label" and node.attrs.get("for"):
            return False  # Name of a control, see ``do_label``.
        if _hidden(node):
            return node.tag not in {"input", "select", "textarea"}
        if node.tag not in INLINE_TAGS:
            return False
        if node.tag == "a":
            return not self._is_card_link(node)
        # A span that only positions block content is a container.
        return not any(
            child.tag in BLOCK_BREAKS or child.tag == "img"
            for child in _descendants(node)
        )

    def _is_card_link(self, node):
        if classes(node) & (BUTTON_CLASSES | TAB_CLASSES):
            return False
        return bool(
            classes(node) & {"card", "kpi-link", "sector-card", "pinned"}
            or _first(node, lambda n: n.tag in BLOCK_BREAKS or n.tag == "img")
            or _first(node, lambda n: n.tag == "strong")
            and _first(node, lambda n: n.tag in {"small", "span"})
        )

    def flush(self, run, out):
        """Turn a run of text and inline tags into text, links or buttons."""
        if not run:
            return
        wrapper = type_of(run)("span", {}, list(run))
        self.inline(wrapper, out)

    def inline(self, node, out, style="body"):
        buttons = [
            n
            for n in _descendants(node)
            if n.tag == "a" and classes(n) & BUTTON_CLASSES
        ]
        badges = [n for n in _descendants(node) if classes(n) & BADGE_CLASSES]
        chips = [n for n in _descendants(node) if classes(n) & CHIP_CLASSES]
        if out and out[-1]["type"] == "form" and _is_hint(node):
            notes = [out[-1].get("note", ""), plain_lines(text_of(node))]
            out[-1]["note"] = "\n".join(dict.fromkeys(n for n in notes if n))
            return
        rest = _without(node, [*buttons, *badges, *chips, *_buttons(node)])
        anchors = [n for n in _descendants(rest) if n.tag == "a"]
        text = text_of(rest)
        links = self._link_items(anchors)
        outside = plain(text_of(_without(rest, anchors)).replace("\n", " "))
        entry = _linked_title(links, text)
        if not re.search(r"\w", outside):
            if links:
                _extend(out, "links", links)
        elif entry:
            _extend(out, "list", [entry])
        elif re.search(r"\w", text):
            block = {"type": "text", "text": _decoration(text), "style": style}
            if links:
                block["links"] = links
            out.append(block)
        if badges:
            _extend(out, "chips", [b for n in badges if (b := badge_of(n))])
        if chips:
            _extend(out, "chips", [_chip(n) for n in chips if one_line(n)])
        actions = [a for n in buttons if (a := self._button(n))]
        if actions:
            _extend(out, "actions", actions)

    def _link_items(self, anchors):
        items = []
        for anchor in anchors:
            raw = text_of(anchor)
            label = one_line(anchor)
            # "‹ Akun saya": the app bar already has a back button.
            if not label or raw.startswith("‹"):
                continue
            link = self.links.of(anchor)
            if link:
                items.append({"label": label, **link})
        return items

    def _button(self, node):
        link = self.links.of(node)
        label = one_line(node)
        if not link or not label:
            return None
        return {"label": label, "style": _button_style(node), **link}

    # ------------------------------------------------------------ elements
    def element(self, node, out):
        if node.tag in {"input", "select", "textarea"}:
            self._outside_control(node, out)
            return
        if _hidden(node):
            return
        handler = getattr(self, "do_" + node.tag, None)
        if self._by_class(node, out):
            return
        if handler:
            handler(node, out)
        else:
            self.walk(node, out)

    def _by_class(self, node, out):
        names = classes(node)
        for known, method in (
            (TAB_CLASSES, self._tabs),
            ({"pagination", "paginator"}, self._pager),
            ({"object-tools"}, self._tools),
            ({"messages", "messagelist"}, self._messages),
            (set(NOTICE_TONES), self._notice),
            (STAT_ROWS, self._stats),
            ({"kw-col"}, self._column),
            ({"kw-legend"}, self._shares),
            ({"al-gantt"}, self._schedule),
            ({"dk-activity"}, self._activity),
            ({"al-map"}, self._layered_map),
            ({"al-bar"}, self._bar),
            ({"al-alert"}, self._alert_row),
            ({"progress", "dk-progress", "kw-bar"}, self._progress),
            ({"chips", "dk-chips", "sl-chips"}, self._chips),
            ({"thread", "inv-thread"}, self._thread),
            ({"map"}, self._map),
            ({"section-head", "berjalan-kepala"}, self._section_head),
            (set(STEP_CLASSES), self._steps),
            ({"simulator"}, self._simulator),
            ({"distance-list"}, self._pairs),
        ):
            if names & known and method(node, out) is not False:
                return True
        if node.tag == "fieldset" and "module" in names:
            return True  # Admin fields: the native record form shows them.
        return False

    def do_a(self, node, out):
        item = self._card_item(node, self.links.of(node))
        if item:
            _extend(out, "list", [item])

    def do_nav(self, node, out):
        return None

    do_hr = do_label = do_nav

    def do_p(self, node, out):
        names = classes(node)
        if node.tag == "p" and any(
            n.tag in {"input", "select", "textarea"} for n in node.find()
        ):
            self.walk(node, out)
            return
        if text_of(node).startswith("‹"):
            return  # Breadcrumb: the app bar has a back button.
        muted = names & {"muted", "small", "help", "al-muted", "dk-muted"}
        self.inline(node, out, "muted" if muted else "body")

    def do_h1(self, node, out):
        return None  # Shown by the app bar, see ``header``.

    def do_h2(self, node, out):
        self._heading(node, out)

    do_h3 = do_h4 = do_h5 = do_legend = do_h2

    def _heading(self, node, out):
        badge = _first(node, _has_class(BADGE_CLASSES))
        bare = _without(node, [badge]) if badge is not None else node
        text = one_line(bare)
        if not text:
            return
        block = {"type": "heading", "text": text, "level": HEADINGS[node.tag]}
        if badge is not None:
            block["badge"] = badge_of(badge)
        link = _first(node, lambda n: n.tag == "a")
        target = self.links.of(link) if link is not None else None
        if target:
            block["link"] = {"label": text, **target}
        out.append(block)

    def do_section(self, node, out):
        if not classes(node) & CARD_CLASSES:
            self.walk(node, out)
            return
        inner = []
        self.walk(node, inner)
        if inner:
            out.append({"type": "section", "blocks": inner})
            if "sl-role" in classes(node):
                out[-1]["fold"] = True

    def do_div(self, node, out):
        if node.attrs.get("role") in {"dialog", "toolbar"}:
            return
        self.do_section(node, out)

    def do_article(self, node, out):
        """An article is one entry of a list, or the text of the page itself."""
        heading = _first(node, lambda n: n.tag in {"h2", "h3", "strong"})
        badge = _first(node, _has_class(BADGE_CLASSES))
        linked = heading is not None and _first(heading, lambda n: n.tag == "a")
        wrapped = heading is not None and _parent_link(node, heading)
        if _first(node, lambda n: n.tag == "h1") or not (linked or wrapped or badge):
            self.walk(node, out)
            return
        link = linked or wrapped
        target = self.links.of(link) if link else None
        item = self._card_item(node, target, heading)
        if item is None:
            return
        actions = self._row_actions(node)
        if actions:
            item["actions"] = actions
        _extend(out, "list", [item])

    def do_details(self, node, out):
        summary = next((c for c in _elements(node) if c.tag == "summary"), None)
        title = one_line(summary) if summary is not None else ""
        inner = []
        self.walk(_without(node, [summary]), inner)
        if inner:
            block = {"type": "disclosure", "title": title or "Rincian"}
            block["open"] = "open" in node.attrs
            block["blocks"] = _tidy(inner)
            out.append(block)

    def do_figure(self, node, out):
        self.walk(node, out)

    def do_img(self, node, out):
        link = self.links.to(node.attrs.get("src") or "")
        if link and "path" in link:
            alt = plain(node.attrs.get("alt") or "")
            out.append({"type": "image", "path": link["path"], "label": alt})

    def do_iframe(self, node, out):
        match = YOUTUBE.search(node.attrs.get("src") or "")
        if match:
            url = "https://www.youtube.com/watch?v=" + match.group(1)
            _extend(
                out,
                "actions",
                [{"label": "Tonton video", "style": "secondary", "url": url}],
            )

    # ------------------------------------------------------------ lists
    def do_ul(self, node, out):
        entries = [c for c in _elements(node) if c.tag == "li" and not _hidden(c)]
        rows = [item for li in entries if (item := self._li_item(li))]
        linked = [li for li in entries if self._is_entry(li)]
        if linked and len(linked) * 2 >= len(rows):
            _extend(out, "list", rows)
            return
        if entries and all("muted" in classes(li) for li in entries):
            for li in entries:
                self.inline(li, out, "muted")
            return
        items = [item for li in entries if (item := self._bullet(li))]
        if items:
            out.append({"type": "bullets", "ordered": node.tag == "ol", "items": items})

    do_ol = do_ul

    def _is_entry(self, li):
        """A list entry that names its target, not a sentence with a link."""
        anchor = _first(li, lambda n: n.tag == "a" and self.links.of(n) is not None)
        if _forms(li):
            return True
        if anchor is None:
            return False
        if classes(anchor) & BUTTON_CLASSES:
            return True
        text, label = text_of(li), one_line(anchor)
        if not plain(text).startswith(label):
            return False
        rest = plain(text.replace("\n", " \n"))[len(label) :]
        return not re.match(r"\s*[.,;]|\s+(?!https?:)[a-z]", rest)

    def _bullet(self, li):
        item = _bullet(li)
        anchors = [n for n in _descendants(li) if n.tag == "a"]
        links = self._link_items(anchors)
        if item and links:
            item["links"] = links
        return item

    def _li_item(self, li):
        form_actions = self._row_actions(li)
        badge = _first(li, _has_class(BADGE_CLASSES))
        anchors = [n for n in _descendants(li) if n.tag == "a"]
        link = next((t for a in anchors if (t := self.links.of(a))), None)
        anchor = next((a for a in anchors if self.links.of(a)), None)
        bare = _without(li, [badge, *_buttons(li), *_forms(li)])
        strong = _first(bare, lambda n: n.tag == "strong")
        text = text_of(bare)
        if not text:
            return None
        title = one_line(anchor) if anchor is not None else ""
        button = anchor is not None and classes(anchor) & BUTTON_CLASSES
        if strong is not None and (button or not title):
            title = one_line(strong)
        if not title:
            title, _, text = text.partition("\n")
            title = plain(title)
        drop = [title] + ([one_line(anchor)] if button else [])
        item = {"title": title, "subtitle": _leftover(text, *drop)}
        if badge is not None:
            item["badge"] = badge_of(badge)
        item.update(link or {})
        actions = [a for a in form_actions if a.get("path") != item.get("path")]
        if actions:
            item["actions"] = actions
        return item

    def _card_item(self, node, link, heading=None):
        heading = heading or _first(
            node, lambda n: n.tag in {"h2", "h3", "h4", "strong", "b"}
        )
        badge = _first(node, _has_class(BADGE_CLASSES))
        chips = [n for n in _descendants(node) if classes(n) & CHIP_CLASSES]
        facts = [n for n in _descendants(node) if n.tag == "dl"]
        codes = [n for n in _descendants(node) if classes(n) & {"code"}]
        title = one_line(heading) if heading is not None else one_line(node)
        if not title:
            return None
        bars = [n for n in _descendants(node) if classes(n) & {"progress", "kw-bar"}]
        tracks = [n for n in _descendants(node) if classes(n) & set(STEP_CLASSES)]
        rest = _without(
            node,
            [heading, badge, *chips, *facts, *codes, *bars, *tracks]
            + [*_buttons(node), *_forms(node), *_styled_buttons(node)],
        )
        item = {"title": title, "subtitle": plain_lines("\n".join(_lines(rest)))}
        if heading is None:
            item["subtitle"] = ""
        if codes:
            item["overline"] = one_line(codes[0])
        if badge is not None:
            item["badge"] = badge_of(badge)
        if chips:
            item["chips"] = [_chip(n) for n in chips if one_line(n)]
        if facts:
            item["facts"] = [f for dl in facts for f in self._dl_items(dl)]
        if bars and (percent := _percent(bars[0])) is not None:
            item["percent"] = percent
        item.update(self._picture(node))
        item.update(link or {})
        return item

    def _picture(self, node):
        found = {}
        color = _color(node)
        if color:
            found["color"] = color
        for n in [node, *_all(node)]:
            icon = ICON_HREF.search(n.attrs.get("href") or "") if n.tag == "use" else ""
            if icon:
                found["icon"] = icon.group(1)
            source = (n.attrs.get("src") or "") if n.tag == "img" else ""
            cover = STYLE_IMAGE.search(n.attrs.get("style") or "")
            link = self.links.to(source or (cover.group(1) if cover else ""))
            if link and "path" in link:
                found.setdefault("image", link["path"])
        return found

    def _row_actions(self, node):
        """Buttons of a row: links and small forms that act on that entry."""
        actions = []
        for form in _forms(node):
            actions += self._form_actions(form)
        actions += [a for n in _styled_buttons(node) if (a := self._button(n))]
        return actions

    # ------------------------------------------------------------ tables
    def do_table(self, node, out):
        rows = [tr for tr in _descendants(node) if tr.tag == "tr"]
        header, body = _split_header(rows)
        if not header and body and all(len(_cells(tr)) == 2 for tr in body):
            facts = [self._fact(*_cells(tr)) for tr in body]
            _extend(out, "facts", [f for f in facts if f])
            return
        if _is_comparison(header, body):
            _extend(out, "list", self._comparison(_cells(rows[0]), body))
            return
        items, empty = [], ""
        main = _second_column_names(header, body)
        for tr in body:
            cells = _cells(tr)
            if len(cells) == 1 and len(header) > 1:
                empty = one_line(cells[0])
                continue
            item = self._row_item(header, cells, main)
            if item:
                items.append(item)
        if items:
            _extend(out, "list", items)
        elif empty:
            out.append({"type": "list", "items": [], "empty": empty})

    def _comparison(self, header, body):
        """Columns side by side become one card for each column."""
        items = []
        for column, name in enumerate(header[1:], start=1):
            item, facts = self._cell_title(name), []
            if item["subtitle"]:
                item["overline"] = item["title"]
                item["title"], item["subtitle"] = item["subtitle"], ""
            for tr in body:
                cells = _cells(tr)
                if column < len(cells):
                    label = one_line(cells[0]) or "Tindakan"
                    self._cell(item, facts, label, cells[column], False)
            items.append({**item, "facts": facts})
        return items

    def _row_item(self, header, cells, main=None):
        labels = [*header, *[""] * (len(cells) - len(header))]
        main = main or _title_column(labels, cells)
        if main is None:
            return None
        item, facts = self._cell_title(cells[main]), []
        for index, (label, cell) in enumerate(zip(labels, cells)):
            if index == main:
                continue
            self._cell(item, facts, label, cell, index < main)
        if facts:
            item["facts"] = facts
        return _promoted(item)

    def _cell_title(self, cell):
        badge = _first(cell, _has_class(BADGE_CLASSES))
        anchors = [n for n in _descendants(cell) if n.tag == "a"]
        link = next((t for a in anchors if (t := self.links.of(a))), None)
        text = text_of(_without(cell, [badge, *_buttons(cell), *_forms(cell)]))
        title, _, subtitle = text.partition("\n")
        item = {"title": plain(title), "subtitle": plain_lines(subtitle)}
        if badge is not None:
            item["badge"] = badge_of(badge)
        item.update(link or {})
        return item

    def _cell(self, item, facts, label, cell, before):
        """Put one table cell where a list row shows it."""
        cell, actions = self._cell_actions(cell)
        if actions:
            item.setdefault("actions", []).extend(actions)
        badge = _first(cell, _has_class(BADGE_CLASSES))
        bare = _without(cell, [badge, *_forms(cell), *_buttons(cell)])
        bare = _without(bare, _styled_buttons(bare))
        anchor = _first(bare, lambda n: n.tag == "a" and self.links.of(n) is not None)
        link = self.links.of(anchor) if anchor is not None else None
        text = plain_lines(text_of(bare)).replace("\n", " · ")
        if badge is not None:
            text = self._cell_badge(item, facts, label, badge, text)
        if before and label.lower() in CODE_HEADERS and text not in EMPTY_VALUES:
            if not text.isdigit():
                item["overline"] = text
            if link and not _leads(item):
                item.update(link)
        elif text not in EMPTY_VALUES:
            self._cell_text(item, facts, label, text, link)

    def _cell_actions(self, cell):
        """Buttons of a cell, and the cell without the links that became one."""
        actions = self._row_actions(cell)
        anchors = [n for n in _descendants(cell) if n.tag == "a"]
        if len(anchors) < 2 or _styled_buttons(cell):
            return cell, actions
        # Several links side by side are the buttons of the row.
        rest = text_of(_without(cell, [*anchors, *_forms(cell)]))
        if re.search(r"\w", rest):
            return cell, actions
        links = [
            {"label": link.pop("label"), "style": "secondary", **link}
            for link in self._link_items(anchors)
        ]
        return _without(cell, anchors), links + actions

    def _cell_badge(self, item, facts, label, badge, text):
        """Status of the row; a second one, or a number, stays a fact."""
        shown = badge_of(badge)
        if shown is None:
            return text
        if shown["text"].isdigit() and label:
            facts.append(
                {"label": label, "value": shown["text"], "tone": shown["tone"]}
            )
            return ""
        if "badge" in item:
            return f"{text} · {shown['text']}".strip(" ·")
        item["badge"] = shown
        return text

    def _cell_text(self, item, facts, label, text, link):
        name = label.lower()
        if not label and link:  # An unnamed "Ubah" column opens the row.
            if not _leads(item):
                item.update(link)
        elif "badge" not in item and name.startswith("status"):
            item["badge"] = {"text": text, "tone": tone_of(text)}
        elif name in DESCRIPTION_HEADERS and not link:
            item["subtitle"] = "\n".join(filter(None, [item["subtitle"], text]))
        else:
            facts.append({"label": plain(label), "value": text, **(link or {})})

    # ------------------------------------------------------------ pairs
    def do_dl(self, node, out):
        items = self._dl_items(node)
        if items:
            _extend(out, "facts", items)

    def _dl_items(self, node):
        items, label = [], ""
        for n in _descendants(node):
            if n.tag == "dt":
                label = one_line(n)
            elif n.tag == "dd" and label:
                fact = self._fact_value(label, n)
                if fact:
                    items.append(fact)
        return items

    def _fact(self, label, value):
        return self._fact_value(one_line(label), value)

    def _fact_value(self, label, node):
        badge = _first(node, _has_class(BADGE_CLASSES))
        bullets = [one_line(li) for li in node.find("li")]
        text = "\n".join(bullets) if bullets else plain_lines(text_of(node))
        if not label or not text:
            return None
        fact = {"label": label.rstrip(" :"), "value": re.sub(r"^:\s*", "", text)}
        if badge is not None and one_line(badge) == text.replace("\n", " "):
            fact["tone"] = badge_of(badge)["tone"]
        anchor = _first(node, lambda n: n.tag == "a" and self.links.of(n) is not None)
        if anchor is not None:
            fact.update(self.links.of(anchor))
        return fact

    def _pairs(self, node, out):
        items = []
        for row in _elements(node):
            parts = [one_line(c) for c in _elements(row) if one_line(c)]
            if len(parts) == 2:
                items.append({"label": parts[0], "value": parts[1]})
        _extend(out, "facts", items)

    def _stats(self, node, out):
        items = []
        for child in _elements(node):
            if _hidden(child):
                continue
            value = _first(child, _has_class(STAT_VALUES)) or _first(
                child, lambda n: n.tag == "b"
            )
            if value is None:
                continue
            item = self._stat(child, value)
            if item:
                items.append(item)
        if not items:
            return False
        _extend(out, "stats", items)
        return None

    def _column(self, node, out):
        """One step of a board: name, number of cards, then the cards."""
        head = next((n for n in _elements(node) if n.tag == "header"), None)
        name = _first(head, lambda n: n.tag == "strong") if head else None
        if name is None:
            return False
        count = _first(head, _has_class({"dk-count"}))
        inner = []
        about = one_line(_without(head, [name, count]))
        if about:
            inner.append({"type": "text", "text": about, "style": "muted"})
        self.walk(_without(node, [head]), inner)
        section = {"type": "section", "title": one_line(name), "blocks": inner}
        if count is not None:
            section["badge"] = {"text": one_line(count), "tone": "neutral"}
        out.append(section)
        return None

    def _shares(self, node, out):
        """Legend of a stacked bar: the parts with their share."""
        items = []
        for li in _elements(node):
            match = SHARE.match(one_line(li))
            if not match:
                continue
            label, value, percent = match.groups()
            item = {"label": label, "value": value}
            item["percent"] = min(100.0, float(percent.replace(",", ".")))
            mark = _first(li, lambda n: n.tag == "i")
            if mark is not None and _color(mark):
                item["color"] = _color(mark)
            items.append(item)
        _extend(out, "bars", items)

    def _schedule(self, node, out):
        """Gantt rows as a list with dates and progress."""
        items = []
        for row in _elements(node):
            label = _first(row, _has_class({"al-gantt-label"}))
            bar = _first(row, _has_class({"al-gantt-bar", "al-gantt-diamond"}))
            if label is None or bar is None:
                continue
            number = _first(label, lambda n: n.tag in {"a", "strong"})
            dates, _, progress = (bar.attrs.get("title") or "").rpartition(" · ")
            item = {
                "title": plain(label.attrs.get("title") or ""),
                "overline": one_line(number),
                "subtitle": plain_lines(dates or progress),
            }
            about = _first(label, _has_class({"al-muted"}))
            who = one_line(about).strip("- ·") if about is not None else ""
            if who:
                item["facts"] = [{"label": "Petugas", "value": who}]
            done = progress.endswith("%") and progress[:-1].replace(".", "")
            if done and done.isdigit():
                item["percent"] = min(100.0, float(progress[:-1]))
            item.update(_schedule_status(classes(bar)))
            link = self.links.of(number) if number.tag == "a" else None
            items.append({**item, **(link or {})})
        if not items:
            return False
        _extend(out, "list", items)
        return None

    def _activity(self, node, out):
        when = _first(node, _has_class({"al-muted"}))
        title = one_line(_without(node, [when]))
        if not title:
            return
        item = {"title": title, "text": one_line(when) if when is not None else ""}
        if out and out[-1].get("variant") == "timeline":
            out[-1]["items"].append(item)
        else:
            out.append({"type": "steps", "variant": "timeline", "items": [item]})

    def _layered_map(self, node, out):
        """Place of the layered map that the payload's ``map`` describes."""
        label = node.attrs.get("aria-label") or "Peta"
        out.append({"type": "map", "label": label, "layers": True})

    def _stat(self, node, value):
        label = _first(node, _has_class({"label", "al-kpi-label", "muted"}))
        rest = _without(node, [value, label])
        name = one_line(label) if label is not None else one_line(rest)
        number = one_line(value)
        if not name or not number:
            return None
        name, _, note = name.partition(" · ")
        item = {"value": number, "label": name}
        extra = note or (plain_lines(text_of(rest)) if label is not None else "")
        if extra:
            item["note"] = extra
        anchors = [node] if node.tag == "a" else []
        anchors += [n for n in _descendants(node) if n.tag == "a"]
        link = next((t for a in anchors if (t := self.links.of(a))), None)
        item.update(link or {})
        return item

    def _bar(self, node, out):
        parts = [c for c in _elements(node) if one_line(c)]
        percent = _percent(node)
        if len(parts) < 2 or percent is None:
            return False
        fill = _first(node, _has_class({"al-bar-fill"}))
        item = {
            "label": one_line(parts[0]),
            "value": one_line(parts[-1]),
            "percent": percent,
        }
        color = _color(fill) if fill is not None else ""
        if color:
            item["color"] = color
        _extend(out, "bars", [item])
        return None

    def _alert_row(self, node, out):
        count = _first(node, _has_class({"count"}))
        link = _first(node, lambda n: n.tag == "a")
        item = self._card_item(
            _without(node, [count]), self.links.of(link) if link else None, link
        )
        if item is None:
            return False
        number = one_line(count) if count is not None else ""
        if number:
            tone = "warning" if "warn" in classes(node) else "neutral"
            item["badge"] = {"text": number, "tone": tone}
        _extend(out, "list", [item])
        return None

    def _progress(self, node, out):
        percent = _percent(node)
        if percent is None:
            return False
        out.append({"type": "progress", "percent": percent})
        return None

    def _chips(self, node, out):
        items = []
        for n in _elements(node):
            if one_line(n):
                chip = _chip(n)
                chip.update((self.links.of(n) if n.tag == "a" else None) or {})
                items.append(chip)
        if items:
            _extend(out, "chips", items)

    # ------------------------------------------------------------ structure
    def _section_head(self, node, out):
        heading = _first(node, lambda n: n.tag in HEADINGS)
        if heading is None:
            return False
        link = _first(node, lambda n: n.tag == "a" and not classes(n) & BUTTON_CLASSES)
        if link is not None and _parent_link(node, heading) is link:
            link = None
        inner = []
        inside = heading is not None and _first(heading, lambda n: n is link)
        self.walk(_without(node, [] if inside else [link]), inner)
        target = self.links.of(link) if link is not None and not inside else None
        if target:
            for block in inner:
                if block["type"] == "heading":
                    block["more"] = {"label": one_line(link), **target}
                    break
        out.extend(inner)
        return None

    def _steps(self, node, out):
        if node.tag not in {"ol", "ul"}:
            return False
        variant = next(STEP_CLASSES[c] for c in classes(node) if c in STEP_CLASSES)
        items = []
        for li in _elements(node):
            if li.tag != "li" or _hidden(li):
                continue
            item = self._step(li, variant)
            if item:
                items.append(item)
        if items:
            out.append({"type": "steps", "variant": variant, "items": items})
        return None

    def _step(self, li, variant):
        names = classes(li)
        strong = _first(li, lambda n: n.tag == "strong")
        if variant == "track":
            number = _first(li, lambda n: n.tag == "span")
            title, text = one_line(_without(li, [number])) or one_line(li), ""
        elif strong is not None:
            title = one_line(strong)
            text = plain_lines(text_of(_without(li, [strong])))
        else:
            title, _, text = text_of(li).partition("\n")
            title = plain(title)
            when = STAMP.match(title)
            if when and len(title) > when.end():
                title, text = plain(title[when.end() :]), when.group().strip()
        if not title:
            return None
        state = "done" if "done" in names else ""
        item = {"title": title, "text": text}
        if "current" in names:
            state = "current"
        if state:
            item["state"] = state
        color = _color(li)
        if color:
            item["color"] = color
        return item

    def _notice(self, node, out):
        names = classes(node)
        tone = next((t for c, t in NOTICE_TONES.items() if c in names), "info")
        buttons = [n for n in _descendants(node) if n.tag == "a"]
        strong = _first(node, lambda n: n.tag == "strong")
        whole = text_of(node)
        if not whole:
            return None
        title = one_line(strong) if strong is not None else ""
        if title and not plain(whole).startswith(title):
            title = ""
        text = _leftover(whole, title) if title else _decoration(whole)
        links = self._link_items(buttons)
        for link in links:
            # A trailing "Buka" is a button, not part of the sentence.
            if text.endswith(link["label"]):
                text = text[: -len(link["label"])].rstrip(" \n·")
        block = {"type": "notice", "tone": tone, "text": text}
        if title:
            block["title"] = title.rstrip(":.")
        if links:
            block["links"] = links
        out.append(block)
        return None

    def _messages(self, node, out):
        for li in _elements(node):
            text = text_of(li)
            if text:
                tone = {"error": "danger", "warning": "warning"}
                name = next((tone[c] for c in classes(li) if c in tone), "success")
                out.append({"type": "notice", "tone": name, "text": text})

    def _tabs(self, node, out):
        items = []
        for anchor in (n for n in _descendants(node) if n.tag == "a"):
            link = self.links.of(anchor)
            count = _first(anchor, _has_class({"dk-count", "count"}))
            label = one_line(_without(anchor, [count]))
            if not link or not label:
                continue
            item = {"label": label, **link}
            if count is not None:
                item["count"] = one_line(count)
            names = classes(anchor)
            item["active"] = "active" in names or "aria-current" in anchor.attrs
            items.append(item)
        if len(items) > 1:
            out.append({"type": "tabs", "items": items})

    def _pager(self, node, out):
        block = {"type": "pager", "label": ""}
        for anchor in (n for n in _descendants(node) if n.tag == "a"):
            link = self.links.of(anchor)
            name = one_line(anchor).lower()
            if link and "sebelum" in name:
                block["previous"] = link["path"]
            elif link and "berikut" in name:
                block["next"] = link["path"]
        anchors = [n for n in _descendants(node) if n.tag == "a"]
        block["label"] = one_line(_without(node, anchors))
        if "previous" in block or "next" in block:
            out.append(block)

    def _tools(self, node, out):
        actions = []
        for anchor in (n for n in _descendants(node) if n.tag == "a"):
            label = one_line(anchor)
            if classes(anchor) & {"historylink", "viewsitelink", "addlink"}:
                continue
            link = self.links.of(anchor)
            if link and label:
                style = "danger" if tone_of(label) == "danger" else "secondary"
                actions.append({"label": label, "style": style, **link})
        for form in _forms(node):
            actions += self._form_actions(form)
        if actions:
            _extend(out, "actions", actions)

    def _thread(self, node, out):
        items = []
        officer = "inv-thread" in classes(node)
        for bubble in _elements(node):
            meta = _first(bubble, _has_class({"meta"}))
            body = _first(bubble, _has_class({"text"}))
            if body is None:
                continue
            who, _, when = (one_line(meta) if meta is not None else "").rpartition(
                " · "
            )
            mine = "officer" if officer else "mine"
            item = {"author": who, "time": when, "text": text_of(body)}
            item["mine"] = mine in classes(bubble)
            anchor = _first(bubble, lambda n: n.tag == "a")
            link = self.links.of(anchor) if anchor is not None else None
            if link:
                item.update(attachment=one_line(anchor), **link)
            items.append(item)
        if items:
            out.append({"type": "thread", "items": items})

    def _map(self, node, out):
        block = {"type": "map", "label": node.attrs.get("aria-label") or "Peta"}
        if node.attrs.get("data-status"):
            block["tone"] = tone_of(node.attrs["data-status"])
        source = self.links.to(node.attrs.get("data-geojson") or "")
        if source and "path" in source:
            block["source"] = source["path"]
            out.append(block)
            return
        try:
            geometry = json.loads(node.attrs.get("data-geometry") or "null")
        except ValueError:
            geometry = None
        if isinstance(geometry, dict) and geometry.get("type"):
            block["geometry"] = geometry
            out.append(block)

    def _simulator(self, node, out):
        """Cost simulation: same inputs as the page's script, drawn natively."""
        names = ("area", "lease-rate", "lease-min", "lease-max", "uwt-rate")
        names += ("uwt-term", "admin-fee")
        values = {}
        for name in names:
            try:
                number = float(node.attrs.get("data-" + name) or 0)
            except ValueError:
                number = 0.0
            values[name.replace("-", "_")] = number
        schemes = [
            {"value": o.attrs.get("value", ""), "label": one_line(o)}
            for select in node.find("select")
            for o in select.find("option")
        ]
        if schemes and values["area"]:
            out.append({"type": "simulator", "schemes": schemes, **values})

    # ------------------------------------------------------------ forms
    def do_form(self, node, out):
        if self._main_admin_form(node):
            self.walk(node, out)
            return
        self._emit_form(node, out)

    def _main_admin_form(self, node):
        """The record form of an officer page: the app has its own screen."""
        return (node.attrs.get("id") or "").endswith("_form") and any(
            classes(n) & {"submit-row"} for n in node.find("div")
        )

    def _outside_control(self, node, out):
        """A control written outside its form (``form="…"``)."""
        form = self.by_form_id.get(node.attrs.get("form") or "")
        if form is not None:
            self._emit_form(form, out)

    def _emit_form(self, node, out):
        indexes = self.form_index.get(id(node), [])
        if not indexes or id(node) in self.used:
            return
        self.used.add(id(node))
        main = [i for i in indexes if not self.forms[i].get("extra")]
        if not main:
            return
        entry = self.forms[main[0]]
        visible = [f for f in entry["fields"] if f["type"] != "hidden"]
        if not visible:
            actions = self._form_actions(node)
            if actions:
                _extend(out, "actions", actions)
            return
        block = {"type": "form", "form": main[0], "fields": len(visible)}
        block["label"] = plain(entry["title"])
        if entry["method"] == "GET" and not entry.get("steps"):
            block = {"type": "filter", "form": main[0], "label": block["label"]}
        if len(main) > 1:  # The same fields with another button, e.g. an export.
            block["others"] = [
                {"form": i, "label": plain(self.forms[i]["title"])} for i in main[1:]
            ]
        confirm = plain(node.attrs.get("data-confirm") or "")
        if confirm:
            block["confirm"] = confirm
        intro = _form_intro(node) if block["type"] == "form" else ""
        if intro:
            block["intro"] = intro
        out.append(block)

    def _form_actions(self, node):
        actions = []
        submits = [n for n in node.find() if n.tag in {"button", "input"}]
        confirm = node.attrs.get("data-confirm") or ""
        for index in self.form_index.get(id(node), []):
            entry = self.forms[index]
            if entry["method"] == "GET" and not entry["fields"]:
                continue
            button = next((n for n in submits if n.text() == entry["title"]), None)
            names = classes(button) if button is not None else set()
            asked = confirm or (
                button.attrs.get("data-confirm", "") if button is not None else ""
            )
            action = {"label": plain(entry["title"]), "form": index}
            action["style"] = _style_of(names, entry["title"])
            if asked:
                action["confirm"] = plain(asked)
            self.used.add(id(node))
            actions.append(action)
        return actions


# ---------------------------------------------------------------- helpers
def type_of(run):
    """The Node class, taken from the tree so this module needs no import."""
    from users.mobile_workflows import Node

    return Node


def _all(node):
    for child in _elements(node):
        yield child
        yield from _all(child)


def _is_hint(node):
    """Help text printed under a control."""
    parts = [n for n in _elements(node) if not _hidden(n)]
    loose = any(str(c).strip() for c in node.children if not is_node(c))
    own = classes(node) & HINT_CLASSES
    return bool(own or parts and not loose) and (
        bool(own) or all(classes(n) & HINT_CLASSES for n in parts)
    )


def _forms(node):
    return [n for n in _descendants(node) if n.tag == "form"]


def _buttons(node):
    return [n for n in _descendants(node) if n.tag in {"button", "form"}]


def _schedule_status(names):
    if "overdue" in names:
        return {"badge": {"text": "Lewat tenggat", "tone": "danger"}}
    if names & {"closed", "done"}:
        return {"badge": {"text": "Selesai", "tone": "success"}}
    if "al-gantt-diamond" in names:
        return {"badge": {"text": "Tonggak", "tone": "info"}}
    return {}


def _styled_buttons(node):
    return [
        n
        for n in _descendants(node, skip=_forms(node))
        if n.tag == "a" and classes(n) & BUTTON_CLASSES
    ]


def _parent_link(root, node):
    """The link that wraps ``node``, for <a><strong>…</strong></a>."""
    for anchor in _descendants(root):
        if anchor.tag == "a" and any(n is node for n in _descendants(anchor)):
            return anchor
    return None


LINK_KEYS = ("path", "open", "download")


def _leads(item):
    return any(key in item for key in ("path", "url", "open", "actions"))


def _promoted(item):
    """Tapping the row does what its only "details" button did."""
    actions = item.get("actions", [])
    if "path" in item or len(actions) != 1 or "path" not in actions[0]:
        return item
    if actions[0]["label"].lower() not in OPEN_LABELS:
        return item
    action = item.pop("actions")[0]
    return {**item, **{k: action[k] for k in LINK_KEYS if k in action}}


def _style_of(names, label):
    if "btn-danger" in names or "dk-danger" in names:
        return "danger"
    if names & {"btn-accent", "default"}:
        return "primary"
    if tone_of(label) == "danger":
        return "danger"
    if names & {"btn-outline", "btn-small", "btn-icon"}:
        return "secondary"
    return "primary" if "btn" in names else "secondary"


def _button_style(node):
    return _style_of(classes(node), one_line(node))


def _chip(node):
    chip = {"text": one_line(node), "tone": tone_of(one_line(node))}
    names = classes(node)
    for name, tone in (("warn", "warning"), ("danger", "danger"), ("info", "info")):
        if name in names:
            chip["tone"] = tone
    color = _color(node)
    if color:
        chip["color"] = color
    return chip


def _decoration(text):
    """Text without emoji, keeping its lines."""
    return "\n".join(
        re.sub(r" +", " ", EMOJI.sub("", x)).strip() for x in text.split("\n")
    )


def plain_lines(text):
    lines = (plain(line) for line in text.split("\n"))
    return "\n".join(line for line in lines if re.search(r"\w", line))


def _lines(node):
    """Lines of a card: <strong>, <small> and <span> side by side each get one."""
    lines = []
    for child in node.children:
        if not is_node(child):
            lines.append(re.sub(r"\s+", " ", child))
        elif _hidden(child) or child.tag == "br":
            lines.append("")
        elif _elements(child) and not any(
            str(c).strip() for c in child.children if not is_node(c)
        ):
            lines += _lines(child)
        elif child.tag in INLINE_TAGS and child.tag != "span" and _glued(lines):
            lines[-1] += text_of(child)
        else:
            lines.append(text_of(child))
    return lines


def _glued(lines):
    """True inside a sentence, e.g. "Nilai <b>80</b>"."""
    return bool(lines and re.search(r"\w", lines[-1]) and lines[-1].endswith(" "))


def _linked_title(links, text):
    """``<a>Judul</a><br>keterangan`` is a list entry, not a sentence."""
    head, _, rest = text.partition("\n")
    if len(links) != 1 or plain(head) != links[0]["label"] or not rest:
        return None
    link = {key: value for key, value in links[0].items() if key != "label"}
    return {"title": links[0]["label"], "subtitle": plain_lines(rest), **link}


def _leftover(text, *removed):
    """``text`` without the words already used as a title."""
    flat = text.replace("\n", " \n ")
    for part in removed:
        if part:
            flat = flat.replace(part, "", 1)
    lines = (re.sub(r"\s+", " ", line).strip() for line in flat.split("\n"))
    cleaned = (line.strip(" ·:|–—-,") for line in lines)
    return "\n".join(line for line in cleaned if re.search(r"\w", line))


def _bullet(li):
    strong = next((n for n in _elements(li) if not _hidden(n)), None)
    text = plain_lines(text_of(li))
    if strong is not None and strong.tag == "strong":
        title = one_line(strong)
        if plain(text).startswith(title) and len(title) < len(text):
            return {"title": title.rstrip(".:"), "text": _leftover(text, title)}
    head, _, rest = text.partition("\n")
    if rest:
        return {"title": head, "text": rest}
    return {"text": text} if text else None


def _cells(tr):
    return [n for n in _elements(tr) if n.tag in {"td", "th"} and not _hidden(n)]


def _split_header(rows):
    if rows and all(c.tag == "th" for c in _cells(rows[0])) and len(rows[0].children):
        return [one_line(c) for c in _cells(rows[0])], rows[1:]
    return [], rows


def _is_comparison(header, body):
    rows = [_cells(tr) for tr in body]
    return (
        len(header) > 1
        and len(rows) > 2
        and all(cells and cells[0].tag == "th" for cells in rows)
    )


def _second_column_names(header, body):
    """1 when the first column only groups the rows (the same region again)."""
    rows = [cells for tr in body if len(cells := _cells(tr)) > 1]
    firsts = [one_line(cells[0]) for cells in rows]
    seconds = [one_line(cells[1]) for cells in rows]
    repeated = len(set(firsts)) < len(firsts)
    named = len(set(seconds)) == len(seconds) and all(
        re.search(r"[A-Za-z]{3}", name) for name in seconds
    )
    return 1 if header and repeated and named else None


def _title_column(labels, cells):
    """Column that names the row, or ``None`` for an empty row."""
    filled = [
        i
        for i, cell in enumerate(cells)
        if plain_lines(text_of(cell)) not in EMPTY_VALUES and not _forms(cell)
    ]
    if not filled:
        return None
    first = filled[0]
    if labels[first].lower() in CODE_HEADERS:
        for name in NAME_HEADERS:
            for index in filled:
                if labels[index].lower() == name:
                    return index
    text = plain_lines(text_of(cells[first]))
    number = text.isdigit() or STAMP.fullmatch(text)
    if number and len(filled) > 1 and first == 0:
        return filled[1]
    return first


def _form_intro(node):
    texts = []
    for p in node.find("p"):
        names = classes(p)
        has_control = any(n.tag in {"input", "select", "textarea"} for n in p.find())
        if has_control or _hidden(p) or names & {"helptext", "help"}:
            continue
        text = text_of(p)
        if text and text not in texts:
            texts.append(text)
    return "\n".join(texts[:3])


def _extend(out, kind, items):
    """Add items to the previous block when it has the same type."""
    if not items:
        return
    if out and out[-1]["type"] == kind and not out[-1].get("empty"):
        out[-1]["items"].extend(items)
    else:
        out.append({"type": kind, "items": items})


def _group_sections(blocks):
    """Everything below a main heading belongs to that heading's section."""
    result, current = [], None
    for block in blocks:
        if block["type"] == "section":
            current = None
            result.append(_titled(block))
            if block.get("fold"):
                result[-1]["fold"] = True
        elif block["type"] == "heading" and block["level"] <= 2:
            current = _section_of(block)
            result.append(current)
        elif current is not None and block["type"] != "pager":
            current["blocks"].append(block)
        else:
            current = None if block["type"] == "pager" else current
            result.append(block)
    return result


def _section_of(heading, blocks=None):
    section = {"type": "section", "title": heading["text"], "blocks": blocks or []}
    for key in ("badge", "more", "link"):
        if key in heading:
            section[key] = heading[key]
    return section


def _titled(block):
    """Move the first heading of a card to the section title."""
    inner = []
    for child in block["blocks"]:
        inner.append(_titled(child) if child["type"] == "section" else child)
    for index, child in enumerate(inner):
        if child["type"] == "heading":
            rest = inner[:index] + inner[index + 1 :]
            return _with_status(_section_of(child, rest))
        if child["type"] not in {"chips", "actions", "links"}:
            break
    first = inner[0] if inner else {}
    short = first.get("type") == "text" and len(first["text"]) <= 90
    if short and "\n" not in first["text"] and "links" not in first:
        if len(inner) > 2 and inner[1]["type"] == "chips":
            title = {"text": first["text"]}
            return _with_status(_section_of(title, inner[1:]))
    return {**block, "blocks": inner}


def _with_status(section):
    """One status label near the top of a card belongs to the card's title,
    and so does its only "open" link."""
    first = section["blocks"][0] if section["blocks"] else {}
    if first.get("type") == "links" and len(first["items"]) == 1:
        if "more" not in section and first["items"][0]["label"].lower() in OPEN_LABELS:
            section["more"] = first["items"][0]
            section["blocks"].pop(0)
    for index, child in enumerate(section["blocks"][:2]):
        if child["type"] != "chips" or "badge" in section:
            continue
        chips = child["items"]
        if len(chips) == 1 and not ({"path", "color", "url"} & set(chips[0])):
            section["badge"] = {"text": chips[0]["text"], "tone": chips[0]["tone"]}
            section["blocks"].pop(index)
            break
    return section


def _folded(blocks):
    """Long guides of several roles open one at a time."""
    guides = [b for b in blocks if b.pop("fold", False) and "title" in b]
    if len(guides) > 1:
        for block in guides:
            block.update(type="disclosure", open=False)
    return blocks


def _tidy(blocks):
    """Drop empty sections and keep one card per visual group."""
    result = []
    blocks = _folded(blocks)
    for block in blocks:
        if block["type"] in {"section", "disclosure"}:
            block["blocks"] = _tidy(block["blocks"])
            if not block["blocks"] and not block.get("link") and not block.get("more"):
                continue
            only = block["blocks"][0] if len(block["blocks"]) == 1 else None
            if only and only["type"] == "section" and "title" not in block:
                block = only
        elif "items" in block and not block["items"] and not block.get("empty"):
            continue
        result.append(block)
    return result
