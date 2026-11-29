from decimal import Decimal

import pytest
from django.apps import apps as django_apps
from django.core.cache import cache

from alokasi.tests.conftest import (  # noqa: F401 - fikstur bersama
    PASSWORD,
    applicant,
    make_applicant,
    make_officer,
    make_plot,
    officer,
    pdf_file,
    private_storage,
    seeded,
    square,
    verifier,
)
from file_operations.private_files import PrivateFileField
from kawasan import builtin
from kawasan.models import KawasanSettings, LandUse, Lot, Region, Zone


@pytest.fixture(autouse=True)
def kawasan_storage(tmp_path):
    """Berkas privat kawasan (surat lot) di direktori sementara."""
    saved = []
    for model in django_apps.get_app_config("kawasan").get_models():
        for field in model._meta.fields:
            if isinstance(field, PrivateFileField):
                storage = field.storage
                saved.append((storage, storage._location))
                storage._location = str(tmp_path)
                storage.__dict__.pop("base_location", None)
                storage.__dict__.pop("location", None)
    yield tmp_path
    for storage, location in saved:
        storage._location = location
        storage.__dict__.pop("base_location", None)
        storage.__dict__.pop("location", None)


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def kawasan(seeded):  # noqa: F811
    """Data bawaan modul (tes berjalan --nomigrations)."""
    builtin.install(django_apps)
    return KawasanSettings.load()


@pytest.fixture
def region(kawasan):
    return Region.objects.create(
        code="W1", name="Wilayah Uji", geometry=square(104.0, 0.7, 0.3)
    )


@pytest.fixture
def zone(region):
    return Zone.objects.create(
        code="Z1", name="Zona Uji", region=region, geometry=square(104.0, 0.7, 0.3)
    )


@pytest.fixture
def make_lot(kawasan, make_plot):  # noqa: F811
    counter = {"n": 0}

    def _make(code=None, use="Industri", size=0.002, x=None, **kwargs):
        counter["n"] += 1
        n = counter["n"]
        plot = make_plot(
            code=code or f"LOT-{n:02d}",
            name=f"Lot uji {n}",
            geometry=square(104.10 + (x if x is not None else n * 0.01), 0.80, size),
            area_m2=Decimal("49000"),
            offer_allocation=True,
        )
        return Lot.objects.create(
            plot=plot, land_use=LandUse.objects.filter(name=use).first(), **kwargs
        )

    return _make


@pytest.fixture
def lot(make_lot):
    return make_lot()
