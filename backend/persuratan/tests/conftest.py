import importlib
import io

import pytest
from django.apps import apps as django_apps
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command

from dokumen.management.commands.dokumen_contoh_rempang import signature_png
from dokumen.models import SavedSignature
from file_operations.private_files import PrivateFileField
from persuratan import render, services
from persuratan.models import Letter, Letterhead, LetterType, Official
from utils.group_permissions import UserGroup

PASSWORD = "RahasiaKuat123!"


@pytest.fixture(autouse=True)
def private_storage(tmp_path):
    """Berkas privat persuratan disimpan di direktori sementara."""
    storages = set()
    for model in django_apps.get_app_config("persuratan").get_models():
        for field in model._meta.fields:
            if isinstance(field, PrivateFileField):
                storages.add(field.storage)
    saved = []
    for storage in storages:
        saved.append((storage, storage._location))
        storage._location = str(tmp_path)
        storage.__dict__.pop("base_location", None)
        storage.__dict__.pop("location", None)
    yield tmp_path
    for storage, location in saved:
        storage._location = location
        storage.__dict__.pop("base_location", None)
        storage.__dict__.pop("location", None)


@pytest.fixture
def seeded(db):
    """Grup, izin, dan jenis surat bawaan (tes berjalan --nomigrations)."""
    for group in UserGroup:
        Group.objects.get_or_create(pk=group.value, defaults={"name": group.name})
    importlib.import_module("persuratan.migrations.0002_seed_bawaan").seed(
        django_apps, None
    )
    call_command("set_group_model_permissions", verbosity=0, stdout=io.StringIO())


@pytest.fixture
def make_person(seeded):
    def _make(
        username,
        *,
        approve=False,
        control=False,
        group=UserGroup.STAF_PERSURATAN,
        signature=False,
        position="",
    ):
        user = get_user_model().objects.create_user(
            username=username,
            email=f"{username}@pt.test",
            password=PASSWORD,
            first_name=username.title(),
        )
        if group is not None:
            user.groups.add(Group.objects.get(pk=group))
        user.is_staff = True
        user.save()
        Official.objects.create(
            user=user,
            position=position or f"Jabatan {username}",
            can_approve=approve,
            is_document_control=control,
        )
        if signature:
            SavedSignature.objects.create(
                user=user, name=user.first_name, image=signature_png()
            )
        return user

    return _make


@pytest.fixture
def kop(seeded):
    return Letterhead.objects.create(code="MEG", name="PT Maju Eka Guna")


@pytest.fixture
def people(make_person):
    return {
        "creator": make_person("pembuat"),
        "reviewer1": make_person("periksa1", approve=True),
        "reviewer2": make_person("periksa2", approve=True),
        "signer": make_person("direktur", approve=True, signature=True),
        "dc": make_person("arsip", control=True),
        "other": make_person("lain"),
    }


@pytest.fixture
def make_letter(people, kop):
    def _make(code="A.1.1", reviewers=("reviewer1", "reviewer2"), **extra):
        values = {
            "creator": people["creator"],
            "letter_type": LetterType.objects.get(code=code),
            "letterhead": kop,
            "subject": "Pemberitahuan uji",
            "addressee": "Kepala Kantor Uji",
            "body": "<p>Isi surat uji.</p>",
            "signer1": people["signer"],
        }
        values.update(extra)
        letter = Letter.objects.create(**values)
        services.set_chain(letter, [people[name].pk for name in reviewers])
        return letter

    return _make


def send(letter, user, mode=""):
    letter.refresh_from_db()
    services.record_preview(letter, user)
    services.submit(letter, user, mode=mode)
    letter.refresh_from_db()
    return letter


def decide(letter, user, decision, note=""):
    services.decide(letter, user, decision, note)
    letter.refresh_from_db()
    return letter


def digest(letter):
    return render.content_digest(letter)
