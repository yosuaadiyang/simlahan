import pytest
from django.urls import reverse


@pytest.mark.django_db
@pytest.mark.parametrize(
    "url_name", ["v1:lease-detail", "v1:acquisitionproject-detail", "v1:contact-detail"]
)
def test_missing_object_message_is_generic_and_indonesian(admin_client, url_name):
    """Pesan 404 tidak lagi "No Lease matches the given query." (bahasa
    Inggris, menyebut nama model) yang tampil apa adanya di aplikasi utama."""
    response = admin_client.get(reverse(url_name, kwargs={"pk": 999999}))

    assert response.status_code == 404
    assert response.json() == {"detail": "Data tidak ditemukan atau sudah dihapus."}
