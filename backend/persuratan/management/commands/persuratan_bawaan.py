"""Pasang kategori & jenis surat bawaan yang belum ada.

python manage.py persuratan_bawaan            # pasang yang belum ada
python manage.py persuratan_bawaan --ulang    # pasang ulang template & isian bawaan
"""

from django.core.management.base import BaseCommand

from persuratan import builtin
from persuratan.models import LetterCategory, LetterType, PersuratanSettings


class Command(BaseCommand):
    help = "Pasang kategori, jenis surat, dan template bawaan persuratan"

    def add_arguments(self, parser):
        parser.add_argument(
            "--ulang",
            action="store_true",
            help="Timpa template & isian jenis bawaan dengan versi aslinya.",
        )

    def handle(self, *args, **options):
        only = None
        if options["ulang"]:
            only = {row["builtin_key"] for row in builtin.type_rows()}
        count = builtin.install(
            LetterCategory, LetterType, PersuratanSettings, only=only
        )
        self.stdout.write(self.style.SUCCESS(f"{count} jenis surat bawaan dipasang."))
