"""Data contoh Kerja Sama Kawasan (fiktif, aman diulang).

python manage.py kawasan_contoh_rempang          # buat
python manage.py kawasan_contoh_rempang --hapus  # hapus

Memerlukan lahan contoh ``CONTOH-RMP-…`` (``alokasi_contoh_rempang``) dan,
untuk tautan permintaan & anggota direktorat, akun contoh (``pengguna_contoh``).
Membuat wilayah & zona ``CONTOH-…``, profil lot untuk setiap lahan contoh di
berbagai tahap kerja sama (riwayat, jalur HPL/PL/C&C), register perusahaan
``[CONTOH] …`` (LoI dan booking), surat lot, dan tugas tim. Status lahan di
modul alokasi tidak diubah; lahan tambahan ``CONTOH-RMP-09`` s.d. ``-11``
(tahap "Tersedia", terbuka untuk LoI) dibuat dan dihapus oleh perintah ini.
"""

import datetime
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.gis.geos import MultiPolygon, Polygon
from django.core.management.base import BaseCommand
from django.db import transaction
from django.test import override_settings
from django.utils import timezone

from alokasi import enums as alokasi_enums
from alokasi.importers import area_m2
from alokasi.management.commands import alokasi_contoh_rempang as alokasi_samples
from alokasi.models import InvestmentRequest, LandPlot
from kawasan import enums, services, spatial
from kawasan.models import (
    CompanyRegister,
    Directorate,
    KawasanTask,
    LandUse,
    Lot,
    LotLetter,
    Region,
    RouteStep,
    Stage,
    StageEvent,
    Zone,
)

DOMAIN = "contoh.simlahan.invalid"
MARK = "[CONTOH]"
CODE_PREFIX = "CONTOH-"
ACTOR = "contoh.alokasi"
NOTE = "Data contoh fiktif."
LOCMEM = "django.core.mail.backends.locmem.EmailBackend"


def _box(x1, y1, x2, y2):
    return MultiPolygon(
        Polygon(((x1, y1), (x2, y1), (x2, y2), (x1, y2), (x1, y1))), srid=4326
    )


# Lahan milik data contoh ini: lot "Tersedia" agar alur LoI di portal bisa dicoba.
# (kode, nama, kotak, peruntukan, lahan contoh yang ditiru sektor/kawasan/tarifnya)
OWN_PLOTS = [
    (
        "09",
        "Kawasan Industri Rempang Blok C",
        (104.162, 0.830, 104.165, 0.833),
        "Industri",
        "01",
    ),
    (
        "10",
        "Kawasan Logistik Rempang Blok D",
        (104.150, 0.842, 104.154, 0.846),
        "Pelabuhan & Logistik",
        "07",
    ),
    (
        "11",
        "Resor Teluk Rempang",
        (104.180, 0.802, 104.185, 0.806),
        "Pariwisata",
        "08",
    ),
]

REGIONS = [
    (
        "CONTOH-W1",
        "[CONTOH] Wilayah Rempang Utara",
        1,
        (104.120, 0.8225, 104.240, 0.880),
    ),
    (
        "CONTOH-W2",
        "[CONTOH] Wilayah Rempang Selatan",
        2,
        (104.120, 0.790, 104.240, 0.8225),
    ),
]
ZONES = [
    (
        "CONTOH-Z1",
        "[CONTOH] Zona Industri & Logistik",
        "CONTOH-W1",
        (104.130, 0.8225, 104.170, 0.875),
    ),
    (
        "CONTOH-Z2",
        "[CONTOH] Zona Fasilitas & Campuran",
        "CONTOH-W1",
        (104.170, 0.8225, 104.200, 0.860),
    ),
    (
        "CONTOH-Z3",
        "[CONTOH] Zona Pariwisata Pesisir",
        "CONTOH-W2",
        (104.155, 0.792, 104.225, 0.8225),
    ),
]

# kode lahan contoh → profil lot
LOTS = {
    "01": {
        "use": "Industri",
        "sublot": "C-01",
        "stage": 3,
        "tracks": {"hpl": 1, "pl": 1, "cc": 2},
        "request": "Pabrik Pengolahan Rumput Laut",
        "business_field": "Industri pengolahan hasil laut",
        "building_plan": "Pabrik & gudang bahan baku",
        "pic_investor": "Rina Contoh",
        "investor_contact": "0812-0000-0001 (contoh)",
    },
    "02": {
        "use": "Industri",
        "sublot": "C-02",
        "stage": 6,
        "tracks": {"hpl": 2, "pl": 2, "cc": 3},
        "investor": "[CONTOH] PT Samudra Hijau Industri",
        "business_field": "Industri komponen panel surya",
        "building_plan": "Pabrik perakitan 2 lantai",
        "investment": Decimal("40000000000"),
        "workforce": 120,
        "term_years": 30,
        "start": 120,
        "pic_investor": "Budi Contoh",
        "investor_contact": "0812-0000-0002 (contoh)",
        "register": enums.RegisterStatus.LOI,
    },
    "03": {"use": "Pariwisata", "sublot": "C-03", "stage": 0},
    "04": {"use": "Pelabuhan & Logistik", "sublot": "C-04", "stage": None},
    "05": {"use": "Fasilitas Umum", "sublot": "C-05", "stage": None},
    "06": {
        "use": "Komersial",
        "sublot": "C-06",
        "stage": 9,
        "tracks": {"hpl": 4, "pl": 4, "cc": 4},
        "investor": "[CONTOH] PT Niaga Rempang Sejahtera",
        "business_field": "Perdagangan & jasa",
        "building_plan": "Ruko & pusat perbelanjaan",
        "investment": Decimal("27500000000"),
        "workforce": 85,
        "term_years": 30,
        "start": 400,
        "pic_investor": "Sari Contoh",
        "investor_contact": "0812-0000-0006 (contoh)",
        "register": enums.RegisterStatus.LOI,
    },
    "07": {
        "use": "Pelabuhan & Logistik",
        "sublot": "C-07",
        "stage": 2,
        "tracks": {"hpl": 0, "pl": 1, "cc": 1},
        "request": "Gudang Logistik Berpendingin",
        "business_field": "Logistik berpendingin",
        "building_plan": "Gudang berpendingin 1 lantai",
    },
    "09": {"use": "Industri", "sublot": "C-09", "stage": 0},
    "10": {"use": "Pelabuhan & Logistik", "sublot": "C-10", "stage": 0},
    "11": {"use": "Pariwisata", "sublot": "C-11", "stage": 0},
    "08": {
        "use": "Pariwisata",
        "sublot": "C-08",
        "stage": 1,
        "investor": "[CONTOH] PT Pesona Bahari Nusantara",
        "business_field": "Resor & wisata bahari",
        "register": enums.RegisterStatus.BOOKING,
    },
}

LETTERS = [
    (
        "02",
        1,
        enums.LetterDirection.INCOMING,
        "LoI/CONTOH/001",
        "Surat minat investasi lot C-02",
        60,
    ),
    (
        "02",
        3,
        enums.LetterDirection.OUTGOING,
        "KWS/CONTOH/014",
        "Undangan presentasi rencana bisnis",
        45,
    ),
    (
        "02",
        5,
        enums.LetterDirection.OUTGOING,
        "KWS/CONTOH/022",
        "Jawaban pengelola atas rencana bisnis lot C-02",
        25,
    ),
    (
        "06",
        8,
        enums.LetterDirection.INCOMING,
        "PT-NRS/CONTOH/09",
        "Penandatanganan kesepakatan para pihak",
        15,
    ),
    (
        "01",
        1,
        enums.LetterDirection.INCOMING,
        "LoI/CONTOH/002",
        "Surat minat & peta area lot C-01",
        28,
    ),
]


def _backdate_stages(lot, current: int):
    """Tanggal tahap contoh mundur 10 hari per tahap (tahap kini 5 hari lalu)."""
    now = timezone.now()
    for event in lot.events.filter(
        track=enums.Track.PARTNERSHIP, stage__isnull=False
    ).select_related("stage"):
        days = (current - event.stage.order) * 10 + 5
        StageEvent.objects.filter(pk=event.pk).update(
            created_at=now - datetime.timedelta(days=days)
        )


def sample_lots():
    return Lot.objects.filter(plot__code__startswith=alokasi_samples.PREFIX)


def sample_registers():
    return CompanyRegister.objects.filter(name__startswith=MARK)


def _delete(queryset) -> int:
    """Hapus dan kembalikan jumlah baris model itu sendiri (tanpa kaskade)."""
    return queryset.delete()[1].get(queryset.model._meta.label, 0)


class Command(BaseCommand):
    help = "Buat atau hapus data contoh Kerja Sama Kawasan (fiktif)"

    def add_arguments(self, parser):
        parser.add_argument("--hapus", action="store_true", help="Hapus data contoh")

    def handle(self, *args, **options):
        # Surel ditampung di memori: data contoh tidak pernah mengirim surel.
        with override_settings(EMAIL_BACKEND=LOCMEM):
            if options["hapus"]:
                self._delete()
            else:
                self._create()

    # ------------------------------------------------------------------ hapus

    @transaction.atomic
    def _delete(self):
        letters = LotLetter.objects.filter(subject__startswith=MARK)
        for letter in letters:
            if letter.file:
                letter.file.delete(save=False)
        counts = {
            "surat": _delete(letters),
            "tugas": _delete(KawasanTask.objects.filter(title__startswith=MARK)),
            "register": _delete(sample_registers()),
            "lot": _delete(sample_lots()),
            "lahan": _delete(
                LandPlot.objects.filter(
                    code__in=[alokasi_samples.PREFIX + row[0] for row in OWN_PLOTS]
                )
            ),
            "zona": _delete(Zone.objects.filter(code__startswith=CODE_PREFIX)),
            "wilayah": _delete(Region.objects.filter(code__startswith=CODE_PREFIX)),
        }
        users = get_user_model().objects.filter(email__iendswith=f"@{DOMAIN}")
        for directorate in Directorate.objects.all():
            directorate.members.remove(*users)
        self.stdout.write(
            self.style.SUCCESS(
                "Data contoh kawasan dihapus: "
                + ", ".join(f"{count} {label}" for label, count in counts.items())
            )
        )

    # ------------------------------------------------------------------ buat

    def _create(self):
        plots = {
            plot.code.removeprefix(alokasi_samples.PREFIX): plot
            for plot in LandPlot.objects.filter(code__startswith=alokasi_samples.PREFIX)
        }
        if not plots:
            self.stdout.write(
                "Lahan contoh belum ada. Jalankan alokasi_contoh_rempang lalu perintah ini lagi."
            )
            return
        User = get_user_model()
        actor = User.objects.filter(username=ACTOR).first()
        with transaction.atomic():
            for code, name, box, use, template in OWN_PLOTS:
                plots[code] = self._own_plot(code, name, box, use, plots.get(template))
            regions = self._regions()
            lots = self._lots(plots, actor)
            spatial.assign_areas(Lot.objects.filter(pk__in=[lot.pk for lot in lots]))
            registers = self._registers(lots)
            letters = self._letters(lots, actor)
            self._directorates(User)
            tasks = self._tasks(lots, actor)
            self._routes(actor)
        spatial.compute_all(sample_lots())
        self.stdout.write(
            self.style.SUCCESS(
                f"Data contoh kawasan: {regions} wilayah/zona, {len(lots)} lot, "
                f"{registers} register, {letters} surat, {tasks} tugas."
            )
        )

    def _own_plot(self, code, name, box, use, template) -> LandPlot:
        geometry = _box(*box)
        plot, _created = LandPlot.objects.update_or_create(
            code=alokasi_samples.PREFIX + code,
            defaults={
                "name": f"{name} (CONTOH)",
                "allocation_type": alokasi_enums.AllocationType.REGULAR,
                "status": alokasi_enums.PlotStatus.AVAILABLE,
                "district": "Galang",
                "village": template.village if template else "Rempang Cate",
                "area_m2": area_m2(geometry),
                "zoning": use,
                "intended_use": use,
                "description": "Data fiktif untuk uji coba kerja sama kawasan. "
                "Hapus dengan kawasan_contoh_rempang --hapus.",
                "geometry": geometry,
                "is_published": True,
                "offer_allocation": True,
                "offer_lease": template.offer_lease if template else False,
                "lease_rate_per_m2_year": (
                    template.lease_rate_per_m2_year if template else Decimal("0")
                ),
                "lease_min_years": template.lease_min_years if template else None,
                "lease_max_years": template.lease_max_years if template else None,
                "sector": template.sector if template else None,
                "zone": template.zone if template else None,
                "uwt_rate_per_m2_year": (
                    template.uwt_rate_per_m2_year if template else None
                )
                or Decimal("1500"),
                "has_road_access": True,
                "has_power": True,
                "has_water": True,
            },
        )
        return plot

    def _regions(self) -> int:
        regions = {}
        for code, name, order, box in REGIONS:
            regions[code], _ = Region.objects.update_or_create(
                code=code,
                defaults={"name": name, "order": order, "geometry": _box(*box)},
            )
        for code, name, region, box in ZONES:
            Zone.objects.update_or_create(
                code=code,
                defaults={
                    "name": name,
                    "region": regions[region],
                    "geometry": _box(*box),
                },
            )
        return len(REGIONS) + len(ZONES)

    def _request(self, project: str):
        return (
            InvestmentRequest.objects.filter(
                project_name__startswith=project,
                applicant__user__email__iendswith=f"@{DOMAIN}",
            )
            .select_related("applicant")
            .first()
        )

    def _lots(self, plots, actor) -> list:  # noqa: C901
        today = timezone.localdate()
        result = []
        for code, profile in LOTS.items():
            plot = plots.get(code)
            if plot is None:
                continue
            lot, created = Lot.objects.get_or_create(plot=plot)
            lot.sublot = profile["sublot"]
            lot.island = "Pulau Rempang"
            lot.land_use = LandUse.objects.filter(name=profile["use"]).first()
            lot.internal_note = NOTE
            for field, key in (
                ("business_field", "business_field"),
                ("building_plan", "building_plan"),
                ("pic_investor", "pic_investor"),
                ("investor_contact", "investor_contact"),
            ):
                setattr(lot, field, profile.get(key, ""))
            investment = (
                self._request(profile["request"]) if "request" in profile else None
            )
            if investment is not None:
                lot.investment_request = investment
                lot.investor = investment.applicant
                lot.investor_name = investment.applicant.name
                lot.investment_value = investment.investment_value
                lot.workforce = investment.workforce
                lot.term_years = investment.term_years
            elif "investor" in profile:
                lot.investor_name = profile["investor"]
                lot.investment_value = profile.get("investment")
                lot.workforce = profile.get("workforce")
                lot.term_years = profile.get("term_years")
                if profile.get("start"):
                    lot.start_date = today - datetime.timedelta(days=profile["start"])
            if actor is not None:
                lot.pic_internal = actor
            lot.save()
            order = profile.get("stage")
            stage = (
                Stage.objects.filter(order=order).first() if order is not None else None
            )
            if created or lot.stage_id != (stage.pk if stage else None):
                if stage is not None:
                    # Tahap dilalui berurutan agar riwayat & tanggal tahap terisi.
                    for step in Stage.objects.filter(order__lte=stage.order).order_by(
                        "order"
                    ):
                        services.set_stage(lot, actor, step, NOTE)
                    _backdate_stages(lot, stage.order)
            for track, value in profile.get("tracks", {}).items():
                services.set_track(lot, actor, track, value, NOTE if value else "")
            lot.refresh_from_db()
            result.append(lot)
        return result

    def _registers(self, lots) -> int:
        count = 0
        for lot in lots:
            profile = LOTS[lot.plot.code.removeprefix(alokasi_samples.PREFIX)]
            status = profile.get("register")
            if not status:
                continue
            geometry = None
            if status == enums.RegisterStatus.BOOKING and lot.plot.geometry is not None:
                geometry = lot.plot.geometry.envelope.buffer(0.0008)
                geometry = MultiPolygon(geometry, srid=4326)
            register, _ = CompanyRegister.objects.update_or_create(
                name=profile["investor"],
                defaults={
                    "status": status,
                    "activity": profile.get("business_field", ""),
                    "geometry": geometry,
                    "note": NOTE,
                },
            )
            register.lots.set([lot])
            count += 1
        return count

    def _letters(self, lots, actor) -> int:
        by_code = {
            lot.plot.code.removeprefix(alokasi_samples.PREFIX): lot for lot in lots
        }
        today = timezone.localdate()
        count = 0
        for code, order, direction, number, subject, days in LETTERS:
            lot = by_code.get(code)
            if lot is None:
                continue
            LotLetter.objects.update_or_create(
                lot=lot,
                subject=f"{MARK} {subject}",
                defaults={
                    "date": today - datetime.timedelta(days=days),
                    "direction": direction,
                    "number": number,
                    "party": (
                        "PT contoh" if direction == "masuk" else "Pengelola kawasan"
                    ),
                    "stage": Stage.objects.filter(order=order).first(),
                    "created_by": actor,
                },
            )
            count += 1
        return count

    def _directorates(self, User):
        members = {
            "DBI": "contoh.alokasi",
            "DPT": "contoh.verifikasi",
            "DH": "contoh.hukum",
            "DIR": "contoh.administrator",
        }
        for short_name, username in members.items():
            directorate = Directorate.objects.filter(short_name=short_name).first()
            user = User.objects.filter(username=username).first()
            if directorate is not None and user is not None:
                directorate.members.add(user)

    def _tasks(self, lots, actor) -> int:
        by_code = {
            lot.plot.code.removeprefix(alokasi_samples.PREFIX): lot for lot in lots
        }
        today = timezone.localdate()
        dpt = Directorate.objects.filter(short_name="DPT").first()
        dh = Directorate.objects.filter(short_name="DH").first()
        rows = [
            (
                "02",
                "Survei batas & patok lot C-02",
                dpt,
                -3,
                enums.TaskStatus.IN_PROGRESS,
            ),
            ("02", "Telaah draf perjanjian kerja sama", dh, 7, enums.TaskStatus.NEW),
            ("06", "Serah terima lahan lot C-06", dpt, -30, enums.TaskStatus.DONE),
        ]
        count = 0
        for code, title, directorate, days, status in rows:
            lot = by_code.get(code)
            if lot is None:
                continue
            KawasanTask.objects.update_or_create(
                title=f"{MARK} {title}",
                lot=lot,
                defaults={
                    "directorate": directorate,
                    "due_date": today + datetime.timedelta(days=days),
                    "status": status,
                    "done_at": (
                        timezone.now() if status == enums.TaskStatus.DONE else None
                    ),
                    "note": NOTE,
                    "created_by": actor,
                },
            )
            count += 1
        return count

    def _routes(self, actor):
        """Alur internal permintaan investasi contoh; satu diteruskan ke langkah 2."""
        requests = InvestmentRequest.objects.filter(
            applicant__user__email__iendswith=f"@{DOMAIN}",
            status__in=services.OPEN_REQUEST_STATUSES,
        )
        second = RouteStep.objects.filter(is_active=True).order_by("order")[1:2].first()
        for investment in requests:
            route = services.ensure_route(investment, actor)
            if (
                second is not None
                and actor is not None
                and services.can_forward(actor, route)
                and investment.project_name.startswith("Pabrik Pengolahan Rumput Laut")
                and route.step_id is not None
                and route.step.order < second.order
            ):
                services.forward(investment, actor, second, NOTE)
