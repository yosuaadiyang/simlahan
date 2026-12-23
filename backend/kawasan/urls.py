"""URL Kerja Sama Kawasan.

``admin_urlpatterns`` dipasang di /admin/kawasan/ sebelum situs admin (nama
jalur tidak boleh sama dengan nama model admin, mis. ``lot/``), dan
``portal_urlpatterns`` di /portal/kawasan/.
"""

from django.urls import path

from kawasan import public_views, views, workspace

admin_urlpatterns = [
    path("peta/", workspace.map_page, name="kawasan-map"),
    path("peta/data.json", views.map_data, name="kawasan-map-data"),
    path("peta/lot/<int:pk>.json", views.lot_detail, name="kawasan-lot"),
    path("peta/lot/<int:pk>/aksi/", views.lot_action, name="kawasan-lot-action"),
    path("peta/lapisan/<int:pk>.json", views.overlay, name="kawasan-overlay"),
    path("peta/langsung/<int:pk>.json", views.live_layer, name="kawasan-live"),
    path("peta/baru.json", views.new_requests, name="kawasan-new-requests"),
    path("peta/lot/<int:pk>/ubah/", workspace.lot_edit, name="kawasan-lot-edit"),
    path("ruang/kerja.json", workspace.work_data, name="kawasan-work"),
    path(
        "ruang/permohonan/<str:number>.json",
        workspace.request_detail,
        name="kawasan-request",
    ),
    path("ruang/rekap.json", workspace.recap_data, name="kawasan-recap-data"),
    path("ruang/tugas/", workspace.task_create, name="kawasan-task-create"),
    path("ruang/impor/", workspace.import_file, name="kawasan-import"),
    path(
        "ruang/lapisan/<int:pk>/hapus/",
        workspace.layer_delete,
        name="kawasan-layer-delete",
    ),
    path("surat-lot/<int:pk>/berkas/", views.letter_file, name="kawasan-letter-file"),
    path("papan/", views.board, name="kawasan-board"),
    path("papan/<str:number>/teruskan/", views.forward, name="kawasan-forward"),
    path("papan/<str:number>/terima-loi/", views.accept_loi, name="kawasan-accept-loi"),
    path("tugas-tim/", views.tasks, name="kawasan-tasks"),
    path("tugas-tim/<int:pk>/status/", views.task_status, name="kawasan-task-status"),
    path("register-pt/", views.registers, name="kawasan-registers"),
    path("register-pt/cetak/", views.registers_print, name="kawasan-registers-print"),
    path("rekap/", views.recap, name="kawasan-recap"),
    path("rekap/cetak/", views.recap_print, name="kawasan-recap-print"),
]

portal_urlpatterns = [
    path("peta/", public_views.public_map, name="kawasan-public-map"),
    path(
        "peta/data.json", public_views.public_map_data, name="kawasan-public-map-data"
    ),
    path("lot/<str:code>.kml", public_views.lot_kml, name="kawasan-lot-kml"),
    path("lot-terpilih.kml", public_views.lots_kml, name="kawasan-lots-kml"),
    path("zona.kml", public_views.zones_kml, name="kawasan-zones-kml"),
    path("lampiran-peta/", public_views.map_attachment, name="kawasan-map-attachment"),
    path("draf-loi/", public_views.loi_draft, name="kawasan-loi-draft"),
    path("lacak/", public_views.track, name="kawasan-track"),
]
