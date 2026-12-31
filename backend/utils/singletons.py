"""Baris pengaturan tunggal (pk=1) dibaca sekali per request.

Halaman portal dan aplikasi memanggil ``<Pengaturan>.load()`` dari banyak
tempat (templat, context processor, layanan); tanpa ingatan per request,
satu halaman peta bisa menjalankan kueri pengaturan yang sama 20 kali.
Ingatan ini hanya hidup selama satu request (lihat
``utils.admin_links.CurrentRequestMiddleware``) dan dibuang begitu baris
pengaturan disimpan atau dihapus, sehingga perubahan langsung terbaca.
Di luar request (perintah manage.py, tugas latar) selalu membaca basis data.
"""

from django.db.models.signals import post_delete, post_save

from utils.admin_links import current_request

ATTR = "_simlahan_singletons"


def load(model):
    request = current_request.get()
    memo = None if request is None else request.__dict__.setdefault(ATTR, {})
    if memo is not None and model in memo:
        return memo[model]
    obj, _created = model.objects.get_or_create(pk=1)
    if memo is not None:
        memo[model] = obj
    return obj


def _forget(sender, **kwargs):
    request = current_request.get()
    if request is not None:
        memo = request.__dict__.get(ATTR)
        if memo:
            memo.pop(sender, None)


def install() -> None:
    post_save.connect(_forget, dispatch_uid="simlahan-singleton-save")
    post_delete.connect(_forget, dispatch_uid="simlahan-singleton-delete")
