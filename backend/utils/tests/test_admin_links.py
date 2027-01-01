"""Tombol cari objek terkait di panel admin mengikuti hak lihat pengguna."""

import io

import pytest
from django.contrib.auth.models import Group
from django.core.management import call_command

from utils.group_permissions import UserGroup


@pytest.fixture
def seeded(db):
    for group in UserGroup:
        Group.objects.get_or_create(
            pk=group.value, defaults={"name": group.name.title()}
        )
    call_command("set_group_model_permissions", verbosity=0, stdout=io.StringIO())


def test_lookup_button_hidden_without_view_permission(
    client, seeded, admin_user, django_user_model
):
    officer = django_user_model.objects.create_user("alokasi", is_staff=True)
    officer.groups.add(Group.objects.get(pk=UserGroup.PETUGAS_ALOKASI))
    url = "/admin/kawasan/lotletter/add/"
    client.force_login(officer)
    page = client.get(url).content.decode()
    # Lot boleh dilihat Petugas Alokasi, surat keluar persuratan tidak.
    assert 'id="lookup_id_lot"' in page
    assert 'name="outgoing_letter"' in page
    assert 'id="lookup_id_outgoing_letter"' not in page
    client.force_login(admin_user)
    assert 'id="lookup_id_outgoing_letter"' in client.get(url).content.decode()


def test_internal_pic_is_picked_from_officers(
    client, seeded, admin_user, django_user_model
):
    django_user_model.objects.create_user("pemohon-biasa", first_name="Pemohon Biasa")
    client.force_login(admin_user)
    page = client.get("/admin/kawasan/lot/add/").content.decode()
    select = page.split('<select name="pic_internal"')[1].split("</select>")[0]
    assert str(admin_user) in select and "Pemohon Biasa" not in select
