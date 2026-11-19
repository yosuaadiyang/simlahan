from django.urls import path

from alokasi import investment_views as iv
from alokasi import views
from users import account_deletion

app_name = "portal"

urlpatterns = [
    path("", views.home, name="home"),
    # Lahan
    path("lahan/", views.plot_list, name="plot_list"),
    path("lahan.geojson", views.plot_geojson, name="plot_geojson"),
    path("lahan/<str:code>/", views.plot_detail, name="plot_detail"),
    path("lahan/<str:code>/foto/", views.plot_photo, name="plot_photo"),
    path("lahan/<str:code>/profil.pdf", iv.plot_profile_pdf, name="plot_profile_pdf"),
    path("lahan/<str:code>/simpan/", iv.save_toggle, name="plot_save"),
    path(
        "lahan/<str:code>/ajukan/", views.application_create, name="application_create"
    ),
    # Investasi
    path("investasi/", iv.investment_home, name="investment_home"),
    path("investasi/peta/", iv.investment_map, name="investment_map"),
    path("investasi/peta.json", iv.investment_data, name="investment_data"),
    path("investasi/kawasan/<slug:slug>/", iv.zone_detail, name="investment_zone"),
    path(
        "investasi/kawasan/<slug:slug>/foto/",
        iv.zone_photo,
        name="investment_zone_photo",
    ),
    path("investasi/bandingkan/", iv.compare, name="investment_compare"),
    path("investasi/daftar/", iv.investor_register, name="investor_register"),
    path("investasi/ajukan/", iv.request_create, name="investment_request_create"),
    path("investasi/tersimpan/", iv.saved_list, name="investment_saved"),
    path("investasi/permintaan/", iv.request_list, name="investment_requests"),
    path(
        "investasi/permintaan/<str:number>/",
        iv.request_detail,
        name="investment_request",
    ),
    path(
        "investasi/permintaan/<str:number>/terima/",
        iv.request_accept,
        name="investment_request_accept",
    ),
    path(
        "investasi/permintaan/<str:number>/tolak-penawaran/",
        iv.request_decline,
        name="investment_request_decline",
    ),
    path(
        "investasi/permintaan/<str:number>/batal/",
        iv.request_cancel,
        name="investment_request_cancel",
    ),
    path(
        "investasi/permintaan/<str:number>/lampiran/",
        iv.request_attachment,
        name="investment_request_attachment",
    ),
    path(
        "investasi/permintaan/<str:number>/pesan/<int:pk>/lampiran/",
        iv.message_attachment,
        name="investment_message_attachment",
    ),
    # Layanan & informasi
    path("layanan/", views.service_catalog, name="services"),
    path("layanan/ketentuan-umum/", views.services_page, name="service_terms"),
    path("layanan/<slug:slug>/", views.service_catalog_detail, name="service_detail"),
    path("kalkulator-uwt/", views.uwt_calculator, name="uwt_calculator"),
    path("lacak/", views.track_application, name="track"),
    path("bantuan/", views.help_page, name="help"),
    path("bantuan/kontak/", views.contact, name="contact"),
    path("informasi/", views.info_index, name="info_index"),
    path("informasi/formulir/", views.forms_page, name="forms"),
    path(
        "informasi/pemenang-alokasi-terbuka/",
        views.open_winners,
        name="open_winners",
    ),
    path("informasi/kategori/<str:category>/", views.info_index, name="info_category"),
    path("informasi/<slug:slug>/", views.info_detail, name="info_detail"),
    path(
        "informasi/<slug:slug>/lampiran/", views.info_attachment, name="info_attachment"
    ),
    path("informasi/<slug:slug>/gambar/", views.info_image, name="info_image"),
    path("verifikasi/", views.verify_document, name="verify"),
    path("verifikasi/<uuid:token>/", views.verify_document, name="verify_token"),
    # Akun
    path("daftar/", views.register, name="register"),
    path("aktivasi/kirim-ulang/", views.resend_activation, name="resend_activation"),
    path("aktivasi/<str:uidb64>/<str:token>/", views.activate, name="activate"),
    path("masuk/", views.PortalLoginView.as_view(), name="login"),
    path("privasi/", account_deletion.privacy_page, name="privacy"),
    path("sumber-informasi/", views.official_sources_page, name="official_sources"),
    path("hapus-akun/", account_deletion.portal_page, name="account_delete"),
    path("keluar/", views.logout_view, name="logout"),
    path("lupa-sandi/", views.PortalPasswordResetView.as_view(), name="password_reset"),
    path(
        "lupa-sandi/terkirim/",
        views.PortalPasswordResetDoneView.as_view(),
        name="password_reset_done",
    ),
    path(
        "atur-sandi/<str:uidb64>/<str:token>/",
        views.PortalPasswordResetConfirmView.as_view(),
        name="password_reset_confirm",
    ),
    path(
        "atur-sandi/selesai/",
        views.PortalPasswordResetCompleteView.as_view(),
        name="password_reset_complete",
    ),
    path("akun/", views.dashboard, name="dashboard"),
    path("akun/profil/", views.profile, name="profile"),
    path("akun/sandi/", views.password_change, name="password_change"),
    # Permohonan
    path(
        "permohonan/<str:number>/", views.application_detail, name="application_detail"
    ),
    path(
        "permohonan/<str:number>/ubah/", views.application_edit, name="application_edit"
    ),
    path(
        "permohonan/<str:number>/dokumen/",
        views.document_upload,
        name="document_upload",
    ),
    path(
        "permohonan/<str:number>/dokumen/<int:pk>/",
        views.document_download,
        name="document_download",
    ),
    path(
        "permohonan/<str:number>/dokumen/<int:pk>/hapus/",
        views.document_delete,
        name="document_delete",
    ),
    path(
        "permohonan/<str:number>/ajukan/",
        views.application_submit,
        name="application_submit",
    ),
    path(
        "permohonan/<str:number>/terima/",
        views.application_accept_transfer,
        name="application_accept_transfer",
    ),
    path(
        "permohonan/<str:number>/batal/",
        views.application_cancel,
        name="application_cancel",
    ),
    # Tagihan
    path("tagihan/<str:number>/pdf/", views.invoice_pdf, name="invoice_pdf"),
    path(
        "tagihan/<str:number>/bukti/",
        views.invoice_proof_upload,
        name="invoice_proof_upload",
    ),
    path(
        "tagihan/<str:number>/bukti/lihat/", views.invoice_proof, name="invoice_proof"
    ),
    # Dokumen terbit
    path("dokumen/<uuid:token>/unduh/", views.issued_download, name="issued_download"),
    # Alokasi
    path("alokasi/<int:pk>/", views.allocation_detail, name="allocation_detail"),
    path(
        "alokasi/<int:pk>/progres/",
        views.development_report_create,
        name="development_report_create",
    ),
    path(
        "alokasi/<int:pk>/progres/<int:report_pk>/lampiran/",
        views.development_attachment,
        name="development_attachment",
    ),
    path("alokasi/<int:pk>/peralihan/", views.transfer_create, name="transfer_create"),
    path("alokasi/<int:pk>/layanan/", views.service_create, name="service_create"),
]
