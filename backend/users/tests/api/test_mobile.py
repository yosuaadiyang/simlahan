import datetime
from decimal import Decimal

import pytest
from django.contrib.auth.models import Permission
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from users.mobile_api import tokens

pytestmark = pytest.mark.django_db
BASE = "/v1/mobile/"


def client_for(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION="Bearer " + tokens(user)["access"])
    return client


def test_native_tokens_cannot_open_legacy_officer_api(admin_user):
    client = client_for(admin_user)
    assert client.get(BASE + "catalog/").status_code == 200
    assert client.get("/v1/auth/me/").status_code == 401
    token = AccessToken.for_user(admin_user)
    client.credentials(HTTP_AUTHORIZATION="Bearer " + str(token))
    assert client.get(BASE + "catalog/").status_code == 401


def test_anonymous_and_empty_permissions(user_factory):
    assert APIClient().get(BASE + "catalog/").status_code == 401
    user = user_factory(is_staff=False, is_superuser=False)
    client = client_for(user)
    assert client.get(BASE + "catalog/").json()["resources"] == []
    assert client.get(BASE + "resources/pengadaan.holiday/").status_code == 403
    assert (
        client.post(
            BASE + "resources/pengadaan.holiday/new/", {}, format="json"
        ).status_code
        == 403
    )


def test_refresh_rotation_and_password_revocation(admin_user):
    auth = tokens(admin_user)
    client = APIClient()
    new = client.post(
        BASE + "auth/refresh/", {"refresh": auth["refresh"]}, format="json"
    )
    assert new.status_code == 200
    assert new.json()["refresh"] != auth["refresh"]
    assert (
        client.post(
            BASE + "auth/refresh/", {"refresh": auth["refresh"]}, format="json"
        ).status_code
        == 401
    )
    admin_user.set_password("a-new-long-secret-password!")
    admin_user.save()
    client.credentials(HTTP_AUTHORIZATION="Bearer " + new.json()["access"])
    assert client.get(BASE + "catalog/").status_code == 401


def test_native_crud_uses_business_forms_and_permissions(admin_user):
    from pengadaan.models import Holiday

    client = client_for(admin_user)
    endpoint = BASE + "resources/pengadaan.holiday/"
    schema = client.get(endpoint + "new/")
    assert schema.status_code == 200
    assert {"date", "name"}.issubset({f["name"] for f in schema.json()["fields"]})
    invalid = client.post(endpoint + "new/", {"date": "wrong"}, format="json")
    assert invalid.status_code == 400
    assert any(f["errors"] for f in invalid.json()["fields"])
    saved = client.post(
        endpoint + "new/",
        {"date": "2030-01-02", "name": "Libur uji", "is_collective_leave": False},
        format="json",
    )
    assert saved.status_code == 201
    pk = saved.json()["id"]
    assert Holiday.objects.filter(pk=pk, name="Libur uji").exists()
    assert client.get(endpoint + "?q=Libur").json()["count"] == 1
    changed = client.post(
        endpoint + pk + "/",
        {"date": "2030-01-02", "name": "Revisi libur"},
        format="json",
    )
    assert changed.status_code == 200
    assert client.delete(endpoint + pk + "/").status_code == 204


def test_read_only_role_cannot_write(user_factory):
    user = user_factory(is_staff=False, is_superuser=False)
    user.user_permissions.add(Permission.objects.get(codename="view_holiday"))
    client = client_for(user)
    assert client.get(BASE + "resources/pengadaan.holiday/").status_code == 200
    assert client.get(BASE + "resources/pengadaan.holiday/new/").status_code == 403


def test_scope_hides_other_service_units(user_factory):
    from asetlahan.models import LandAsset
    from leasing.models import ServiceUnit

    user = user_factory(is_staff=True, is_superuser=False)
    user.user_permissions.add(Permission.objects.get(codename="view_landasset"))
    own, other = ServiceUnit.objects.create(name="Satu"), ServiceUnit.objects.create(
        name="Dua"
    )
    user.service_units.add(own)
    a = LandAsset.objects.create(
        code="NATIVE-A", name="Milik unit saya", service_unit=own
    )
    b = LandAsset.objects.create(code="NATIVE-B", name="Unit lain", service_unit=other)
    client = client_for(user)
    endpoint = BASE + "resources/asetlahan.landasset/"
    response = client.get(endpoint)
    assert response.status_code == 200
    assert [r["id"] for r in response.json()["results"]] == [str(a.pk)]
    assert client.get(endpoint + str(b.pk) + "/").status_code == 404


def test_bad_inputs_and_arbitrary_dispatch_rejected(admin_user):
    client = client_for(admin_user)
    assert client.post(BASE + "auth/login/", [], format="json").status_code == 400
    assert (
        client.post(
            BASE + "resources/pengadaan.holiday/new/", [], format="json"
        ).status_code
        == 400
    )
    assert client.get(BASE + "auth/otp/").status_code == 405
    for target in [
        "https://attacker.example/",
        "/admin/",
        "/v1/mobile/catalog/",
        "/komando/api/../",
    ]:
        assert client.get(BASE + "rpc/", {"path": target}).status_code == 404


def test_unknown_otp_cannot_issue_tokens():
    response = APIClient().post(
        BASE + "auth/otp/", {"otp_token": "not-a-uuid", "code": "000000"}, format="json"
    )
    assert response.status_code == 401


def test_every_addable_catalog_resource_produces_a_native_form(admin_user):
    client = client_for(admin_user)
    catalog = client.get(BASE + "catalog/").json()
    failures = []
    for resource in catalog["resources"]:
        if not resource["can_add"]:
            continue
        response = client.get(BASE + "resources/" + resource["key"] + "/new/")
        if response.status_code != 200:
            failures.append((resource["key"], response.status_code))
        else:
            assert isinstance(response.json()["fields"], list)
    assert not failures


def test_native_cannot_modify_final_valuation(admin_user, municipality_factory):
    from pengadaan.enums import ValuationStatus
    from pengadaan.models import AcquisitionParcel, AcquisitionProject, Valuation

    project = AcquisitionProject.objects.create(
        name="Proyek native",
        requiring_agency="Instansi",
        municipality=municipality_factory(),
    )
    parcel = AcquisitionParcel.objects.create(project=project, parcel_number="N1")
    value = Valuation.objects.create(
        parcel=parcel,
        status=ValuationStatus.FINAL,
        valuation_date=datetime.date(2026, 1, 1),
        value_land=Decimal("100"),
    )
    client = client_for(admin_user)
    endpoint = BASE + "resources/pengadaan.valuation/" + str(value.pk) + "/"
    schema = client.get(endpoint).json()
    data = {f["name"]: f["value"] for f in schema["fields"] if f["type"] != "file"}
    data["value_land"] = "999"
    result = client.post(endpoint, data, format="json")
    assert result.status_code == 400
    value.refresh_from_db()
    assert value.value_land == Decimal("100")


def test_applicants_are_isolated_and_cannot_open_officer_resources(user_factory):
    from alokasi.models import Applicant, Application, LandPlot

    first, second = user_factory(is_superuser=False), user_factory(is_superuser=False)
    a = Applicant.objects.create(
        user=first, name="Pemohon A", pic_name="A", phone="08111", address="Alamat A"
    )
    b = Applicant.objects.create(
        user=second, name="Pemohon B", pic_name="B", phone="08222", address="Alamat B"
    )
    plot = LandPlot.objects.create(
        code="NATIVE-PLOT", name="Lahan uji", area_m2=100, is_published=True
    )
    own = Application.objects.create(applicant=a, plot=plot)
    other = Application.objects.create(applicant=b, plot=plot)
    client = client_for(first)
    assert client.get(BASE + "catalog/").json()["user"]["account_type"] == "applicant"
    endpoint = BASE + "resources/portal.applications/"
    assert [r["id"] for r in client.get(endpoint).json()["results"]] == [str(own.pk)]
    assert client.get(endpoint + str(other.pk) + "/").status_code == 404
    assert client.get(BASE + "resources/pengadaan.holiday/").status_code == 403
    assert (
        client.get(BASE + "rpc/", {"path": "/komando/api/ringkasan/"}).status_code
        == 403
    )


def test_public_workflows_are_native_form_data_and_validate_paths():
    client = APIClient(enforce_csrf_checks=True)
    page = client.get(BASE + "workflow/", {"path": "/portal/daftar/"})
    assert page.status_code == 200
    forms = page.json()["forms"]
    assert forms
    assert any(
        f["name"] == "password1" and f["type"] == "password" and f["value"] == ""
        for form in forms
        for f in form["fields"]
    )
    assert not any(
        f["name"] == "csrfmiddlewaretoken" for form in forms for f in form["fields"]
    )
    bad = client.post(
        BASE + "workflow/?path=/portal/daftar/", {"email": "invalid"}, format="json"
    )
    assert bad.status_code == 200
    assert bad.json()["forms"]
    for target in [
        "https://evil.example/portal/",
        "/admin/auth/",
        "/v1/auth/me/",
        "/portal/../admin/",
    ]:
        assert client.get(BASE + "workflow/", {"path": target}).status_code == 404
    assert client.get(BASE + "workflow/", {"path": "/portal/akun/"}).status_code == 401


def test_native_workflow_retains_csrf_validation_and_own_profile_scope(user_factory):
    from alokasi.models import Applicant

    user = user_factory(is_superuser=False)
    me = Applicant.objects.create(
        user=user,
        name="Nama lama",
        nib="1234567890123",
        pic_name="Pemohon",
        phone="08123456789",
        address="Alamat",
        city="Batam",
    )
    client = APIClient(enforce_csrf_checks=True)
    client.credentials(HTTP_AUTHORIZATION="Bearer " + tokens(user)["access"])
    target = BASE + "workflow/?path=/portal/akun/profil/"
    page = client.get(target)
    assert page.status_code == 200
    schema = page.json()["forms"][0]
    data = {f["name"]: f["value"] for f in schema["fields"] if not f["disabled"]}
    data["name"] = "Nama baru"
    result = client.post(target, data, format="json")
    assert result.status_code == 200
    assert result.json().get("redirect") == "/portal/akun/"
    me.refresh_from_db()
    assert me.name == "Nama baru"


def test_all_officer_roles_receive_valid_scoped_catalogs(user_factory):
    import io

    from django.contrib.auth.models import Group
    from django.core.management import call_command

    from utils.group_permissions import UserGroup

    for role in UserGroup:
        Group.objects.get_or_create(pk=role.value, defaults={"name": role.name})
    for command in ["set_group_model_permissions", "set_group_field_permissions"]:
        call_command(command, stdout=io.StringIO())
    for role in UserGroup:
        user = user_factory(is_staff=False, is_superuser=False)
        user.groups.add(Group.objects.get(pk=role.value))
        user.refresh_from_db()
        response = client_for(user).get(BASE + "catalog/")
        assert response.status_code == 200, role
        keys = [r["key"] for r in response.json()["resources"]]
        assert len(keys) == len(set(keys))
        if role == UserGroup.INSTANSI_PEMOHON:
            assert "pengadaan.valuation" not in keys
            assert "pengadaan.compensation" not in keys


def test_command_catalog_uses_native_forms_and_existing_api_rules(admin_user):
    client = client_for(admin_user)
    response = client.get(BASE + "command/")
    assert response.status_code == 200
    payload = response.json()
    titles = {f["title"] for f in payload["forms"]}
    assert {
        "Absen masuk",
        "Absen pulang",
        "Kirim SOS",
        "Laporan kegiatan",
        "Laporan uji tanah",
        "OCR dokumen",
    }.issubset(titles)
    for form in payload["forms"]:
        names = [f["name"] for f in form["fields"]]
        assert len(names) == len(set(names)), form["title"]
        assert form["path"].startswith("/komando/api/")
    chat = client.post(
        BASE + "rpc/?path=/komando/api/chat/",
        {"pesan": "Pesan native uji", "kanal": ""},
        format="json",
    )
    assert chat.status_code == 201
    assert chat.json()["body"] == "Pesan native uji"
    result = client.get(BASE + "rpc/", {"path": "/komando/api/chat/"})
    assert result.status_code == 200
    assert any(m["body"] == "Pesan native uji" for m in result.json()["results"])


def test_existing_drf_api_returns_json_through_native_adapter(admin_user):
    response = client_for(admin_user).get(
        BASE + "rpc/", {"path": "/v1/pengadaan/project/"}
    )
    assert response.status_code == 200
    assert "download" not in response.json()
    assert isinstance(response.json(), (dict, list))


def test_choice_schema_preserves_related_to_field_identifier(municipality_factory):
    from django import forms

    from leasing.models import Municipality
    from users.mobile_api import field_schema

    obj = municipality_factory(identifier="9988")
    form = forms.Form(initial={"city": obj})
    form.fields["city"] = forms.ModelChoiceField(
        queryset=Municipality.objects.all(), to_field_name="identifier"
    )
    schema = field_schema(form["city"])
    assert schema["value"] == "9988"
    assert any(c["value"] == "9988" for c in schema["choices"])


def test_invalid_relation_renders_validation_instead_of_crashing(admin_user):
    response = client_for(admin_user).post(
        BASE + "resources/pengadaan.acquisitionparcel/new/",
        {"project": "not-an-id"},
        format="json",
    )
    assert response.status_code == 400
    assert any(f["errors"] for f in response.json()["fields"])


def test_private_responses_cannot_be_shared_cached(admin_user):
    response = client_for(admin_user).get(BASE + "catalog/")
    assert response["Cache-Control"] == "private, no-store"
    assert "Authorization" in response["Vary"]


def test_native_record_titles_do_not_bypass_field_permissions(
    user_factory, contact_factory, monkeypatch
):
    user = user_factory(is_staff=False, is_superuser=False)
    user.user_permissions.add(
        Permission.objects.get(
            content_type__app_label="leasing", codename="view_contact"
        )
    )
    contact = contact_factory(
        first_name="NAMA_PRIBADI_NATIVE", last_name="RAHASIA_NATIVE"
    )
    client = client_for(user)
    response = client.get(BASE + "resources/leasing.contact/")
    assert response.status_code == 200
    assert "NAMA_PRIBADI_NATIVE" not in response.content.decode()
    assert "RAHASIA_NATIVE" not in response.content.decode()
    detail = client.get(BASE + "resources/leasing.contact/" + str(contact.pk) + "/")
    assert detail.status_code == 200
    assert "NAMA_PRIBADI_NATIVE" not in detail.content.decode()
    from django.contrib import admin

    from leasing.models import Contact

    def preview(model_admin, request, queryset):
        return None

    preview.allowed_permissions = ["view"]
    monkeypatch.setattr(
        admin.site._registry[Contact],
        "get_actions",
        lambda request: {
            "native_privacy_probe": (preview, "native_privacy_probe", "Lihat")
        },
    )
    action = client.get(
        BASE + f"resources/leasing.contact/{contact.pk}/actions/native_privacy_probe/"
    )
    assert action.status_code == 200
    assert "NAMA_PRIBADI_NATIVE" not in action.content.decode()
    assert "RAHASIA_NATIVE" not in action.content.decode()


def test_signature_widget_is_a_native_control():
    from users.mobile_workflows import PageParser, field_metadata

    parser = PageParser()
    parser.feed('<input type="hidden" name="signature" value="">')
    control = next(parser.root.find("input"))
    result = field_metadata(control, {})
    assert result["type"] == "signature"
    assert result["label"] == "Tanda tangan"


def test_hidden_inline_identity_does_not_publish_global_choices(user_factory):
    from django import forms
    from django.contrib.auth import get_user_model

    from users.mobile_api import field_schema

    user_factory(username="unrelated-hidden-user")
    form = forms.Form()
    form.fields["id"] = forms.ModelChoiceField(
        queryset=get_user_model().objects.all(), widget=forms.HiddenInput
    )
    schema = field_schema(form["id"])
    assert schema["type"] == "hidden"
    assert schema["choices"] == []


def test_native_workflow_keeps_external_confirmation_buttons(rf, admin_user):
    from users.mobile_workflows import parse_page

    request = rf.get("/admin/dokumen/downloadrequest/1/change/")
    request.user = admin_user
    page = parse_page(
        request,
        (
            '<main><form id="decide" method="post"><input name="reason" value="Chec'
            'ked"></form><button form="decide" name="decision" value="setuju">Setuj'
            'ui</button><button form="decide" name="decision" value="tolak">Tolak</'
            'button><button form="decide" disabled name="decision" value="invalid">'
            "Tidak tersedia</button></main>"
        ),
        request.path,
    )
    assert [f["submit"]["value"] for f in page["forms"]] == ["setuju", "tolak"]
    assert all(f["fields"][0]["name"] == "reason" for f in page["forms"])


def test_native_workflow_gives_controls_to_the_form_they_name(rf, admin_user):
    from users.mobile_workflows import parse_page

    request = rf.get("/admin/dokumen/downloadrequest/1/change/")
    request.user = admin_user
    page = parse_page(
        request,
        (
            '<main><form id="main" method="post"><input name="note">'
            '<input name="hours" form="decide">'
            '<input type="radio" name="kind" value="a" form="decide">'
            '<button form="decide" name="decision" value="setuju">Setujui</button>'
            '<button form="main">Simpan</button></form>'
            '<form id="decide" method="post" action="decide/"></form></main>'
        ),
        request.path,
    )
    forms = {f["title"]: f for f in page["forms"]}
    assert len(page["forms"]) == 2
    assert [f["name"] for f in forms["Simpan"]["fields"]] == ["note"]
    assert {f["name"] for f in forms["Setujui"]["fields"]} == {"hours", "kind"}
    assert forms["Setujui"]["path"].endswith("/change/decide/")


def test_native_workflow_offers_no_save_on_a_read_only_page(rf, admin_user):
    from users.mobile_workflows import parse_page

    request = rf.get("/admin/alokasi/invoice/1/change/")
    request.user = admin_user

    def forms(controls):
        html = f'<main><form method="post">{controls}</form></main>'
        return parse_page(request, html, request.path)["forms"]

    hidden = '<input type="hidden" name="_popup" value="1">'
    assert forms("") == forms(hidden + '<input name="number" disabled>') == []
    # Filter forms without a button are still sent by the apps.
    assert [f["title"] for f in forms('<select name="status"></select>')] == ["Simpan"]


def test_native_save_works_on_joined_and_grouped_admin_lists(admin_user):
    """Admin lists with annotations or optional joins cannot be locked as such."""
    from alokasi.models import InvestmentSector

    sector = InvestmentSector.objects.create(name="Sektor uji")
    client = client_for(admin_user)
    url = f"{BASE}resources/alokasi.investmentsector/{sector.pk}/"
    data = {f["name"]: f["value"] for f in client.get(url).json()["fields"]}
    saved = client.post(url, {**data, "name": "Sektor revisi"}, format="json")
    assert saved.status_code == 200, saved.json()
    sector.refresh_from_db()
    assert sector.name == "Sektor revisi"


def test_private_download_tickets_are_bound_to_owner_and_keep_unicode(
    admin_user, user_factory, tmp_path, settings
):
    from django.http import HttpResponse

    from users.mobile_actions import file_ticket

    settings.PRIVATE_FILES_LOCATION = str(tmp_path)
    response = HttpResponse(b"private report", content_type="application/pdf")
    response["Content-Disposition"] = (
        "attachment; filename*=UTF-8''laporan%20warga%20%C3%A9.pdf"
    )
    ticket = file_ticket(response, admin_user).data["download"]
    assert APIClient().get(BASE + ticket).status_code == 404
    assert client_for(user_factory()).get(BASE + ticket).status_code == 404
    saved = client_for(admin_user).get(BASE + ticket)
    assert saved.status_code == 200
    assert b"".join(saved.streaming_content) == b"private report"
    assert "filename*=" in saved["Content-Disposition"]
    assert saved["Cache-Control"] == "private, no-store"
    saved.close()


def test_command_related_lookups_preserve_original_permissions(user_factory):
    client = client_for(user_factory(is_staff=True, is_superuser=False))
    for lookup in ["residents", "tasks", "assignees", "findings"]:
        assert client.get(BASE + "command/", {"lookup": lookup}).status_code == 403


def test_native_report_metadata_covers_complex_subtypes(admin_user):
    config = client_for(admin_user).get(BASE + "command/").json()
    report = next(f for f in config["forms"] if f["title"] == "Laporan kegiatan")
    fields = {f["name"]: f for f in report["fields"]}
    assert len(fields) == len(report["fields"])
    assert fields["warga_baru"]["maximum"] == 10
    assert fields["warga"]["encoding"] == "csv"
    assert fields["sikap"]["encoding"] == "stance_map"
    assert fields["ti_pemilik"]["visible_when"]["values"] == ["temuan_ilegal"]
    assert fields["temuan_patroli"]["type"] == "objects"
    assert fields["bibit"]["fields"][1]["type"] == "text"
    assert fields["smart"]["type"] == "file"
    resident_fields = {f["name"]: f for f in fields["warga_baru"]["fields"]}
    assert resident_fields["sikap"]["choices"]
    assert resident_fields["penggarapan"]["choices"]
    assert fields["foto"]["multiple_upload"] is True
    resident = next(f for f in config["forms"] if f["title"] == "Data warga")
    resident_choices = {f["name"]: f for f in resident["fields"]}
    for name in ("sikap", "lahan", "zona", "pilihan", "penggarapan"):
        assert resident_choices[name]["choices"], name


def test_native_task_transition_uses_original_state_machine(admin_user):
    from django.urls import reverse

    from asetlahan.enums import TaskStatus
    from asetlahan.models import Task

    task = Task.objects.create(
        title="Pemeriksaan native", assignee=admin_user, created_by=admin_user
    )
    client = client_for(admin_user)
    target = reverse("operasi-task", args=[task.pk])
    page = client.get(BASE + "rpc/", {"path": target})
    assert page.status_code == 200
    start = next(
        f for f in page.json()["native_actions"] if f["title"] == "Mulai kerjakan"
    )
    result = client.post(
        BASE + "rpc/?path=" + target,
        {f["name"]: f["value"] for f in start["fields"]},
        format="json",
    )
    assert result.status_code == 200
    task.refresh_from_db()
    assert task.status == TaskStatus.IN_PROGRESS
    assert task.komando_events.count() == 1
    again = client.post(BASE + "rpc/?path=" + target, {"aksi": "mulai"}, format="json")
    assert again.status_code == 400


def test_native_daily_report_can_be_opened_and_returned(admin_user, user_factory):
    from django.urls import reverse

    from operasi.models import DailyReport

    report = DailyReport.objects.create(
        author=user_factory(), recipient=admin_user, content="Laporan asli"
    )
    client = client_for(admin_user)
    home = client.get(BASE + "rpc/", {"path": reverse("operasi-daily-reports")})
    assert home.status_code == 200
    row = next(r for r in home.json()["results"] if r["id"] == report.pk)
    detail = client.get(BASE + "rpc/", {"path": row["native_details"][0]["path"]})
    assert detail.status_code == 200
    assert detail.json()["content"] == "Laporan asli"
    action = next(
        f for f in detail.json()["native_actions"] if f["title"] == "Kembalikan laporan"
    )
    result = client.post(
        BASE + "rpc/?path=" + action["path"],
        {"catatan": "Lengkapi bukti"},
        format="json",
    )
    assert result.status_code == 200
    report.refresh_from_db()
    assert report.return_note == "Lengkapi bukti"
    assert report.revision_owner_id == report.author_id


def test_native_excel_export_produces_owned_download(admin_user, tmp_path, settings):
    from django.urls import reverse

    settings.PRIVATE_FILES_LOCATION = str(tmp_path)
    client = client_for(admin_user)
    response = client.get(
        BASE + "rpc/", {"path": reverse("operasi-recap"), "periode": "hari"}
    )
    assert response.status_code == 200
    ticket = response.json()["download"]
    download = client.get(BASE + ticket)
    assert download.status_code == 200
    assert b"".join(download.streaming_content).startswith(b"PK")
    download.close()


def test_native_spatial_import_requires_explicit_preview_selection(admin_user):
    import json

    from django.core.files.uploadedfile import SimpleUploadedFile
    from django.urls import reverse

    data = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"name": "Uji native"},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [
                        [[104.1, 0.8], [104.101, 0.8], [104.101, 0.801], [104.1, 0.8]]
                    ],
                },
            }
        ],
    }

    def upload():
        return SimpleUploadedFile(
            "bidang.geojson",
            json.dumps(data).encode(),
            content_type="application/geo+json",
        )

    client = client_for(admin_user)
    path = reverse("operasi-plot-import")
    preview = client.post(
        BASE + "rpc/?path=" + path,
        {"berkas": upload(), "mode": "baru"},
        format="multipart",
    )
    assert preview.status_code == 200
    form = preview.json()["native_actions"][0]
    assert form["reuse_files"] is True
    choice = next(f for f in form["fields"] if f["name"] == "pilih")
    assert choice["value"] == []
    assert choice["encoding"] == "csv"
    applied = client.post(
        BASE + "rpc/?path=" + path,
        {
            "berkas": upload(),
            "mode": "baru",
            "tahap": "terapkan",
            "pilih": choice["choices"][0]["value"],
        },
        format="multipart",
    )
    assert applied.status_code == 200
    assert applied.json()["created"] == 1


def test_native_login_shares_atomic_normalized_account_limit(user_factory, monkeypatch):
    from rest_framework.throttling import ScopedRateThrottle

    from utils import ratelimit

    monkeypatch.setattr(ScopedRateThrottle, "allow_request", lambda *args: True)
    user = user_factory(username="native-limit", is_active=True)
    user.set_password("native-login-example-2026!")
    user.save()
    key = "users:login-throttle:native-limit"
    for _ in range(10):
        assert ratelimit.consume(key, 10, 60)
    response = APIClient().post(
        BASE + "auth/login/",
        {"username": "ＮＡＴＩＶＥ－ＬＩＭＩＴ", "password": "wrong"},
        format="json",
    )
    assert response.status_code == 429


def test_native_login_syncs_units_only_after_active_auth(user_factory, monkeypatch):
    from users import otp

    monkeypatch.setattr(otp, "required_for", lambda user: False)
    user = user_factory(is_active=True)
    user.set_password("native-login-example-2026!")
    user.save()
    synced = []
    monkeypatch.setattr(
        type(user), "update_service_units", lambda self: synced.append(self.pk)
    )
    data = {"username": user.username, "password": "native-login-example-2026!"}
    client = APIClient()
    assert client.post(BASE + "auth/login/", data, format="json").status_code == 200
    assert synced == [user.pk]
    user.is_active = False
    user.save(update_fields=["is_active"])
    assert client.post(BASE + "auth/login/", data, format="json").status_code == 401
    assert synced == [user.pk]


def test_native_password_shares_budget_and_revokes_other_credentials(
    user_factory, monkeypatch
):
    from rest_framework.authtoken.models import Token
    from rest_framework.throttling import ScopedRateThrottle

    from utils import ratelimit

    monkeypatch.setattr(ScopedRateThrottle, "allow_request", lambda *args: True)
    user = user_factory(is_active=True)
    user.set_password("native-old-example-2026!")
    user.save()
    client = client_for(user)
    key = f"akun-sandi-gagal:{user.pk}"
    for _ in range(10):
        assert ratelimit.consume(key, 10, 3600)
    data = {
        "old_password": "native-old-example-2026!",
        "new_password": "new-native-strong-example-2026!",
    }
    assert client.post(BASE + "auth/password/", data, format="json").status_code == 429
    ratelimit.reset(key)
    invalid = {**data, "new_password": "1"}
    assert (
        client.post(BASE + "auth/password/", invalid, format="json").status_code == 400
    )
    assert ratelimit.failures(key) == 0
    Token.objects.create(user=user)
    previous = tokens(user)
    result = client.post(BASE + "auth/password/", data, format="json")
    assert result.status_code == 200
    assert not Token.objects.filter(user=user).exists()
    assert (
        APIClient()
        .post(BASE + "auth/refresh/", {"refresh": previous["refresh"]}, format="json")
        .status_code
        == 401
    )
    client.credentials(HTTP_AUTHORIZATION="Bearer " + result.json()["access"])
    assert client.get(BASE + "catalog/").status_code == 200


def test_native_investor_accepts_only_the_offer_version_reviewed(user_factory):
    from django.utils import timezone

    from alokasi import enums
    from alokasi.models import Applicant, InvestmentRequest

    user = user_factory(is_superuser=False)
    applicant = Applicant.objects.create(
        user=user,
        name="Investor native",
        pic_name="Investor",
        phone="08111",
        address="Alamat uji",
        is_investor=True,
    )
    investment = InvestmentRequest.objects.create(
        applicant=applicant,
        project_name="Rencana native",
        status=enums.InvestmentStatus.OFFERED,
        offered_at=timezone.now(),
        offer_note="Tarif yang harus dibaca investor",
        offer_area_m2=100,
        offer_rate_per_m2_year=200,
        offer_term_years=5,
        internal_note="Catatan rahasia internal",
    )
    client = client_for(user)
    endpoint = BASE + f"resources/portal.investments/{investment.pk}/actions/accept/"
    confirmation = client.get(endpoint)
    assert confirmation.status_code == 200
    page = confirmation.json()
    assert any(row["value"] == investment.offer_note for row in page["readonly"])
    assert "Catatan rahasia internal" not in str(page)
    payload = {f["name"]: f["value"] for f in page["fields"]}
    assert payload["offered_at"] == investment.offered_at.isoformat()
    assert client.post(endpoint, {}, format="json").status_code == 400
    investment.offered_at += datetime.timedelta(seconds=1)
    investment.offer_note = "Tarif baru yang belum dibaca"
    investment.save(update_fields=["offered_at", "offer_note"])
    assert client.post(endpoint, payload, format="json").status_code == 400
    investment.refresh_from_db()
    assert investment.status == enums.InvestmentStatus.OFFERED
    refreshed = client.get(endpoint).json()
    payload = {f["name"]: f["value"] for f in refreshed["fields"]}
    assert client.post(endpoint, payload, format="json").status_code == 200
    investment.refresh_from_db()
    assert investment.status == enums.InvestmentStatus.ACCEPTED


def test_shared_mobile_satellite_bounds_match_the_backend_parser():
    import json
    from pathlib import Path

    from django.contrib.gis.geos import GEOSGeometry

    from operasi.satellite import parse_bbox

    fixture_path = (
        Path(__file__).resolve().parents[4] / "mobile/contracts/satellite-bbox.json"
    )
    fixture = json.loads(fixture_path.read_text())
    selected = GEOSGeometry(json.dumps(fixture["geometry"]), srid=4326)
    actual = parse_bbox(fixture["api_bbox"])
    assert actual.extent == selected.extent
    assert fixture["api_bbox_order"] == ["south", "west", "north", "east"]


def test_native_geometry_forms_preserve_wgs84_and_reject_outside_holes():
    import json
    from pathlib import Path

    from django import forms
    from django.contrib.gis.forms import PolygonField
    from django.contrib.gis.geos import GEOSGeometry

    from users.mobile_api import schema_fields
    from users.mobile_geometry import prepare_form

    class TeamBoundaryField(PolygonField):
        pass

    class BoundaryForm(forms.Form):
        boundary = TeamBoundaryField(srid=4326)

    fixture = json.loads(
        (
            Path(__file__).resolve().parents[4] / "mobile/contracts/satellite-bbox.json"
        ).read_text()
    )
    selected = GEOSGeometry(json.dumps(fixture["geometry"]), srid=4326)
    native = prepare_form(BoundaryForm({"boundary": selected.geojson}))
    assert native.is_valid(), native.errors
    assert schema_fields(native)[0]["type"] == "geometry"
    assert native.cleaned_data["boundary"].extent == selected.extent
    assert BoundaryForm().fields["boundary"].widget.map_srid == 3857
    invalid = fixture["geometry"]
    invalid["coordinates"].append(
        [[104.16, 0.88], [104.161, 0.88], [104.161, 0.881], [104.16, 0.88]]
    )
    rejected = prepare_form(BoundaryForm({"boundary": json.dumps(invalid)}))
    assert not rejected.is_valid()
    assert "boundary" in rejected.errors


def test_native_geometry_forms_support_projected_storage_and_display():
    import json
    from pathlib import Path

    from django import forms
    from django.contrib.gis.forms import PolygonField
    from django.contrib.gis.geos import GEOSGeometry

    from users.mobile_api import clean
    from users.mobile_geometry import prepare_form

    class ProjectedForm(forms.Form):
        boundary = PolygonField(srid=3857)

    fixture = json.loads(
        (
            Path(__file__).resolve().parents[4] / "mobile/contracts/satellite-bbox.json"
        ).read_text()
    )
    selected = GEOSGeometry(json.dumps(fixture["geometry"]), srid=4326)
    native = prepare_form(ProjectedForm({"boundary": selected.geojson}))
    assert native.is_valid(), native.errors
    stored = native.cleaned_data["boundary"]
    assert stored.srid == 3857
    returned = GEOSGeometry(json.dumps(clean(stored)), srid=4326)
    assert returned.equals_exact(selected, tolerance=1e-8)
    assert stored.srid == 3857


def test_native_editable_html_and_json_fields_preserve_their_contents():
    import json

    from django import forms

    from users.mobile_api import schema_fields

    class ContentForm(forms.Form):
        content = forms.CharField(widget=forms.Textarea)
        settings = forms.JSONField()

    original = {
        "content": "<p>Contoh <strong>tebal</strong> &amp; teks</p>",
        "settings": {
            "enabled": False,
            "template": "<b>Nama</b>",
            "code": "9007199254740993",
        },
    }
    schema = schema_fields(ContentForm(initial=original))
    data = {f["name"]: f["value"] for f in schema}
    if isinstance(data["settings"], dict):
        data["settings"] = json.dumps(data["settings"])
    saved = ContentForm(data)
    assert saved.is_valid(), saved.errors
    assert saved.cleaned_data == original


def test_native_workflow_exposes_authorized_map_config(admin_user, user_factory):
    from django.urls import reverse

    endpoint = BASE + "workflow/"
    path = reverse("asetlahan-map")
    page = client_for(admin_user).get(endpoint, {"path": path})
    assert page.status_code == 200
    config = page.json()["map"]
    assert config["basemaps"][0]["name"] == "OpenStreetMap"
    assert any(layer["key"] == "aset" for layer in config["layers"])
    assert all(
        layer["url"].startswith("/admin/asetlahan/") for layer in config["layers"]
    )
    user = user_factory(is_staff=True, is_superuser=False)
    assert client_for(user).get(endpoint, {"path": path}).status_code == 403


def test_native_performance_filters_request_the_full_chart_data(admin_user):
    client = client_for(admin_user)
    config = client.get(BASE + "command/").json()
    entry = next(row for row in config["reads"] if row["key"] == "performance")
    form = entry["form"]
    assert form["method"] == "GET"
    assert form["path"].endswith("?rinci=1")
    periods = form["fields"][0]
    assert periods["value"] == "bulan"
    assert {c["value"] for c in periods["choices"]} == {
        "hari",
        "minggu",
        "bulan",
        "bulan-lalu",
        "kuartal",
        "tahun",
    }
    response = client.get(
        BASE + "rpc/", {"path": entry["path"], "periode": "minggu", "rinci": "1"}
    )
    assert response.status_code == 200
    assert {"daily", "weekly", "radar"}.issubset(response.json()["detail"])


def test_native_readonly_respects_fields_hidden_by_the_document_admin(
    admin_user, user_factory
):
    from dokumen import enums
    from dokumen.models import SigningDocument

    viewer = user_factory(is_staff=True, is_superuser=False)
    viewer.user_permissions.add(Permission.objects.get(codename="view_signingdocument"))
    marker = "ISI-RAHASIA-NATIVE-JANGAN-TERBUKA"
    document = SigningDocument.objects.create(
        number="MOBILE-SECRET-1",
        title="Dokumen rahasia",
        body=f"<p>{marker}</p>",
        confidentiality=enums.Confidentiality.SECRET,
        created_by=admin_user,
    )
    endpoint = BASE + f"resources/dokumen.signingdocument/{document.pk}/"
    response = client_for(viewer).get(endpoint)
    assert response.status_code == 200
    assert marker not in str(response.json())
    assert "body" not in {f["name"] for f in response.json()["fields"]}
    authorized = client_for(admin_user).get(endpoint)
    assert authorized.status_code == 200
    assert marker in str(authorized.json())


def test_native_parser_only_reads_named_json_configuration():
    from django.test import RequestFactory

    from users.mobile_workflows import parse_page

    request = RequestFactory().get("/")
    html = (
        '<main><h1>Peta</h1></main><script id="map-config" type="application/json">'
        '{"left":{"name":"Sebelum"},"right":{"name":"Sesudah"}}</script>'
        '<script>throw Error("Never run JS")</script>'
    )
    page = parse_page(request, html, "/admin/asetlahan/peta/")
    assert page["map"]["left"]["name"] == "Sebelum"
    assert "Never run JS" not in str(page)
    assert (
        parse_page(
            request,
            html.replace("application/json", "text/javascript"),
            "/admin/asetlahan/peta/",
        )["map"]
        is None
    )


def test_native_inlines_accept_dates_and_choices_of_their_own_record(admin_user):
    from asetlahan.models import CaseHearing, HeirMember, Heirship, LandAsset, LegalCase

    client = client_for(admin_user)
    asset = LandAsset.objects.create(code="UJI-1", name="Aset uji")
    case = LegalCase.objects.create(title="Perkara uji", opposing_party="Penggugat")
    CaseHearing.objects.create(
        case=case,
        agenda="Mediasi",
        scheduled_at=datetime.datetime(2026, 11, 23, 6, tzinfo=datetime.timezone.utc),
    )
    heirship = Heirship.objects.create(asset=asset, decedent_name="Pewaris uji")
    parent = HeirMember.objects.create(heirship=heirship, name="Anak")
    HeirMember.objects.create(heirship=heirship, name="Cucu", parent=parent)

    for key, pk in (("legalcase", case.pk), ("heirship", heirship.pk)):
        url = f"{BASE}resources/asetlahan.{key}/{pk}/"
        fields = client.get(url).json()["fields"]
        data = {f["name"]: f["value"] for f in fields if f["type"] != "file"}
        saved = client.post(url, data, format="json")
        assert saved.status_code == 200, saved.json()
