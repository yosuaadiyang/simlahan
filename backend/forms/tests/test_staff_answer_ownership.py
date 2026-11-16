"""API jawaban petugas (/v1/answer/) mengikuti aturan kepemilikan yang sama
dengan API publik, dan penyiap pencarian kavling tidak bisa membuat jawaban
tanpa izin forms.add_answer."""

import io

import pytest
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.urls import reverse
from rest_framework.test import APIClient

from forms.models import Answer
from plotsearch.models import AreaSearch
from users.models import User
from utils.group_permissions import UserGroup

from .test_public_answer_ownership import _attachment, _payload

pytestmark = pytest.mark.django_db


def _post(client, payload):
    return client.post(
        reverse("v1:answer-list"), data=payload, content_type="application/json"
    )


def test_preparer_without_add_permission_cannot_create_answer(
    plot_search_target, basic_form
):
    for group in UserGroup:
        Group.objects.get_or_create(
            pk=group.value, defaults={"name": group.name.title()}
        )
    call_command("set_group_model_permissions", verbosity=0, stdout=io.StringIO())
    preparer = User.objects.create_user(username="penyiap", password="x")
    preparer.groups.add(Group.objects.get(pk=UserGroup.SELAILIJA))
    preparer = User.objects.get(pk=preparer.pk)
    assert not preparer.has_perm("forms.add_answer")
    plot_search_target.plot_search.preparers.add(preparer)

    client = APIClient()
    client.force_authenticate(preparer)
    response = client.post(
        reverse("v1:answer-list"),
        _payload(basic_form, plot_search_target),
        format="json",
    )
    assert response.status_code == 403, response.content
    assert not Answer.objects.exists()


def test_staff_answer_rejects_foreign_attachment_and_area_search(
    admin_client,
    admin_user,
    plot_search_target,
    basic_form,
    attachment_factory,
    area_search_factory,
    user_factory,
):
    other = user_factory(username="pemohon_lain")
    foreign_attachment = _attachment(attachment_factory, other, basic_form)
    foreign_area = area_search_factory(user=other, description_area="Area lain")

    for payload in (
        _payload(basic_form, plot_search_target, attachments=[foreign_attachment.id]),
        _payload(basic_form, plot_search_target, [foreign_attachment.id]),
        _payload(basic_form, plot_search_target, area_search=foreign_area.id),
    ):
        response = _post(admin_client, payload)
        assert response.status_code == 400, response.content
    foreign_attachment.refresh_from_db()
    assert foreign_attachment.answer_id is None
    assert foreign_attachment.path is None
    assert AreaSearch.objects.get(pk=foreign_area.pk).answer_id is None
    assert not Answer.objects.exists()

    own_area = area_search_factory(user=admin_user, description_area="Area sendiri")
    response = _post(
        admin_client,
        _payload(basic_form, plot_search_target, area_search=own_area.id),
    )
    assert response.status_code == 201, response.content
    assert AreaSearch.objects.get(pk=own_area.pk).answer_id == response.json()["id"]

    own_attachment = _attachment(attachment_factory, admin_user, basic_form)
    response = _post(
        admin_client,
        _payload(
            basic_form,
            plot_search_target,
            [own_attachment.id],
            attachments=[own_attachment.id],
        ),
    )
    assert response.status_code == 201, response.content
    answer_id = response.json()["id"]
    own_attachment.refresh_from_db()
    assert own_attachment.answer_id == answer_id

    # Mengubah jawaban: lampiran miliknya tetap sah, lampiran jawaban lain tidak.
    response = admin_client.put(
        reverse("v1:answer-detail", kwargs={"pk": answer_id}),
        data=_payload(basic_form, plot_search_target, [own_attachment.id]),
        content_type="application/json",
    )
    assert response.status_code == 200, response.content

    elsewhere = _attachment(attachment_factory, other, basic_form)
    earlier = Answer.objects.create(form=basic_form, user=other)
    elsewhere.answer = earlier
    elsewhere.save()
    response = admin_client.put(
        reverse("v1:answer-detail", kwargs={"pk": answer_id}),
        data=_payload(basic_form, plot_search_target, [elsewhere.id]),
        content_type="application/json",
    )
    assert response.status_code == 400, response.content
    elsewhere.refresh_from_db()
    assert elsewhere.path is None
    assert elsewhere.answer_id == earlier.id
