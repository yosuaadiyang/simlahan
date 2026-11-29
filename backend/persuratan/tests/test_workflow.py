"""Alur surat: pratinjau wajib, pemeriksa berurutan, revisi, tanda tangan, terbit."""

import hashlib

import pytest
from django.core.exceptions import ValidationError

from dokumen.models import SavedSignature
from persuratan import enums, render, services
from persuratan.models import Letter, LetterRevision

from .conftest import decide, send

S = enums.Status
D = enums.Decision
STEP = enums.StepStatus
MODE = enums.ResubmitMode


def approve_all(letter, people, *names):
    for name in names:
        decide(letter, people[name], D.APPROVE)
    return letter


def test_submit_requires_fresh_preview(make_letter, people):
    letter = make_letter()
    with pytest.raises(ValidationError, match="Preview"):
        services.submit(letter, people["creator"])
    services.record_preview(letter, people["creator"])
    letter.subject = "Hal yang diubah setelah pratinjau"
    letter.save()
    with pytest.raises(ValidationError, match="Preview"):
        services.submit(letter, people["creator"])
    send(letter, people["creator"])
    assert letter.status == S.REVIEW
    assert letter.current_step().user == people["reviewer1"]
    assert letter.activities.filter(action=enums.Action.SUBMITTED).exists()


def test_editor_whitespace_does_not_invalidate_preview(make_letter, people):
    letter = make_letter()
    services.record_preview(letter, people["creator"])
    letter.body = "<p>Isi surat uji.</p>\n"
    letter.save()
    services.submit(letter, people["creator"])


def test_missing_fields_block_submit(make_letter, people):
    letter = make_letter(subject="", body="", signer1=None)
    services.set_chain(letter, [])
    services.record_preview(letter, people["creator"])
    with pytest.raises(ValidationError) as error:
        services.submit(letter, people["creator"])
    text = " ".join(error.value.messages)
    for label in ("Judul/Hal", "Isi Surat", "Penanda Tangan"):
        assert label in text


def test_only_current_step_can_decide(make_letter, people):
    letter = send(make_letter(), people["creator"])
    for name in ("reviewer2", "signer", "creator", "other"):
        with pytest.raises(ValidationError):
            services.decide(letter, people[name], D.APPROVE)
    with pytest.raises(ValidationError, match="catatan"):
        services.decide(letter, people["reviewer1"], D.REVISE, "")


def test_full_flow_to_publish(make_letter, people, kop):
    letter = send(make_letter(), people["creator"])
    approve_all(letter, people, "reviewer1", "reviewer2")
    assert letter.status == S.SIGNATURE
    decide(letter, people["signer"], D.APPROVE)
    assert letter.status == S.CONTROL
    step = letter.steps.get(kind=enums.StepKind.SIGNER1)
    assert step.signature_image.startswith("data:image/png;base64,")
    assert step.signer_position == "Jabatan direktur"

    with pytest.raises(ValidationError, match="Document Control"):
        services.publish(letter, people["creator"])
    services.publish(letter, people["dc"], letterhead=kop)
    letter.refresh_from_db()
    assert letter.status == S.PUBLISHED
    month = enums_roman(letter.letter_date.month)
    assert letter.letter_number == f"001/A.1.1/MEG/{month}/{letter.letter_date.year}"
    data = letter.final_file.read()
    assert data.startswith(b"%PDF")
    assert hashlib.sha256(data).hexdigest() == letter.final_sha256
    assert not letter.is_editable


def enums_roman(month):
    from persuratan.models import roman_month

    return roman_month(month)


def test_signer_needs_saved_signature(make_letter, people):
    SavedSignature.objects.filter(user=people["signer"]).delete()
    letter = send(make_letter(reviewers=("reviewer1",)), people["creator"])
    decide(letter, people["reviewer1"], D.APPROVE)
    with pytest.raises(ValidationError, match="tanda tangan"):
        services.decide(letter, people["signer"], D.APPROVE)


def test_second_signer_signs_last(make_letter, people, make_person):
    second = make_person("komisaris", approve=True, signature=True)
    letter = send(
        make_letter(reviewers=("reviewer1",), signer2=second), people["creator"]
    )
    decide(letter, people["reviewer1"], D.APPROVE)
    decide(letter, people["signer"], D.APPROVE)
    assert letter.status == S.SIGNATURE
    assert letter.current_step().user == second
    decide(letter, second, D.APPROVE)
    assert letter.status == S.CONTROL


def test_chain_validation(make_letter, people):
    letter = make_letter(reviewers=())
    with pytest.raises(ValidationError, match="tahap akhir"):
        services.set_chain(letter, [people["signer"].pk])
    with pytest.raises(ValidationError, match="bukan pejabat"):
        services.set_chain(letter, [people["other"].pk])
    with pytest.raises(ValidationError, match="sudah ada"):
        services.set_chain(letter, [people["reviewer1"].pk] * 2)


def test_revision_continue_keeps_earlier_approvals(make_letter, people):
    letter = send(make_letter(), people["creator"])
    decide(letter, people["reviewer1"], D.APPROVE, "ok")
    decide(letter, people["reviewer2"], D.REVISE, "Perbaiki paragraf dua.")
    assert letter.status == S.REVISION
    revision = letter.revisions.get()
    assert revision.requester_name and revision.note == "Perbaiki paragraf dua."
    assert letter.is_editable

    letter.body = "<p>Isi surat yang diperbaiki.</p>"
    letter.save()
    send(letter, people["creator"], mode=MODE.CONTINUE)
    assert letter.current_step().user == people["reviewer2"]
    first = letter.steps.get(user=people["reviewer1"])
    assert first.status == STEP.APPROVED and first.note == "ok"
    revision.refresh_from_db()
    assert revision.mode == MODE.CONTINUE and revision.resubmitted_at

    decide(letter, people["reviewer2"], D.APPROVE)
    revision.refresh_from_db()
    assert revision.result == enums.RevisionResult.ACCEPTED
    assert revision.result_by


def test_revision_restart_resets_all(make_letter, people):
    letter = send(make_letter(), people["creator"])
    decide(letter, people["reviewer1"], D.APPROVE)
    decide(letter, people["reviewer2"], D.REVISE, "Ganti hal.")
    send(letter, people["creator"], mode=MODE.RESTART)
    assert letter.current_step().user == people["reviewer1"]
    assert not letter.steps.filter(status=STEP.APPROVED).exists()


def test_changed_chain_forces_restart(make_letter, people, make_person):
    extra = make_person("periksa3", approve=True)
    letter = send(make_letter(), people["creator"])
    decide(letter, people["reviewer1"], D.APPROVE)
    decide(letter, people["reviewer2"], D.REVISE, "Tambah pemeriksa.")
    services.set_chain(letter, [extra.pk, people["reviewer2"].pk])
    services.record_preview(letter, people["creator"])
    used = services.submit(letter, people["creator"], mode=MODE.CONTINUE)
    letter.refresh_from_db()
    assert used == MODE.RESTART
    assert letter.current_step().user == extra


def test_rejection_ends_flow(make_letter, people):
    letter = send(make_letter(), people["creator"])
    decide(letter, people["reviewer1"], D.REJECT, "Tidak perlu.")
    assert letter.status == S.REJECTED
    assert not letter.is_editable
    with pytest.raises(ValidationError):
        services.submit(letter, people["creator"])


def test_signer_revision_resubmit_requires_new_signature(make_letter, people):
    letter = send(make_letter(reviewers=("reviewer1",)), people["creator"])
    decide(letter, people["reviewer1"], D.APPROVE)
    decide(letter, people["signer"], D.REVISE, "Tanggal salah.")
    send(letter, people["creator"], mode=MODE.CONTINUE)
    assert letter.status == S.SIGNATURE
    signer_step = letter.steps.get(kind=enums.StepKind.SIGNER1)
    assert signer_step.status == STEP.WAITING and not signer_step.signature_image


def test_control_return_and_publish_after_resign(make_letter, people, kop):
    letter = send(make_letter(reviewers=("reviewer1",)), people["creator"])
    approve_all(letter, people, "reviewer1", "signer")
    with pytest.raises(ValidationError):
        services.control_return(letter, people["dc"], "")
    services.control_return(letter, people["dc"], "Lampiran kurang.")
    letter.refresh_from_db()
    assert letter.status == S.REVISION
    revision = letter.revisions.get()
    assert revision.from_control
    send(letter, people["creator"], mode=MODE.CONTINUE)
    assert letter.status == S.SIGNATURE
    decide(letter, people["signer"], D.APPROVE)
    services.publish(letter, people["dc"], letterhead=kop)
    revision.refresh_from_db()
    assert revision.result == enums.RevisionResult.ACCEPTED


def test_numbers_are_sequential_and_unique(make_letter, people, kop):
    numbers = []
    for _index in range(2):
        letter = send(make_letter(reviewers=("reviewer1",)), people["creator"])
        approve_all(letter, people, "reviewer1", "signer")
        services.publish(letter, people["dc"], letterhead=kop)
        letter.refresh_from_db()
        numbers.append(letter.letter_number)
    assert numbers[0].startswith("001/") and numbers[1].startswith("002/")

    letter = send(make_letter(reviewers=("reviewer1",)), people["creator"])
    approve_all(letter, people, "reviewer1", "signer")
    with pytest.raises(ValidationError, match="sudah dipakai"):
        services.publish(letter, people["dc"], number=numbers[0], letterhead=kop)
    services.publish(letter, people["dc"], number="MANUAL/01", letterhead=kop)
    assert Letter.objects.get(pk=letter.pk).letter_number == "MANUAL/01"


def test_control_body_edit_is_sanitized_and_logged(make_letter, people, kop):
    letter = send(make_letter(reviewers=("reviewer1",)), people["creator"])
    approve_all(letter, people, "reviewer1", "signer")
    services.publish(
        letter,
        people["dc"],
        letterhead=kop,
        body='<p>Isi akhir.</p><script>alert(1)</script><p onclick="x()">B</p>',
    )
    letter.refresh_from_db()
    assert "<script" not in letter.body and "onclick" not in letter.body
    assert letter.activities.filter(action=enums.Action.UPDATED).exists()


def test_merge_fields_and_pdf(make_letter, people):
    letter = make_letter(body="<p>Kepada {{ surat.kepada }} dari {{ kop.nama }}.</p>")
    html = render.body_html(letter)
    assert "Kepada Kepala Kantor Uji dari PT Maju Eka Guna." in html
    data = render.letter_pdf(letter, final=False)
    assert data.startswith(b"%PDF")


def test_revision_history_numbering(make_letter, people):
    letter = send(make_letter(reviewers=("reviewer1",)), people["creator"])
    for round_ in range(2):
        decide(letter, people["reviewer1"], D.REVISE, f"Revisi {round_}")
        send(letter, people["creator"], mode=MODE.CONTINUE)
    assert list(
        LetterRevision.objects.filter(letter=letter).values_list("sequence", flat=True)
    ) == [1, 2]
