"""Pages as native blocks: the same meaning, in the same order."""

import json
from pathlib import Path

import pytest
from django.contrib.auth.models import AnonymousUser

from users.mobile_workflows import parse_page

pytestmark = pytest.mark.django_db
CONTRACTS = Path(__file__).resolve().parents[4] / "mobile" / "contracts"


@pytest.fixture
def page(rf):
    def convert(html, user=None, target="/portal/"):
        request = rf.get(target)
        request.user = user or AnonymousUser()
        return parse_page(request, f"<main>{html}</main>", target)

    return convert


def blocks_of(page, html, **kwargs):
    return page(html, **kwargs)["blocks"]


def test_page_matches_the_contract_the_apps_are_tested_with(rf):
    """``page-blocks.json`` is what both apps decode in their own tests.

    Regenerate it after a deliberate change of the converter: run this test
    with ``UPDATE_CONTRACTS=1``.
    """
    import os

    request = rf.get("/portal/")
    request.user = AnonymousUser()
    html = (CONTRACTS / "page-blocks.html").read_text()
    payload = parse_page(request, html, "/portal/")
    actual = {key: payload[key] for key in ("header", "blocks", "forms")}
    path = CONTRACTS / "page-blocks.json"
    if os.environ.get("UPDATE_CONTRACTS"):
        path.write_text(json.dumps(actual, ensure_ascii=False, indent=1) + "\n")
    assert json.loads(json.dumps(actual)) == json.loads(path.read_text())


def test_table_becomes_rows_with_name_status_and_facts(page):
    (block,) = blocks_of(
        page,
        "<table><thead><tr><th>Nomor</th><th>Lahan</th><th>Status</th>"
        "<th>Luas</th></tr></thead><tbody><tr><td>ALK-1</td>"
        '<td><a href="/portal/lacak/">Lot A</a><br>Galang</td>'
        '<td><span class="badge badge-ditolak">Ditolak</span></td>'
        "<td>1.000 m²</td></tr></tbody></table>",
    )
    assert block["items"] == [
        {
            "title": "Lot A",
            "subtitle": "Galang",
            "overline": "ALK-1",
            "badge": {"text": "Ditolak", "tone": "danger"},
            "facts": [{"label": "Luas", "value": "1.000 m²"}],
            "path": "/portal/lacak/",
        }
    ]


def test_empty_table_says_so(page):
    (block,) = blocks_of(
        page,
        "<table><tr><th>A</th><th>B</th></tr>"
        '<tr><td colspan="2">Belum ada data.</td></tr></table>',
    )
    assert block == {"type": "list", "items": [], "empty": "Belum ada data."}


def test_columns_side_by_side_become_one_card_each(page):
    rows = "".join(
        f'<tr><th scope="row">{name}</th><td>{a}</td><td>{b}</td></tr>'
        for name, a, b in (("Luas", "1 ha", "2 ha"), ("Lokasi", "X", "Y"), ("B", 1, 2))
    )
    (block,) = blocks_of(
        page,
        "<table><thead><tr><th>Lahan</th><th>LOT-1<br>Utara</th><th>LOT-2</th></tr>"
        f"</thead><tbody>{rows}</tbody></table>",
    )
    assert [item["title"] for item in block["items"]] == ["Utara", "LOT-2"]
    assert block["items"][0]["overline"] == "LOT-1"
    assert block["items"][1]["facts"][0] == {"label": "Luas", "value": "2 ha"}


def test_sentences_with_links_stay_sentences(page):
    (block,) = blocks_of(
        page,
        '<ol><li>Pilih lahan di <a href="/portal/lahan/">daftar lahan</a>.</li>'
        "<li>Kirim formulir.</li></ol>",
    )
    assert block["type"] == "bullets" and block["ordered"] is True
    first = block["items"][0]
    assert first["text"] == "Pilih lahan di daftar lahan."
    assert first["links"] == [{"label": "daftar lahan", "path": "/portal/lahan/"}]


def test_government_sources_stay_tappable(page):
    """Google Play requires these links to work inside the app."""
    (block,) = blocks_of(
        page,
        '<ul><li><a href="https://peraturan.bpk.go.id/x">PP 18/2021</a><br>'
        "https://peraturan.bpk.go.id/x</li></ul>",
    )
    assert block["items"][0]["title"] == "PP 18/2021"
    assert block["items"][0]["url"] == "https://peraturan.bpk.go.id/x"


@pytest.mark.parametrize(
    "href",
    ["http://contoh.test/", "javascript:alert(1)", "/v1/auth/me/", "/portal/keluar/"],
)
def test_unsafe_or_closed_addresses_are_not_offered(page, href):
    blocks = blocks_of(page, f'<p>Lihat <a href="{href}">ini</a> dulu</p>')
    assert blocks == [{"type": "text", "text": "Lihat ini dulu", "style": "body"}]


def test_sign_in_links_open_the_native_login_only_for_guests(page, admin_user):
    html = '<p>Silakan <a href="/portal/masuk/">masuk</a> dulu</p>'
    (guest,) = blocks_of(page, html)
    assert guest["links"] == [{"label": "masuk", "open": {"screen": "login"}}]
    (signed_in,) = blocks_of(page, html, user=admin_user)
    assert "links" not in signed_in


def test_every_form_of_a_page_is_reachable_from_its_blocks(page):
    """Also inside a folded part and next to a removed heading."""
    payload = page(
        "<details><summary>Lapor</summary><form method=post>"
        "<input name=a><button>Kirim</button></form></details>"
        "<table><tr><th>Nama</th><th></th></tr><tr><td>Satu</td><td>"
        '<form method=post><input type=hidden name=b value=1><button class="btn">'
        "Hapus</button></form></td></tr></table>"
        "<form method=get action=/portal/lahan/><input name=q><button>Cari</button>"
        "<button name=format value=xlsx>Ekspor</button></form>"
    )
    text = json.dumps(payload["blocks"])
    used = {
        index for index in range(len(payload["forms"])) if f'"form": {index}' in text
    }
    assert used == set(range(4))
    folded, rows, search = payload["blocks"]
    assert folded["type"] == "disclosure" and folded["open"] is False
    assert rows["items"][0]["actions"][0]["style"] == "danger"
    assert search["type"] == "filter"
    assert search["others"] == [{"form": 3, "label": "Ekspor"}]


def test_board_schedule_and_shares(page):
    board, schedule, shares = blocks_of(
        page,
        '<section class="kw-col"><header><strong>1. Berkas</strong>'
        '<span class="dk-count">2</span></header><p class="help">Kosong.</p></section>'
        '<div class="al-gantt"><div class="al-gantt-row"><div class="al-gantt-label" '
        'title="Patroli"><a href="/portal/lacak/">TGS-1</a> Patroli</div>'
        '<div class="al-gantt-track"><span class="al-gantt-bar overdue" '
        'title="01-01-2027 – 02-01-2027 · 50%"></span></div></div></div>'
        '<ul class="kw-legend"><li><i style="background:#c4d0da"></i>'
        "Tersedia: 4 lot · 66 ha (55,2%)</li></ul>",
    )
    assert board["title"] == "1. Berkas" and board["badge"]["text"] == "2"
    (task,) = schedule["items"]
    assert task["title"] == "Patroli" and task["percent"] == 50
    assert task["badge"] == {"text": "Lewat tenggat", "tone": "danger"}
    assert shares["items"] == [
        {
            "label": "Tersedia",
            "value": "4 lot · 66 ha",
            "percent": 55.2,
            "color": "#c4d0da",
        }
    ]


def test_officer_links_open_native_screens(page, admin_user):
    (block,) = blocks_of(
        page,
        '<ul><li><a href="/admin/asetlahan/task/?status__exact=baru&q=a">Tugas</a></li>'
        '<li><a href="/admin/asetlahan/task/add/?asset=2">Tambah</a></li>'
        '<li><a href="/admin/asetlahan/task/5/change/">TGS-5</a></li></ul>',
        user=admin_user,
        target="/admin/asetlahan/dasbor/",
    )
    listing, new, record = (item["open"] for item in block["items"])
    assert listing["screen"] == "records" and listing["query"] == "a"
    assert listing["filters"] == {"status__exact": "baru"}
    assert new["screen"] == "new" and new["initial"] == {"asset": "2"}
    assert (record["screen"], record["id"]) == ("record", "5")


def test_officers_are_not_sent_to_applicant_pages(page, admin_user, user_factory):
    html = '<p><a class="btn" href="/portal/investasi/ajukan/">Ajukan LoI</a></p>'
    assert blocks_of(page, html, user=admin_user) == []
    assert blocks_of(page, html)[0]["type"] == "actions"


def test_links_without_permission_are_left_out(page, user_factory):
    user = user_factory(is_staff=True, is_superuser=False)
    html = '<p>Buka <a href="/admin/asetlahan/task/">tugas</a> sekarang</p>'
    (block,) = blocks_of(page, html, user=user, target="/admin/asetlahan/dasbor/")
    assert "links" not in block


def test_links_to_files_are_marked(page):
    (block,) = blocks_of(
        page,
        """<p><a class="btn" href="/portal/lahan/A-1/profil.pdf">Unduh profil</a>
        <a class="btn" href="/portal/lahan/A-1/">Lihat lahan</a></p>""",
    )
    assert [item.get("download") for item in block["items"]] == [True, None]
