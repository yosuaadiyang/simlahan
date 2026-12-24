import pytest


@pytest.mark.django_db
def test_plot_search_without_form_can_be_saved_in_admin(
    admin_client, plot_search_test_data
):
    # Pencarian lahan dibuat dulu, formulirnya dipilih belakangan. Tanpa
    # formulir pun data ini harus tetap bisa disunting di panel admin.
    plot_search = plot_search_test_data
    assert plot_search.form is None
    url = f"/admin/plotsearch/plotsearch/{plot_search.pk}/change/"
    form = admin_client.get(url).context["adminform"].form

    data = {"name": "Nama baru", "form": ""}
    for name in ("subtype", "stage", "search_class"):
        data[name] = form[name].value() or ""
    data["preparers"] = [user.pk for user in plot_search.preparers.all()]
    for name in ("begin_at", "end_at"):
        value = getattr(plot_search, name)
        data[f"{name}_0"] = value.strftime("%Y-%m-%d")
        data[f"{name}_1"] = value.strftime("%H:%M:%S")

    response = admin_client.post(url, data)

    assert response.status_code == 302, response.context["adminform"].form.errors
    plot_search.refresh_from_db()
    assert plot_search.name == "Nama baru"
