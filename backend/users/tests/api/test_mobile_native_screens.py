"""Home, lists with filters, and the reading view of a record."""

import datetime

import pytest
from django.contrib.auth.models import Permission
from django.urls import reverse
from django.utils import timezone

from users.tests.api.test_mobile import BASE, client_for

pytestmark = pytest.mark.django_db


@pytest.fixture
def asset(admin_user):
    from asetlahan.models import LandAsset

    return LandAsset.objects.create(
        code="AST-1", name="Kantor uji", status="terokupasi", area_m2="1250.50"
    )


@pytest.fixture
def task(admin_user, asset):
    from asetlahan.models import Task

    return Task.objects.create(
        title="Pasang patok",
        assignee=admin_user,
        asset=asset,
        due_date=timezone.localdate() - datetime.timedelta(days=2),
    )


def grant(user, *names):
    for name in names:
        app, codename = name.split(".")
        user.user_permissions.add(
            Permission.objects.get(content_type__app_label=app, codename=codename)
        )


def blocks_by_title(payload):
    return {block.get("title"): block for block in payload["blocks"]}


# ---------------------------------------------------------------- home
def test_home_shows_own_work_and_shortcuts_to_native_screens(admin_user, task):
    from users import mobile_home

    payload = client_for(admin_user).get(BASE + "home/").json()
    sections = blocks_by_title(payload)
    (row,) = sections["Tugas saya"]["blocks"][0]["items"]
    assert row["title"] == "Pasang patok"
    assert row["badge"] == {"text": "Lewat tenggat", "tone": "danger"}
    assert row["open"]["screen"] == "record" and row["open"]["id"] == str(task.pk)
    todo = sections["Perlu tindakan"]["blocks"][0]["items"]
    late = next(item for item in todo if item["title"] == "Tugas lewat tenggat")
    assert late["open"]["filters"] == {"milik": "terlambat"}
    (quick,) = sections["Akses cepat"]["blocks"]
    assert quick["type"] == "shortcuts"
    assert all("path" in s or "open" in s for s in quick["items"])
    # A short list: the full menu lives under Data, so nothing is offered twice.
    assert len(quick["items"]) <= mobile_home.SHORTCUT_LIMIT
    assert sections["Akses cepat"]["more"]["open"] == {"screen": "data"}


def test_every_home_filter_is_accepted_by_its_list(admin_user, task, user_factory):
    """A tap on "Perlu tindakan" must not end on "Saringan tidak dikenal"."""
    from users import mobile_home

    client = client_for(admin_user)
    links = [
        mobile_home._records("dokumen.permitrecord", status__exact="diajukan"),
        mobile_home._records("dokumen.downloadrequest", status__exact="menunggu"),
        mobile_home._records("alokasi.application", status__exact="diajukan"),
        mobile_home._records("alokasi.invoice", status__exact="menunggu_verifikasi"),
        mobile_home._records("alokasi.investmentrequest", status__exact="diajukan"),
        mobile_home._records("asetlahan.task", milik="terlambat"),
        mobile_home._records("users.accountdeletionrequest"),
    ]
    for link in links:
        target = link["open"]
        url = f"{BASE}resources/{target['key']}/"
        assert client.get(url, target["filters"]).status_code == 200, target["key"]


def test_home_is_scoped_to_the_user(user_factory, task):
    user = user_factory(is_staff=False, is_superuser=False)
    payload = client_for(user).get(BASE + "home/").json()
    sections = blocks_by_title(payload)
    assert sections["Perlu tindakan"]["blocks"][0]["items"] == []
    assert "Tugas saya" not in sections


def test_home_of_an_applicant_is_their_portal_page(user_factory):
    from alokasi.models import Applicant

    user = user_factory(is_superuser=False, is_staff=False)
    Applicant.objects.create(
        user=user, name="PT Uji", pic_name="A", phone="08111", address="Alamat"
    )
    payload = client_for(user).get(BASE + "home/").json()
    assert payload["header"]["title"] == "PT Uji"
    assert "Permohonan saya" in blocks_by_title(payload)


# ---------------------------------------------------------------- lists
def test_list_offers_the_officer_filters_and_orders(admin_user, task, asset):
    from asetlahan.models import Task

    Task.objects.create(title="Aspal jalan", status="selesai")
    client = client_for(admin_user)
    url = BASE + "resources/asetlahan.task/"
    page = client.get(url).json()
    status = next(f for f in page["filters"] if f["label"] == "Status")
    done = next(c for c in status["choices"] if c["label"] == "Selesai")
    filtered = client.get(url, done["params"]).json()
    assert [row["item"]["title"].split(" ", 1)[1] for row in filtered["results"]] == [
        "Aspal jalan"
    ]
    assert next(f for f in filtered["filters"] if f["label"] == "Status")["active"]
    title = next(s for s in page["sorts"] if s["label"] == "Judul tugas")
    names = [
        row["title"]
        for row in client.get(url, {"o": "-" + title["value"]}).json()["results"]
    ]
    assert "Pasang patok" in names[0]


def test_rows_carry_status_and_labelled_facts(admin_user, asset):
    page = client_for(admin_user).get(BASE + "resources/asetlahan.landasset/").json()
    (row,) = page["results"]
    assert row["item"]["badge"] == {"text": "Terokupasi", "tone": "danger"}
    assert {"label": "Luas (m²)", "value": "1.250,5"} in row["item"]["facts"]
    assert row["values"]  # Apps before 1.1.0 read these.


@pytest.mark.parametrize(
    "params", [{"description": "a"}, {"assignee__password__startswith": "p"}, {"x": 1}]
)
def test_unknown_filters_cannot_probe_hidden_fields(admin_user, task, params):
    response = client_for(admin_user).get(BASE + "resources/asetlahan.task/", params)
    assert response.status_code == 400
    assert response.json()["detail"] == "Saringan tidak dikenal."


def test_related_record_links_open_a_filtered_list(admin_user, task, asset):
    from asetlahan.models import Task

    Task.objects.create(title="Tanpa aset")
    client = client_for(admin_user)
    url = BASE + "resources/asetlahan.task/"
    rows = client.get(url, {"asset__id__exact": asset.pk}).json()["results"]
    assert [row["id"] for row in rows] == [str(task.pk)]


def test_lists_without_an_office_page_still_get_columns(
    admin_user, lease_factory, district_factory
):
    lease_factory(district=district_factory(), start_date=datetime.date(2026, 5, 1))
    page = client_for(admin_user).get(BASE + "resources/leasing.lease/").json()
    assert page["results"][0]["item"]["facts"]
    assert page["filters"]
    status = next((f for f in page["filters"] if f["label"] == "Status"), None)
    if status:
        for choice in status["choices"]:
            response = client_for(admin_user).get(
                BASE + "resources/leasing.lease/", choice["params"]
            )
            assert response.status_code == 200


def test_sensitive_acquisition_data_is_not_offered(user_factory, rf):
    """The same rule as the acquisition API: no NIK, no bank account."""
    from rest_framework.request import Request

    from pengadaan.models import EntitledParty
    from users.mobile_details import acquisition_fields

    user = user_factory(is_staff=True, is_superuser=False)
    grant(user, "pengadaan.view_entitledparty")
    request = Request(rf.get("/"))
    request.user = user
    names = acquisition_fields(EntitledParty, request)
    assert "name" in names and not names & {"nik", "bank_account_number"}
    grant(user, "pengadaan.view_sensitive_personal_data")
    request.user = type(user).objects.get(pk=user.pk)
    assert "nik" in acquisition_fields(EntitledParty, request)


# ---------------------------------------------------------------- record
def test_record_opens_as_a_readable_page(admin_user, task, asset):
    client = client_for(admin_user)
    record = client.get(BASE + f"resources/asetlahan.task/{task.pk}/").json()
    assert record["badge"]["text"] == "Baru"
    facts = {
        fact["label"]: fact
        for section in record["details"]
        for block in section["blocks"]
        if block["type"] == "facts"
        for fact in block["items"]
    }
    linked = next(f for f in facts.values() if "Kantor uji" in f["value"])
    assert linked["open"]["key"] == "asetlahan.landasset"
    assert linked["open"]["id"] == str(asset.pk)
    assert "process" not in record
    opened = client.get(BASE + f"resources/asetlahan.landasset/{asset.pk}/").json()
    assert opened["process"] == reverse(
        "admin:asetlahan_landasset_change", args=[asset.pk]
    )


def test_read_only_officers_see_the_whole_record(user_factory, task):
    """The form leaves out fields that may not be changed; the page must not."""
    user = user_factory(is_staff=True, is_superuser=False)
    grant(user, "asetlahan.view_task")
    record = client_for(user).get(BASE + f"resources/asetlahan.task/{task.pk}/").json()
    assert record["can_save"] is False
    text = str(record["details"])
    assert "Pasang patok" in text and "Tenggat" in text
    assert "'open'" not in text  # No access to the asset: shown, not linked.


def test_details_respect_field_permissions(user_factory, contact_factory):
    from leasing.enums import ContactType

    contact = contact_factory(
        first_name="Ani", last_name="Uji", type=ContactType.PERSON, phone="0811999"
    )
    user = user_factory(is_staff=True, is_superuser=False)
    grant(user, "leasing.view_contact", "leasing.view_contact_first_name")
    response = client_for(user).get(BASE + f"resources/leasing.contact/{contact.pk}/")
    assert response.status_code == 200
    text = str(response.json()["details"])
    assert "Ani" in text and "0811999" not in text


def test_personal_numbers_follow_the_officer_page(user_factory):
    from operasi.models import Resident

    resident = Resident.objects.create(head_name="Uji", nik="9900000000000001")
    user = user_factory(is_staff=True, is_superuser=True)
    shown = client_for(user).get(BASE + f"resources/operasi.resident/{resident.pk}/")
    assert "9900000000000001" in str(shown.json()["details"])
    viewer = user_factory(is_staff=True, is_superuser=False)
    grant(viewer, "operasi.view_resident")
    hidden = client_for(viewer).get(BASE + f"resources/operasi.resident/{resident.pk}/")
    assert "9900000000000001" not in str(hidden.json())


# ---------------------------------------------------------------- workflow
def test_finished_actions_say_what_happened_and_open_the_native_record(admin_user):
    from kawasan.models import KawasanTask

    client = client_for(admin_user)
    target = BASE + "workflow/?hasil=1&path=/admin/kawasan/tugas-tim/"
    form = next(f for f in client.get(target).json()["forms"] if f["method"] == "POST")
    data = {f["name"]: f["value"] or "" for f in form["fields"]}
    answer = client.post(target, {**data, "title": "Rapat lot"}, format="json").json()
    assert KawasanTask.objects.filter(title="Rapat lot").exists()
    assert answer["messages"] == [{"text": "Tugas ditambahkan.", "tone": "success"}]
    assert answer["redirect"].startswith("/admin/kawasan/tugas-tim/")
