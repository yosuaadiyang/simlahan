"""Hitung ulang wilayah/zona, kelas hutan, dan Clean & Clear semua lot.

python manage.py kawasan_hitung
python manage.py kawasan_hitung --timpa-wilayah   # timpa wilayah/zona yang sudah diisi
"""

from django.core.management.base import BaseCommand

from kawasan import spatial


class Command(BaseCommand):
    help = (
        "Hitung ulang wilayah/zona, kelas hutan, dan Clean & Clear semua lot kawasan."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--timpa-wilayah",
            action="store_true",
            help="Isi ulang wilayah & zona dari batas walau sudah diisi.",
        )

    def handle(self, *args, **options):
        assigned = spatial.assign_areas(overwrite=options["timpa_wilayah"])
        count = spatial.compute_all()
        self.stdout.write(
            self.style.SUCCESS(
                f"{count} lot dihitung ulang; {assigned} lot diberi wilayah/zona."
            )
        )
