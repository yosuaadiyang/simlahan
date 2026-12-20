"""Sinyal perubahan data untuk tampilan real time.

Setiap kali baris model SimLahan disimpan/dihapus, versi "topik" model itu
(``"<app>.<model>"``, mis. ``"operasi.sosalert"``) diganti dengan cap waktu
milidetik di cache bersama (DB cache ``simlahan_cache``, dibaca semua worker
uWSGI). Layar yang sedang dibuka memanggil ``GET /v1/realtime/`` (atau
``/akun/realtime/`` untuk sesi portal) tiap beberapa detik. Permintaan ini
sangat ringan (satu SELECT ke cache) dan hanya bila versi topik berubah layar
memuat ulang data yang terdampak. Hasilnya data baru tampil dalam hitungan
detik tanpa harus memuat ulang seluruh data secara berkala.

Kenapa bukan WebSocket/SSE: uWSGI berjalan dengan 16 thread sinkron; satu
koneksi SSE menahan satu thread selama layar terbuka, sehingga 16 layar saja
sudah menghabiskan server. Polling versi yang murah tidak punya batas itu.

Catatan:
- Versi diumumkan setelah transaksi COMMIT (``transaction.on_commit``) agar
  layar tidak memuat data sebelum perubahan terlihat. Dalam satu transaksi,
  banyak penyimpanan digabung menjadi satu penulisan cache.
- ``QuerySet.update()``/``bulk_create()`` tidak memicu sinyal Django; layar
  tetap memuat ulang penuh secara berkala sebagai jaring pengaman.
- Gangguan cache tidak pernah menggagalkan penyimpanan data.
"""

from __future__ import annotations

import logging
import time
from functools import lru_cache

from django.apps import apps
from django.conf import settings
from django.core.cache import cache
from django.db import router, transaction
from django.db.models.signals import m2m_changed, post_delete, post_save

logger = logging.getLogger(__name__)

KEY_PREFIX = "rt:v1:"

# Aplikasi SimLahan yang datanya tampil di layar. Aplikasi pustaka (sesi, log
# audit, antrean tugas, cache) sengaja tidak dilacak.
TRACKED_APPS = (
    "users",
    "forms",
    "leasing",
    "plotsearch",
    "pengadaan",
    "alokasi",
    "asetlahan",
    "operasi",
    "dokumen",
    "persuratan",
    "kawasan",
)

# Model bervolume tinggi yang tidak ditampilkan real time. Selain menghemat
# penulisan cache, pendengar post_delete membuat Django tidak bisa memakai
# "fast delete", sehingga pembersihan massal (mis. jejak GPS lama) menjadi
# lambat bila model ini ikut dilacak.
UNTRACKED_MODELS = frozenset(
    {
        "operasi.officertrackpoint",
        "operasi.importedrecord",
    }
)

DEFAULT_INTERVAL = 3
MAX_TOPICS = 400


def interval_seconds() -> int:
    """Jeda polling yang disarankan ke peramban (detik, 2–60)."""
    value = getattr(settings, "REALTIME_INTERVAL_SECONDS", DEFAULT_INTERVAL)
    try:
        value = int(value)
    except (TypeError, ValueError):
        value = DEFAULT_INTERVAL
    return max(2, min(60, value))


def now_ms() -> int:
    return int(time.time() * 1000)


def topic_for(model) -> str | None:
    # Model historis migrasi (RunPython) tidak diumumkan: layar belum terbuka
    # dan tabel cache bisa jadi belum dibuat saat ``migrate`` berjalan.
    if model.__module__ == "__fake__":
        return None
    # Model proxy berbagi tabel (dan sinyal) dengan model konkretnya.
    meta = model._meta.concrete_model._meta
    if meta.app_label not in TRACKED_APPS:
        return None
    topic = f"{meta.app_label}.{meta.model_name}"
    if topic in UNTRACKED_MODELS:
        return None
    return topic


@lru_cache(maxsize=None)
def app_topics(app_label: str) -> tuple[str, ...]:
    """Semua topik model sebuah aplikasi (termasuk tabel penghubung M2M)."""
    if app_label not in TRACKED_APPS:
        return ()
    try:
        config = apps.get_app_config(app_label)
    except LookupError:
        return ()
    topics = []
    for model in config.get_models(include_auto_created=True):
        topic = topic_for(model)
        if topic:
            topics.append(topic)
    return tuple(sorted(topics))


@lru_cache(maxsize=None)
def known_topics() -> frozenset[str]:
    topics: set[str] = set()
    for label in TRACKED_APPS:
        topics.update(app_topics(label))
    return frozenset(topics)


def expand(selectors) -> list[str]:
    """``["operasi", "asetlahan.task"]`` → daftar topik yang dikenal."""
    known = known_topics()
    result: list[str] = []
    seen: set[str] = set()
    for raw in selectors:
        selector = str(raw).strip().lower()
        if not selector:
            continue
        if "." in selector:
            candidates = (selector,) if selector in known else ()
        else:
            candidates = app_topics(selector)
        for topic in candidates:
            if topic not in seen:
                seen.add(topic)
                result.append(topic)
        if len(result) >= MAX_TOPICS:
            break
    return result[:MAX_TOPICS]


def versions(topics) -> dict[str, int]:
    """Versi terakhir tiap topik (topik yang belum pernah berubah dilewati)."""
    topics = list(topics)
    if not topics:
        return {}
    try:
        stored = cache.get_many([KEY_PREFIX + topic for topic in topics])
    except Exception:  # noqa: BLE001 - cache bermasalah: layar memakai jaring pengaman
        logger.warning("Versi real time tidak dapat dibaca dari cache.", exc_info=True)
        return {}
    result = {}
    for key, value in stored.items():
        try:
            result[key[len(KEY_PREFIX) :]] = int(value)
        except (TypeError, ValueError):
            continue
    return result


def bump(topics) -> None:
    """Tandai topik berubah sekarang (dipanggil setelah COMMIT)."""
    topics = {topic for topic in topics if topic}
    if not topics:
        return
    stamp = now_ms()
    try:
        cache.set_many({KEY_PREFIX + topic: stamp for topic in topics}, timeout=None)
    except Exception:  # noqa: BLE001 - jangan gagalkan penyimpanan data
        logger.warning("Versi real time tidak dapat ditulis ke cache.", exc_info=True)


class _Batch:
    """Topik yang berubah dalam satu transaksi; diumumkan sekali saat COMMIT."""

    def __init__(self, hooks):
        # Django mengganti daftar ``run_on_commit`` setiap COMMIT, ROLLBACK,
        # atau rollback savepoint; identitas daftar menandai batch masih berlaku.
        self.hooks = hooks
        self.topics: set[str] = set()
        self.flushed = False

    def flush(self):
        self.flushed = True
        topics, self.topics = self.topics, set()
        bump(topics)


def mark_changed(topic: str | None, using: str | None = None) -> None:
    if not topic:
        return
    connection = transaction.get_connection(using)
    if not connection.in_atomic_block:
        bump({topic})
        return
    batch = getattr(connection, "_simlahan_realtime_batch", None)
    if batch is None or batch.flushed or batch.hooks is not connection.run_on_commit:
        batch = _Batch(connection.run_on_commit)
        transaction.on_commit(batch.flush, using=using)
        connection._simlahan_realtime_batch = batch
    batch.topics.add(topic)


def _on_save(sender, instance, raw=False, using=None, **kwargs):
    if raw:
        return
    mark_changed(topic_for(sender), using or router.db_for_write(sender))


def _on_delete(sender, instance, using=None, **kwargs):
    mark_changed(topic_for(sender), using or router.db_for_write(sender))


def _on_m2m(sender, instance, action, using=None, **kwargs):
    if action not in ("post_add", "post_remove", "post_clear"):
        return
    using = using or router.db_for_write(sender)
    mark_changed(topic_for(sender), using)
    mark_changed(topic_for(type(instance)), using)


_installed = False


def install() -> None:
    """Pasang pendengar sinyal (dipanggil dari ``UtilsConfig.ready``)."""
    global _installed
    if _installed:
        return
    _installed = True
    # post_save & m2m_changed tidak memengaruhi jalur cepat Django, jadi cukup
    # satu pendengar global yang menyaring aplikasi.
    post_save.connect(_on_save, dispatch_uid="simlahan-realtime-save")
    m2m_changed.connect(_on_m2m, dispatch_uid="simlahan-realtime-m2m")
    # post_delete dipasang per model agar model lain tetap bisa "fast delete".
    for label in TRACKED_APPS:
        try:
            config = apps.get_app_config(label)
        except LookupError:
            continue
        for model in config.get_models(include_auto_created=True):
            if topic_for(model):
                post_delete.connect(
                    _on_delete,
                    sender=model,
                    dispatch_uid=f"simlahan-realtime-delete-{model._meta.label_lower}",
                )
