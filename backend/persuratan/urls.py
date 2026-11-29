"""URL persuratan.

``admin_urlpatterns`` dipasang di /admin/persuratan/ sebelum situs admin,
``account_urlpatterns`` di /akun/persuratan/ (tanpa login), dan
``public_urlpatterns`` di /portal/persuratan/ (verifikasi keaslian surat).
"""

from django.urls import path

from persuratan import public_views, views

admin_urlpatterns = [
    path("tulis/", views.new, name="persuratan-new"),
    path("surat-saya/", views.mine, name="persuratan-mine"),
    path("persetujuan/", views.tasks, name="persuratan-tasks"),
    path("antrean/", views.queue, name="persuratan-queue"),
    path("semua/", views.all_letters, name="persuratan-all"),
    path("profil/", views.profile, name="persuratan-profile"),
    path("surat/<str:number>/", views.detail, name="persuratan-detail"),
    path("surat/<str:number>/ubah/", views.edit, name="persuratan-edit"),
    path("surat/<str:number>/hapus/", views.delete, name="persuratan-delete"),
    path("surat/<str:number>/pratinjau/", views.preview, name="persuratan-preview"),
    path("surat/<str:number>/pdf/", views.final_pdf, name="persuratan-pdf"),
    path(
        "surat/<str:number>/lampiran/<int:pk>/",
        views.attachment,
        name="persuratan-attachment",
    ),
    path("surat/<str:number>/keputusan/", views.decide, name="persuratan-decide"),
    path("surat/<str:number>/terbitkan/", views.publish, name="persuratan-publish"),
    path(
        "surat/<str:number>/kembalikan/",
        views.control_return,
        name="persuratan-return",
    ),
]

account_urlpatterns = [
    path("daftar/", public_views.signup, name="persuratan-signup"),
    path("aktivasi/", public_views.activate, name="persuratan-activate"),
    path(
        "aktivasi/<str:uidb64>/<str:token>/",
        public_views.activate_confirm,
        name="persuratan-activate-confirm",
    ),
]

public_urlpatterns = [
    path("verifikasi/<uuid:token>/", public_views.verify, name="persuratan-verify"),
]
