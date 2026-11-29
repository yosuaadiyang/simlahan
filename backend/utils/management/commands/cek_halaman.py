"""Jelajahi semua halaman SimLahan sebagai pengguna tertentu dan laporkan error.

Hanya permintaan GET di dalam proses (tanpa jaringan), mulai dari menu utama
lalu mengikuti tautan di setiap halaman. Aman dijalankan di server produksi:
tautan keluar/hapus/aktivasi dilewati dan tidak ada formulir yang dikirim.
"""

import re
import time
import traceback
from collections import Counter, deque
from urllib.parse import urljoin, urlsplit

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.test import Client

SEEDS = [
    "/admin/",
    "/admin/kawasan/",
    "/admin/kawasan/peta/",
    "/admin/kawasan/papan/",
    "/admin/kawasan/tugas-tim/",
    "/admin/kawasan/register-pt/",
    "/admin/kawasan/rekap/",
    "/admin/alokasi/",
    "/admin/asetlahan/",
    "/admin/operasi/",
    "/admin/dokumen/",
    "/admin/persuratan/",
    "/portal/",
    "/portal/lahan/",
    "/portal/investasi/",
    "/portal/kawasan/lacak/",
    "/komando/",
    "/aset/lapangan/",
    "/akun/panduan/",
    "/akun/sandi/",
    "/v1/",
]

CRAWL_PREFIXES = ("/admin/", "/portal/", "/komando/", "/aset/", "/akun/", "/v1/")

# Tautan yang mengubah keadaan atau mengakhiri sesi: jangan dibuka.
SKIP = re.compile(
    r"(logout|keluar|hapus|delete|aktivasi|reset|batal|setujui|tolak|kirim-ulang"
    r"|/r/\d+/|/jsi18n/|^/static/|^/media/"
    # Laporan sewa tanpa parameter dikirim lewat surel di latar belakang.
    r"|^/v1/report/.+)",
    re.IGNORECASE,
)

HREF = re.compile(r"""(?:href|src|data-url|data-href)=["']([^"'#\s]+)""")
JSON_URL = re.compile(r'"(https?://[^"\s]+|/(?:v1|admin|portal)/[^"\s]*)"')
DIGITS = re.compile(r"/[0-9a-f-]{1,36}(?=/|$)|\d+")


def _shape(path):
    """Bentuk URL tanpa angka/id, untuk membatasi halaman sejenis."""
    return DIGITS.sub("#", path.split("?", 1)[0])


def _host():
    for host in settings.ALLOWED_HOSTS:
        if host and host != "*" and not host.startswith("."):
            return host
    return "localhost"


def _local(base, href):
    """Jalur + query bila tautan menuju halaman SimLahan yang dijelajahi."""
    target = urlsplit(urljoin(base, href.replace("&amp;", "&")))
    if target.netloc not in ("", _host(), "testserver"):
        return None
    if not target.path.startswith(CRAWL_PREFIXES):
        return None
    return target.path + (f"?{target.query}" if target.query else "")


def _links(url, response):
    if response.status_code in (301, 302, 303, 307, 308):
        found = _local(url, response.get("Location", ""))
        return [found] if found else []
    content_type = response.get("Content-Type", "")
    if content_type.startswith("text/html"):
        pattern = HREF
    elif content_type.startswith("application/json"):
        pattern = JSON_URL
    else:
        return []
    body = response.content.decode("utf-8", "replace")
    return [
        found for found in map(lambda h: _local(url, h), pattern.findall(body)) if found
    ]


def _describe(exc):
    last = traceback.extract_tb(exc.__traceback__)[-1]
    where = f"{last.filename.rsplit('/app/', 1)[-1]}:{last.lineno}"
    return f"{type(exc).__name__}: {exc} ({where})"


class _Crawl:
    def __init__(self, user, limit, per_shape):
        self.user = user
        self.limit = limit
        self.per_shape = per_shape
        self.queue = deque((url, "(awal)") for url in SEEDS)
        self.seen = set()
        self.shapes = Counter()
        self.statuses = Counter()
        self.errors = []
        self.broken = []
        self.other = []
        self.slow = []
        self.enqueued = []
        self.current = None

    def _on_enqueue(self, sender, task, **kwargs):
        self.enqueued.append((self.current, task.get("name") or task.get("func")))

    def _take(self):
        url, referrer = self.queue.popleft()
        if url in self.seen or SKIP.search(url):
            return None
        shape = _shape(url)
        if self.shapes[shape] >= self.per_shape:
            return None
        self.seen.add(url)
        self.shapes[shape] += 1
        return url, referrer

    def _record(self, url, referrer, response, elapsed):
        if elapsed > 5:
            self.slow.append((url, elapsed))
        status = response.status_code
        self.statuses[status] += 1
        if status >= 500:
            self.errors.append((url, referrer, f"HTTP {status}"))
        elif status == 404 and referrer != "(awal)":
            self.broken.append((url, referrer))
        elif status in (400, 403, 404, 405):
            self.other.append((url, referrer, status))
        else:
            for found in _links(url, response):
                if found not in self.seen:
                    self.queue.append((found, url))

    def run(self):
        from django_q.signals import pre_enqueue

        client = Client(
            HTTP_HOST=_host(),
            HTTP_X_FORWARDED_PROTO="https",
            raise_request_exception=True,
        )
        if self.user:
            client.force_login(self.user)
        pre_enqueue.connect(self._on_enqueue, dispatch_uid="cek_halaman")
        started = time.monotonic()
        try:
            while self.queue and len(self.seen) < self.limit:
                item = self._take()
                if not item:
                    continue
                url, referrer = item
                self.current = url
                t0 = time.monotonic()
                try:
                    response = client.get(url, secure=True)
                except (
                    Exception
                ) as exc:  # noqa: BLE001 - dilaporkan, bukan disembunyikan
                    self.statuses["exception"] += 1
                    self.errors.append((url, referrer, _describe(exc)))
                    continue
                self._record(url, referrer, response, time.monotonic() - t0)
        finally:
            pre_enqueue.disconnect(dispatch_uid="cek_halaman")
            if self.user:
                client.logout()
        self.took = time.monotonic() - started
        return self


class Command(BaseCommand):
    help = (
        "Buka semua halaman (panel, portal, komando, aplikasi lapangan, akun, "
        "API) sebagai pengguna tertentu dan laporkan halaman yang error (5xx) "
        "serta tautan rusak (404). Keluar dengan kode 1 bila ada error."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--pengguna",
            action="append",
            default=[],
            help="Nama pengguna yang dipakai (boleh diulang). Bawaan: superuser "
            "aktif pertama, ditambah anonim.",
        )
        parser.add_argument(
            "--batas",
            type=int,
            default=5000,
            help="Jumlah halaman maksimum per pengguna (bawaan 5000).",
        )
        parser.add_argument(
            "--per-bentuk",
            type=int,
            default=3,
            help="Halaman maksimum per bentuk URL, mis. 3 halaman ubah per model.",
        )
        parser.add_argument(
            "--rinci",
            action="store_true",
            help="Tampilkan juga halaman 400/403/405 dan halaman awal yang 404.",
        )
        parser.add_argument(
            "--tanpa-anonim",
            action="store_true",
            help="Jangan jelajahi sebagai pengunjung yang belum masuk.",
        )

    def handle(self, *args, **options):
        User = get_user_model()
        users = []
        for username in options["pengguna"]:
            user = User.objects.filter(username=username, is_active=True).first()
            if not user:
                raise CommandError(f"Pengguna aktif '{username}' tidak ditemukan.")
            users.append(user)
        if not options["pengguna"]:
            user = (
                User.objects.filter(is_superuser=True, is_active=True)
                .order_by("pk")
                .first()
            )
            if not user:
                raise CommandError("Tidak ada superuser aktif. Pakai --pengguna.")
            users.append(user)
        if not options["tanpa_anonim"]:
            users.append(None)

        total_errors = 0
        for user in users:
            total_errors += self._crawl(
                user, options["batas"], options["per_bentuk"], options["rinci"]
            )

        if total_errors:
            raise CommandError(f"{total_errors} halaman error. Lihat daftar di atas.")
        self.stdout.write(self.style.SUCCESS("Semua halaman terbuka tanpa error."))

    def _crawl(self, user, limit, per_shape, detailed):
        crawl = _Crawl(user, limit, per_shape).run()
        label = user.username if user else "(anonim)"
        summary = ", ".join(
            f"{k}: {v}" for k, v in sorted(crawl.statuses.items(), key=str)
        )
        write = self.stdout.write
        write(
            f"\n== {label}: {len(crawl.seen)} halaman dalam {crawl.took:.0f} detik "
            f"({summary})"
        )
        if len(crawl.seen) >= limit:
            write(self.style.WARNING(f"   Batas {limit} halaman tercapai (--batas)."))
        for url, referrer, reason in crawl.errors:
            write(self.style.ERROR(f"   ERROR {url}  <- {referrer}"))
            write(f"         {reason}")
        for url, referrer in crawl.broken:
            write(self.style.WARNING(f"   404   {url}  <- {referrer}"))
        for url, func in crawl.enqueued:
            write(self.style.WARNING(f"   GET memicu tugas latar {func}: {url}"))
        if detailed:
            for url, referrer, status in crawl.other:
                write(f"   {status}   {url}  <- {referrer}")
        for url, elapsed in sorted(crawl.slow, key=lambda item: -item[1])[:10]:
            write(self.style.NOTICE(f"   LAMBAT {elapsed:.1f} dtk  {url}"))
        return len(crawl.errors)
