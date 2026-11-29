"""Pasang ulang data bawaan Kerja Sama Kawasan.

python manage.py kawasan_bawaan           # tambah yang belum ada
python manage.py kawasan_bawaan --ulang   # kembalikan tahap, peruntukan & alur bawaan
"""

from django.apps import apps
from django.core.management.base import BaseCommand

from kawasan import builtin


class Command(BaseCommand):
    help = "Pasang tahap kerja sama, peruntukan, direktorat, dan alur bawaan."

    def add_arguments(self, parser):
        parser.add_argument(
            "--ulang",
            action="store_true",
            help="Timpa ubahan tahap, peruntukan, dan alur dengan nilai bawaan.",
        )

    def handle(self, *args, **options):
        counts = builtin.install(apps, reset=options["ulang"])
        self.stdout.write(
            self.style.SUCCESS(
                "Data bawaan terpasang: {stages} tahap, {land_uses} peruntukan, "
                "{directorates} direktorat, {steps} langkah alur baru.".format(**counts)
            )
        )
