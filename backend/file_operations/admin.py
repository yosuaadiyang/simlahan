from django.contrib import admin

from file_operations.models.filescan import FileScanStatus


@admin.register(FileScanStatus)
class FileScanStatusAdmin(admin.ModelAdmin):
    list_display = (
        "filepath",
        "content_type",
        "scanned_at",
        "file_deleted_at",
        "error_message",
        "scan_result",
    )
    search_fields = ("filepath",)
    list_filter = ("scanned_at", "file_deleted_at", "error_message", "content_type")

    # Status pindaian dibuat otomatis saat berkas diunggah; semua isian hanya
    # baca, jadi menambah manual hanya menghasilkan baris kosong (galat 500).
    def has_add_permission(self, request):
        return False

    # Dynamically set all fields as read-only
    def get_readonly_fields(self, request, obj=None):
        return [field.name for field in self.model._meta.fields] + ["scan_result"]

    @admin.display(description="Scan result")
    def scan_result(self, scan_status: FileScanStatus) -> str:
        return scan_status.scan_result().value
