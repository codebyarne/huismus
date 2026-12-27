# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Adding on the road, part c (issue #74, step 5c): a viewer issues an
invoice or sends a quote in its own series ("B-2026-003"), with the PDF
the customer gets; the main device takes it in exactly as it was
(docs/plannen/74-synchroniseren.md, "Stap 5", 5c; product-owner agent
2026-12-03). A mail sent on a viewer comes along as an item too."""

import uuid
from datetime import date

import pytest
from django.urls import reverse

from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.devices import drafts, intake, items, outbox, road_documents
from huismus.devices.models import RoadItem
from huismus.documents.models import (
    Document,
    DocumentLine,
    DocumentVatRow,
    EmailLog,
    NumberSequence,
)
from huismus.reports.periods import Period
from huismus.reports.vat_return import compute_vat_return as vat_return
from tests.devices.test_onderweg import key, on_viewer  # noqa: F401 (fixtures)

pytestmark = pytest.mark.django_db

PDF = b"%PDF-1.7\n% factuur van onderweg\n"
YEAR = 2026


def _settings(*, kor=False):
    settings = Settings.load()
    settings.business_name = "Studio Mus"
    settings.address_line1 = "Hoofdstraat 1"
    settings.postal_code = "1234 AB"
    settings.city = "Utrecht"
    settings.kvk_number = "12345678"
    settings.iban = "NL91ABNA0417164300"
    settings.email = "info@example.invalid"
    settings.invoice_number_format = "{year}-{seq:03d}"
    settings.quote_number_format = "OFF-{year}-{seq:03d}"
    settings.number_reset_yearly = True
    settings.kor_enabled = kor
    if kor:
        settings.kor_text = "Vrijgesteld van btw (KOR)."
    settings.save()
    return settings


def _draft(kind="invoice", *, contact=None, rate_bp=2100, on_the_road=True):
    document = Document.objects.create(
        kind=kind,
        status="draft",
        issue_date=date(YEAR, 12, 1),
        contact=contact or Contact.objects.create(company_name="Café De Zwaluw"),
        onderweg_id=uuid.uuid4() if on_the_road else None,
    )
    DocumentLine.objects.create(
        document=document,
        description="Fotografie interieur",
        quantity="4",
        unit="uur",
        unit_price_cents=10000,
        tax_rate_bp=rate_bp,
    )
    return document


# -- On the viewer --------------------------------------------------------------------


def test_a_viewer_issues_in_its_own_series_and_keeps_the_item(on_viewer):  # noqa: F811
    _settings()
    document = _draft()

    road_documents.issue_on_the_road(document, pdf=lambda d: PDF)

    document.refresh_from_db()
    assert (document.status, document.number) == ("issued", f"B-{YEAR}-001")
    assert document.total_cents == 48400
    [entry] = outbox.entries()
    item = outbox.load(entry)
    assert (item["kind"], item["id"]) == (items.INVOICE, str(document.onderweg_id))
    body = items.body(item)
    assert (body["number"], body["total_cents"], body["status"]) == (
        f"B-{YEAR}-001",
        48400,
        "issued",
    )
    assert body["sequence"] == {"kind": "invoice", "year": YEAR, "value": 1}
    assert items.files_of(item) == [(f"B-{YEAR}-001.pdf", PDF)]
    # The PDF the customer gets is the document's own, on the viewer too.
    assert document.primary_original_pdf().file.read() == PDF


def test_a_viewer_issues_nothing_outside_the_road(on_viewer):  # noqa: F811
    """Not through issue() alone (a command, the AI connection), and not a
    draft of the main device."""
    from huismus.documents.issuing import IssueError, issue

    _settings()
    with pytest.raises(IssueError):
        issue(_draft())
    with pytest.raises(road_documents.RoadError):
        road_documents.issue_on_the_road(_draft(on_the_road=False), pdf=lambda d: PDF)
    assert not Document.objects.exclude(number="").exists()


def test_a_number_is_never_given_twice_also_when_the_copy_lags_behind(on_viewer):  # noqa: F811
    """B-001 is issued; a copy without it comes in (the main device hasn't
    taken it in yet): the next is B-002, not B-001 again (hard rule 3)."""
    _settings()
    road_documents.issue_on_the_road(_draft(), pdf=lambda d: PDF)
    # What a copy from before looks like: the series' counter back at 0.
    NumberSequence.objects.filter(series="B").update(last_value=0)

    outbox.raise_sequences()
    second = _draft()
    road_documents.issue_on_the_road(second, pdf=lambda d: PDF)

    assert second.number == f"B-{YEAR}-002"


def test_a_quote_is_sent_in_the_series_of_the_viewer(on_viewer):  # noqa: F811
    _settings()
    document = _draft("quote")

    road_documents.send_on_the_road(document, pdf=lambda d: PDF)

    document.refresh_from_db()
    assert (document.status, document.number) == ("sent", f"B-OFF-{YEAR}-001")
    item = outbox.load(outbox.entries()[0])
    assert item["kind"] == items.QUOTE
    assert items.body(item)["sequence"] == {"kind": "quote", "year": YEAR, "value": 1}


def test_a_customer_of_the_road_has_no_number_yet_so_customer_numbers_wait(on_viewer):  # noqa: F811
    settings = _settings()
    settings.invoice_number_format = "{customer}{seq:04d}"
    settings.save()
    road_customer = Contact.objects.create(company_name="Nieuw", onderweg_id=uuid.uuid4())
    numberless = Contact.objects.create(company_name="Uit een import")

    assert road_documents.why_not(_draft(contact=road_customer)) == (
        road_documents.CUSTOMER_OF_THE_ROAD
    )
    assert road_documents.why_not(_draft(contact=numberless)) == road_documents.NO_CUSTOMER_NUMBER
    with pytest.raises(road_documents.RoadError):
        road_documents.issue_on_the_road(_draft(contact=road_customer), pdf=lambda d: PDF)
    assert road_customer.customer_number == "" and not Document.objects.exclude(number="").exists()
    numbered = Contact.objects.create(company_name="Met nummer", customer_number="58")
    assert road_documents.why_not(_draft(contact=numbered)) is None


# -- Taken in on the main device -----------------------------------------------------


@pytest.fixture
def main(data_dir):
    """The main device (no letter in its numbers), with its own customer."""
    _settings()
    return Contact.objects.create(company_name="Café De Zwaluw", customer_number="7")


def _road_invoice(main, kind="invoice", **body):
    """An invoice item as a viewer B made it, for the main device's customer."""
    item = {
        "format": items.FORMAT,
        "id": str(uuid.uuid4()),
        "kind": kind,
        "letter": "B",
        "seq": body.pop("seq", 1),
        "made_at": "2026-12-01T14:05:00+00:00",
        "migrations": items._migrations(),
        "files": [{"name": f"B-{YEAR}-003.pdf", "data": "JVBERi0xLjcKJSBmYWN0dXVyCg=="}],
    }
    fields = {
        "number": f"B-{YEAR}-003",
        "status": "issued" if kind == "invoice" else "sent",
        "issue_date": f"{YEAR}-12-01",
        "due_date": f"{YEAR}-12-31" if kind == "invoice" else None,
        "delivery_date": None,
        "expiry_date": None if kind == "invoice" else f"{YEAR}-12-31",
        "customer": {"id": main.pk, "name": "Café De Zwaluw"},
        "attention": "",
        "reference": "",
        "payment_link": "",
        "contact_snapshot": {"display_name": "Café De Zwaluw", "city": "Utrecht"},
        "business_snapshot": {"business_name": "Studio Mus"},
        "kor_text_snapshot": "",
        "reverse_charge_text_snapshot": "",
        "language": "nl",
        "currency": "EUR",
        "intro_text": "",
        "footer_text": "",
        "notes": "",
        "prices_include_vat": False,
        "subtotal_cents": 40000,
        "tax_cents": 8400,
        "total_cents": 48400,
        "sequence": {"kind": "invoice" if kind == "invoice" else "quote", "year": YEAR, "value": 3},
        "lines": [
            {
                "position": 0,
                "description": "Fotografie interieur",
                "quantity": "4.000",
                "unit": "uur",
                "unit_price_cents": 10000,
                "tax_rate_bp": 2100,
                "reverse_charge": False,
                "line_total_cents": 40000,
            }
        ],
    }
    fields.update(body)
    item[kind] = fields
    return item


def test_an_invoice_of_the_road_is_taken_in_exactly_as_it_was(main):
    item = _road_invoice(main)

    row = intake.take_in(item)

    document = Document.objects.get(onderweg_id=item["id"])
    assert row.state == RoadItem.TAKEN and row.document == document
    assert (document.kind, document.status, document.number) == (
        "invoice",
        "issued",
        f"B-{YEAR}-003",
    )
    assert (document.contact, document.issue_date, document.due_date) == (
        main,
        date(YEAR, 12, 1),
        date(YEAR, 12, 31),
    )
    assert document.contact_snapshot == {"display_name": "Café De Zwaluw", "city": "Utrecht"}
    assert document.business_snapshot == {"business_name": "Studio Mus"}
    assert (document.subtotal_cents, document.tax_cents, document.total_cents) == (
        40000,
        8400,
        48400,
    )
    [line] = document.lines.all()
    assert (line.description, line.line_total_cents, line.tax_rate_bp) == (
        "Fotografie interieur",
        40000,
        2100,
    )
    assert list(
        DocumentVatRow.objects.filter(document=document).values_list("rate_bp", "tax_cents")
    ) == [(2100, 8400)]
    # The PDF the customer got is the document's PDF here (Pdf, Mailen).
    assert document.primary_original_pdf().file.read() == b"%PDF-1.7\n% factuur\n"
    # The series of B is at least where the viewer was: never B-003 again.
    assert NumberSequence.objects.get(series="B", kind="invoice", year=YEAR).last_value == 3
    assert intake.take_in(item) is None  # once


def test_once_also_when_only_the_document_is_left(main):
    item = _road_invoice(main)
    intake.take_in(item)
    RoadItem.objects.all().delete()

    assert intake.take_in(item) is None
    assert Document.objects.filter(onderweg_id=item["id"]).count() == 1


@pytest.mark.parametrize("kor_here", [False, True])
def test_without_the_kor_its_vat_is_in_the_vat_return_whatever_the_kor_here_is_now(main, kor_here):
    """The snapshot counts (product-owner agent 2026-12-03): issued without
    the KOR, its VAT is on the main device's return, also once the KOR is on
    here; it is not refused for it."""
    settings = Settings.load()
    settings.kor_enabled = kor_here
    settings.kor_text = "Vrijgesteld van btw (KOR)."
    settings.save()

    row = intake.take_in(_road_invoice(main))

    assert row.state == RoadItem.TAKEN
    if not kor_here:
        report = vat_return(Period.parse(f"{YEAR}-Q4", today=date(YEAR, 12, 2)))
        box = next(box for box in report.boxes if box.code == "1a")
        assert (box.revenue_cents, box.tax_cents) == (40000, 8400)


def test_with_the_kor_on_the_road_the_invoice_has_no_vat_here_either(main):
    item = _road_invoice(
        main,
        kor_text_snapshot="Vrijgesteld van btw (KOR).",
        tax_cents=0,
        total_cents=40000,
        lines=[
            {
                "position": 0,
                "description": "Fotografie interieur",
                "quantity": "4.000",
                "unit": "uur",
                "unit_price_cents": 10000,
                "tax_rate_bp": 0,
                "reverse_charge": False,
                "line_total_cents": 40000,
            }
        ],
    )

    intake.take_in(item)

    document = Document.objects.get(onderweg_id=item["id"])
    assert (document.tax_cents, document.kor_text_snapshot) == (0, "Vrijgesteld van btw (KOR).")


def test_exempt_work_of_the_road_stays_exempt_with_its_text(main):
    # #282, SPEC.md M52: the flag and the text go along, the row too.
    item = _road_invoice(
        main,
        exempt_text_snapshot="Vrijgesteld van btw (voorbeeld).",
        subtotal_cents=48000,
        total_cents=56400,
        lines=[
            *_road_invoice(main)["invoice"]["lines"],
            {
                "position": 1,
                "description": "Therapie",
                "quantity": "1.000",
                "unit": "",
                "unit_price_cents": 8000,
                "tax_rate_bp": 0,
                "reverse_charge": False,
                "vat_exempt": True,
                "line_total_cents": 8000,
            },
        ],
    )

    intake.take_in(item)

    document = Document.objects.get(onderweg_id=item["id"])
    assert document.exempt_text_snapshot == "Vrijgesteld van btw (voorbeeld)."
    assert [line.vat_exempt for line in document.lines.order_by("position")] == [False, True]
    assert list(
        DocumentVatRow.objects.filter(document=document).values_list(
            "rate_bp", "vat_exempt", "revenue_cents"
        )
    ) == [(0, True, 8000), (2100, False, 40000)]


def test_a_sent_quote_of_the_road(main):
    item = _road_invoice(main, "quote", number=f"B-OFF-{YEAR}-001")

    intake.take_in(item)

    document = Document.objects.get(onderweg_id=item["id"])
    assert (document.kind, document.status, document.expiry_date) == (
        "quote",
        "sent",
        date(YEAR, 12, 31),
    )
    assert NumberSequence.objects.get(series="B", kind="quote", year=YEAR).last_value == 3


def test_the_customer_of_the_road_goes_first_and_is_found(main):
    customer = {
        "format": items.FORMAT,
        "id": str(uuid.uuid4()),
        "kind": items.CONTACT,
        "letter": "B",
        "seq": 1,
        "made_at": "2026-12-01T14:00:00+00:00",
        "migrations": items._migrations(),
        items.CONTACT: {"company_name": "Bakkerij Jansen", "country": "NL", "customer_number": ""},
        "files": [],
    }
    invoice = _road_invoice(
        main, seq=2, customer={"item": customer["id"], "name": "Bakkerij Jansen"}
    )

    assert intake.take_in(invoice) is None  # his item isn't read yet: the next round
    intake.take_in(customer)
    intake.take_in(invoice)

    assert Document.objects.get(onderweg_id=invoice["id"]).contact == Contact.objects.get(
        onderweg_id=customer["id"]
    )


def test_an_invoice_whose_customer_waits_follows_him(main):
    customer = {
        "format": items.FORMAT,
        "id": str(uuid.uuid4()),
        "kind": items.CONTACT,
        "letter": "B",
        "seq": 1,
        "made_at": "2026-12-01T14:00:00+00:00",
        "migrations": items._migrations(),
        # No name: the form refuses it, so the customer waits.
        items.CONTACT: {"company_name": "", "country": "NL", "customer_number": ""},
        "files": [],
    }
    invoice = _road_invoice(main, seq=2, customer={"item": customer["id"], "name": "Bakkerij"})
    assert intake.take_in(customer).state == RoadItem.WAITING

    row = intake.take_in(invoice)

    assert (row.state, row.reason) == (RoadItem.WAITING, intake.CUSTOMER_WAITING)
    assert not intake.may_take_over(row)
    # The customer is taken over by hand: the invoice follows by itself.
    waiting = RoadItem.objects.get(item_id=customer["id"])
    contact = Contact.objects.create(company_name="Bakkerij", onderweg_id=customer["id"])
    intake.take_over(waiting, contact)
    intake.retry_waiting()
    assert Document.objects.get(onderweg_id=invoice["id"]).contact == contact


def test_a_number_already_here_waits_and_is_never_changed(main):
    taken = Document.objects.create(kind="invoice", status="draft", number=f"B-{YEAR}-003")
    item = _road_invoice(main)

    row = intake.take_in(item)

    assert (row.state, row.reason) == (RoadItem.WAITING, road_documents.NUMBER_TAKEN)
    assert not intake.may_take_over(row)
    assert intake.reason_sentence(row).startswith(f"Nummer B-{YEAR}-003 staat hier al")
    assert "Feedback" in intake.reason_sentence(row)
    assert Document.objects.filter(number=f"B-{YEAR}-003").get() == taken


def test_amounts_that_dont_match_the_lines_wait(main):
    row = intake.take_in(_road_invoice(main, total_cents=48401))

    assert (row.state, row.reason) == (RoadItem.WAITING, road_documents.AMOUNTS)
    assert intake.reason_sentence(row).startswith("De bedragen kloppen niet met de regels.")
    assert not Document.objects.filter(number=f"B-{YEAR}-003").exists()


def test_an_invoice_of_a_newer_huismus_waits_for_bijwerken(main, monkeypatch):
    item = _road_invoice(main)
    item["migrations"] = {"documents": "9999_later"}

    row = intake.take_in(item)

    assert row.reason == intake.NEWER
    assert row.file  # its PDF stays with it


# -- A mail of the road --------------------------------------------------------------


def _mail_item(document_ref, seq=2, **fields):
    body = {
        "to": "info@dezwaluw.example",
        "bcc": "",
        "subject": f"Factuur B-{YEAR}-003",
        "body": "Hierbij.",
        "attachment_name": f"B-{YEAR}-003.pdf",
        "attachment_sha256": "ab" * 32,
        "succeeded": True,
        "error": "",
        "e_invoice_name": "",
        "e_invoice_sha256": "",
        "sent_at": "2026-12-01T15:00:00+00:00",
        "document": document_ref,
    }
    body.update(fields)
    return {
        "format": items.FORMAT,
        "id": str(uuid.uuid4()),
        "kind": items.MAIL,
        "letter": "B",
        "seq": seq,
        "made_at": "2026-12-01T15:00:00+00:00",
        "migrations": items._migrations(),
        items.MAIL: body,
        "files": [],
    }


def test_a_mail_of_the_road_is_logged_on_its_document(main):
    invoice = _road_invoice(main)
    mail = _mail_item({"item": invoice["id"], "name": f"Factuur B-{YEAR}-003"})

    assert intake.take_in(mail) is None  # its document isn't read yet
    intake.take_in(invoice)
    row = intake.take_in(mail)

    log = EmailLog.objects.get(onderweg_id=mail["id"])
    assert row.email == log and log.document.number == f"B-{YEAR}-003"
    assert (log.to, log.succeeded) == ("info@dezwaluw.example", True)


def test_a_mail_of_a_document_of_the_main_device_also_when_it_failed(main):
    document = Document.objects.create(
        kind="quote", status="sent", number="OFF-2026-001", contact=main
    )
    mail = _mail_item(
        {"id": document.pk, "name": "Offerte OFF-2026-001"}, succeeded=False, error="weg"
    )

    intake.take_in(mail)

    log = document.emails.get()
    assert (log.succeeded, log.error) == (False, "weg")


def test_a_mail_of_the_road_says_which_terms_went_along(main):
    # SPEC.md M55; a mail from an app before it names none.
    document = Document.objects.create(
        kind="quote", status="sent", number="OFF-2026-002", contact=main
    )
    ref = {"id": document.pk, "name": "Offerte OFF-2026-002"}
    intake.take_in(_mail_item(ref, terms_name="Voorwaarden.pdf", terms_sha256="cd" * 32))
    intake.take_in(_mail_item(ref, seq=3))

    logs = document.emails.order_by("pk").values_list("terms_name", "terms_sha256")
    assert list(logs) == [("Voorwaarden.pdf", "cd" * 32), ("", "")]


def test_a_mail_whose_document_waits_follows_it(main):
    taken = Document.objects.create(kind="invoice", status="draft", number=f"B-{YEAR}-003")
    invoice = _road_invoice(main)
    mail = _mail_item({"item": invoice["id"], "name": f"Factuur B-{YEAR}-003"})
    intake.take_in(invoice)

    row = intake.take_in(mail)

    assert row.reason == road_documents.DOCUMENT_WAITING and not intake.may_take_over(row)
    # Whatever held the number lets go of it (a draft can be changed).
    Document.objects.filter(pk=taken.pk).update(number="")
    RoadItem.objects.get(item_id=invoice["id"]).delete()
    intake.take_in(invoice)
    intake.retry_waiting()
    assert EmailLog.objects.filter(onderweg_id=mail["id"]).exists()


def test_summaries_for_the_lists(main):
    invoice = _road_invoice(main)

    assert items.summary(invoice) == {
        "number": f"B-{YEAR}-003",
        "name": "Café De Zwaluw",
        "date": f"{YEAR}-12-01",
        "amount_cents": 48400,
    }
    mail = _mail_item({"item": invoice["id"], "name": f"Factuur B-{YEAR}-003"})
    assert items.summary(mail) == {
        "document": f"Factuur B-{YEAR}-003",
        "to": "info@dezwaluw.example",
    }


# -- The whole way: drafts stay, a copy that lags, taken in, back ---------------------


@pytest.fixture
def flushable():
    """A transaction=True test that issues: its documents go before flush."""
    from tests.support import clean_up_issued_documents_for_flush

    yield
    clean_up_issued_documents_for_flush()


@pytest.mark.django_db(transaction=True)
def test_a_draft_stays_and_an_invoice_comes_back_until_the_main_device_has_it(
    flushable, data_dir, tmp_path, with_code, quick_code
):
    import shutil

    from huismus.devices import identity, pairing, sync
    from huismus.devices import state as device_state
    from huismus.devices.store import FOLDER, FolderStore
    from tests.devices.conftest import RECOVERY_CODE
    from tests.support import clean_up_issued_documents_for_flush

    _settings()
    cloud = tmp_path / "Dropbox" / "Apparaten"
    cloud.parent.mkdir()
    store = FolderStore(cloud)
    sync.turn_on(FOLDER, str(cloud))
    sync.main_round()
    pairing.claim(store, pairing.new_code(store, "Huismus thuis").code, RECOVERY_CODE, "iPad")
    sync.main_round()
    main_state = device_state.load()

    identity.become_viewer("B")
    device_state.save(device_state.State(place=FOLDER, folder=str(cloud), installation="ipad"))
    assert sync.viewer_round() is True
    draft = _draft()
    invoice = _draft()
    road_documents.issue_on_the_road(invoice, pdf=lambda d: PDF)
    assert draft.pk >= drafts.OWN_IDS and invoice.pk >= drafts.OWN_IDS
    sync.viewer_round()
    viewer_state = device_state.load()

    real_keep = drafts.keep_drafts

    def main_round(*, without_items=False):
        # One database plays both devices here: the viewer keeps its drafts
        # from its own database, before the main device's takes its place.
        real_keep()
        identity.set_this_device_letter("A")
        device_state.save(main_state)
        # The database as the main device has it: without what B made.
        clean_up_issued_documents_for_flush()
        aside = tmp_path / "opzij"
        if without_items:
            shutil.move(cloud / "B" / "uit", aside)
        try:
            sync.main_round()
        finally:
            if without_items:
                shutil.move(aside, cloud / "B" / "uit")
        identity.become_viewer("B")
        device_state.save(viewer_state)
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(drafts, "keep_drafts", lambda: None)
            assert sync.viewer_round() is True

    # A copy that lags: the invoice is back as it was, the draft too, same ids.
    main_round(without_items=True)
    back = Document.objects.get(onderweg_id=invoice.onderweg_id)
    assert (back.pk, back.number, back.status) == (invoice.pk, f"B-{YEAR}-001", "issued")
    assert back.primary_original_pdf().file.read() == PDF
    assert Document.objects.get(pk=draft.pk).onderweg_id == draft.onderweg_id
    assert Document.objects.get(pk=draft.pk).lines.get().description == "Fotografie interieur"
    assert outbox.states() == {
        str(invoice.onderweg_id): outbox.NOT_ON_MAIN,
        str(draft.onderweg_id): outbox.ONLY_HERE,
    }

    # Taken in: the main device's own document, the draft still here.
    main_round()
    taken = Document.objects.get(onderweg_id=invoice.onderweg_id)
    assert taken.pk != invoice.pk and taken.number == f"B-{YEAR}-001"
    assert outbox.entries() == []
    kept = Document.objects.get(pk=draft.pk)
    road_documents.issue_on_the_road(kept, pdf=lambda d: PDF)
    assert kept.number == f"B-{YEAR}-002"


def test_a_draft_whose_customer_is_gone_stays_without_him(on_viewer):  # noqa: F811
    _settings()
    gone = Contact.objects.create(company_name="Weg")
    archived = Contact.objects.create(company_name="Gearchiveerd", archived=True)
    first, second = _draft(contact=gone), _draft(contact=archived)
    drafts.keep_drafts()
    # The copy: no drafts, and the first customer isn't there.
    Document.objects.filter(pk__in=[first.pk, second.pk]).delete()
    gone.delete()

    outbox.after_copy()

    first, second = Document.objects.get(pk=first.pk), Document.objects.get(pk=second.pk)
    assert first.contact is None and drafts.customer_gone(first)
    assert second.contact == archived and not drafts.customer_gone(second)
    assert drafts.drafts_here() == 2


def test_a_mail_on_the_viewer_is_an_item_and_stays_after_a_copy(on_viewer):  # noqa: F811
    from huismus.documents.mailing import send_document

    _settings()
    invoice = _draft()
    road_documents.issue_on_the_road(invoice, pdf=lambda d: PDF)

    log = road_documents.mail_on_the_road(
        lambda onderweg_id: send_document(
            invoice,
            to=["info@dezwaluw.example"],
            subject="Factuur",
            body="",
            bcc_self=False,
            onderweg_id=onderweg_id,
        ),
    )

    item = outbox.load(outbox.entries()[-1])
    assert (item["kind"], item["id"]) == (items.MAIL, str(log.onderweg_id))
    assert items.body(item)["document"] == {
        "item": str(invoice.onderweg_id),
        "name": f"Factuur B-{YEAR}-001",
    }


# -- Pages on the viewer -------------------------------------------------------------


@pytest.fixture
def quiet(monkeypatch):
    from huismus.devices import sync

    monkeypatch.setattr(sync, "run_in_background", lambda work: None)


def _editor(contact, **fields):
    return {
        "contact": contact.pk,
        "issue_date": f"{YEAR}-12-01",
        "due_date": "",
        "delivery_date": "",
        "language": "nl",
        "currency": "EUR",
        "intro_text": "",
        "footer_text": "",
        "notes": "",
        "lines-TOTAL_FORMS": "1",
        "lines-INITIAL_FORMS": "0",
        "lines-MIN_NUM_FORMS": "0",
        "lines-MAX_NUM_FORMS": "1000",
        "lines-0-description": "Fotografie interieur",
        "lines-0-quantity": "4",
        "lines-0-unit": "uur",
        "lines-0-unit_price_cents": "100,00",
        "lines-0-tax_rate_bp": "2100",
        **fields,
    }


def test_a_viewer_makes_a_draft_only_here_and_issues_it_as_b(client, on_viewer, quiet):  # noqa: F811
    from tests.business.test_views import _login

    _login(client)
    _settings()
    contact = Contact.objects.create(company_name="Café De Zwaluw", customer_number="7")

    response = client.post(reverse("documents:create"), _editor(contact), follow=True)

    draft = Document.objects.get()
    assert draft.onderweg_id and draft.status == "draft"
    page = response.content.decode()
    assert "Alleen op dit apparaat" in page
    assert "Nummer uit de reeks van dit apparaat (B)" in page
    assert f"Uitgeven als B-{YEAR}-001" in page
    listed = client.get(reverse("documents:list")).content.decode()
    assert "Alleen op dit apparaat" in listed

    response = client.post(
        reverse("documents:edit", args=[draft.pk]),
        _editor(contact, actie="uitgeven"),
        follow=True,
    )

    draft.refresh_from_db()
    assert (draft.status, draft.number) == ("issued", f"B-{YEAR}-001")
    page = response.content.decode()
    assert f"Factuur B-{YEAR}-001 is uitgegeven." in page
    assert "Nog niet in je cloud" in page
    assert reverse("documents:mail", args=[draft.pk]) in page


def test_offline_issuing_says_mailing_waits_and_mailen_is_off(client, on_viewer, quiet):  # noqa: F811
    from huismus.devices import state as device_state
    from tests.business.test_views import _login

    _login(client)
    _settings()
    device_state.update(offline=True)
    draft = _draft()

    response = client.post(reverse("documents:issue", args=[draft.pk]), follow=True)

    page = response.content.decode()
    assert "Je mailt hem zodra je internet hebt." in page
    assert reverse("documents:mail", args=[draft.pk]) not in page
    refused = client.post(reverse("documents:mail", args=[draft.pk]), {"to": "a@b.example"})
    assert not EmailLog.objects.exists() and refused.status_code == 200


def test_a_draft_of_the_main_device_stays_read_only(client, on_viewer, quiet):  # noqa: F811
    from tests.business.test_views import _login

    _login(client)
    _settings()
    main_draft = _draft(on_the_road=False)

    page = client.get(reverse("documents:edit", args=[main_draft.pk])).content.decode()
    assert "Wijzigen doe je op je hoofdapparaat" in page
    for name in ("documents:edit", "documents:issue", "documents:delete"):
        assert client.post(reverse(name, args=[main_draft.pk])).status_code == 403
    main_draft.refresh_from_db()
    assert main_draft.status == "draft" and not main_draft.number


def test_a_customer_without_a_number_keeps_uitgeven_off_with_the_reason(client, on_viewer, quiet):  # noqa: F811
    from tests.business.test_views import _login

    _login(client)
    settings = _settings()
    settings.invoice_number_format = "{customer}{seq:04d}"
    settings.save()
    draft = _draft(contact=Contact.objects.create(company_name="Nieuw", onderweg_id=uuid.uuid4()))

    page = client.get(reverse("documents:edit", args=[draft.pk])).content.decode()

    assert "Deze klant krijgt zijn klantnummer op je hoofdapparaat." in page
    assert 'aria-describedby="uitgeven-waarom"' in page


def test_k10_and_k08_say_drafts_stay_behind(client, on_viewer, quiet):  # noqa: F811
    from tests.business.test_views import _login

    _login(client)
    _settings()
    _draft()
    _draft()

    page = client.get(reverse("business:overview")).content.decode()

    assert "2 concepten staan alleen op dit apparaat en gaan niet mee." in page


def test_niet_overgenomen_says_what_an_invoice_and_a_mail_are(client, main):
    from tests.business.test_views import _login

    _login(client)
    taken = Document.objects.create(kind="invoice", status="draft", number=f"B-{YEAR}-003")
    invoice = _road_invoice(main)
    intake.take_in(invoice)
    intake.take_in(_mail_item({"item": invoice["id"], "name": f"Factuur B-{YEAR}-003"}))
    assert taken

    from huismus.devices.models import Device

    Device.objects.create(letter="B", name="iPad")
    page = client.get(reverse("devices:index")).content.decode()

    assert f"Factuur B-{YEAR}-003 · Café De Zwaluw · €\xa0484,00" in page
    assert f"Mail factuur B-{YEAR}-003 aan info@dezwaluw.example" in page
    assert "Meld het met de knop Feedback." in page


def test_a_reopened_document_of_the_main_device_is_not_a_draft_of_this_viewer(
    client,
    on_viewer,  # noqa: F811
    quiet,
):
    """Taken over, then "Toch bewerken" on the main device: in the next copy it
    is a draft with a number and an onderweg_id. Still the main device's."""
    from django.utils import timezone

    from huismus.devices.middleware import own_draft
    from tests.business.test_views import _login

    _login(client)
    _settings()
    reopened = _draft()
    Document.objects.filter(pk=reopened.pk).update(
        number=f"B-{YEAR}-001", reopened_at=timezone.now()
    )
    reopened.refresh_from_db()

    assert not own_draft(reopened.pk)
    assert str(reopened.onderweg_id) not in outbox.states()
    assert drafts.drafts_here() == 0
    with pytest.raises(road_documents.RoadError):
        road_documents.issue_on_the_road(reopened, pdf=lambda d: PDF)
    page = client.get(reverse("documents:edit", args=[reopened.pk])).content.decode()
    assert "Wijzigen doe je op je hoofdapparaat" in page


def test_an_item_that_could_not_be_written_leaves_no_gap(on_viewer, monkeypatch):  # noqa: F811
    _settings()

    def broken(*args, **kwargs):
        raise OSError("schijf vol")

    monkeypatch.setattr(outbox, "write_owner_only", broken)
    with pytest.raises(OSError):
        road_documents.issue_on_the_road(_draft(), pdf=lambda d: PDF)
    monkeypatch.undo()

    outbox.raise_sequences()
    second = _draft()
    road_documents.issue_on_the_road(second, pdf=lambda d: PDF)
    assert second.number == f"B-{YEAR}-001"


def test_a_crash_after_writing_is_settled_before_the_next_number(on_viewer):  # noqa: F811
    """Cut off between writing the item and committing the number: the item
    goes, the number is given again. Cut off after the commit: the item
    stays and counts."""
    _settings()
    first = _draft()
    road_documents.issue_on_the_road(first, pdf=lambda d: PDF)
    # As if the last step after the commit never ran: back to "pending".
    entry = outbox.entries()[0]
    entry["path"].rename(entry["path"].with_suffix(outbox.PENDING))
    (outbox.folder() / outbox.SEQUENCES).unlink()
    # And an item of a number that was never committed.
    ghost = outbox.folder() / f"000099-{uuid.uuid4()}{outbox.PENDING}"
    ghost.write_text(entry["path"].with_suffix(outbox.PENDING).read_text())

    outbox.settle()

    assert [e["id"] for e in outbox.entries()] == [str(first.onderweg_id)]
    assert not ghost.exists()
    NumberSequence.objects.filter(series="B").update(last_value=0)  # a copy that lags
    outbox.raise_sequences()
    second = _draft()
    road_documents.issue_on_the_road(second, pdf=lambda d: PDF)
    assert second.number == f"B-{YEAR}-002"


def test_own_ids_rely_on_autoincrement(data_dir):
    """drafts.lift_ids() writes SQLite's counter: only there for a table
    with AUTOINCREMENT."""
    from django.db import connection

    with connection.cursor() as cursor:
        for table in drafts.OWN_ID_TABLES:
            cursor.execute("SELECT sql FROM sqlite_master WHERE name = %s", [table])
            assert "AUTOINCREMENT" in cursor.fetchone()[0]


def test_a_mail_of_a_draft_is_not_found_on_a_viewer(client, quiet, on_viewer):  # noqa: F811
    from tests.business.test_views import _login

    _login(client)
    _settings()
    assert client.get(reverse("documents:mail", args=[_draft().pk])).status_code == 404


@pytest.mark.django_db(transaction=True)
def test_a_kept_file_brings_an_invoice_a_quote_and_a_mail_once(flushable, on_viewer, key):  # noqa: F811
    """K08b: what couldn't reach the cloud, kept as a file and read in on the
    main device (H15)."""
    from huismus.devices.models import Device
    from huismus.documents.mailing import send_document

    _settings()
    invoice, quote = _draft(), _draft("quote")
    road_documents.issue_on_the_road(invoice, pdf=lambda d: PDF)
    road_documents.send_on_the_road(quote, pdf=lambda d: PDF)
    road_documents.mail_on_the_road(
        lambda onderweg_id: send_document(
            invoice,
            to=["a@b.example"],
            subject="F",
            body="",
            bcc_self=False,
            onderweg_id=onderweg_id,
        )
    )
    data = outbox.bundle(key)

    # The main device, with its own database.
    from huismus.devices import identity
    from tests.support import clean_up_issued_documents_for_flush

    identity.set_this_device_letter("A")
    Device.objects.create(letter="B", name="iPad")
    clean_up_issued_documents_for_flush()

    assert intake.take_in_bundle(key, data, "B") == 3
    assert set(Document.objects.values_list("number", flat=True)) == {
        f"B-{YEAR}-001",
        f"B-OFF-{YEAR}-001",
    }
    assert EmailLog.objects.get().document.number == f"B-{YEAR}-001"
    assert intake.take_in_bundle(key, data, "B") == 0


def test_a_quote_sent_on_the_road_reads_only_without_its_answers(client, on_viewer, quiet):  # noqa: F811
    from tests.business.test_views import _login

    _login(client)
    _settings()
    quote = _draft("quote")
    road_documents.send_on_the_road(quote, pdf=lambda d: PDF)

    page = client.get(reverse("quotes:edit", args=[quote.pk])).content.decode()

    assert "Wijzigen doe je op je hoofdapparaat" in page
    assert reverse("quotes:mail", args=[quote.pk]) in page
    for absent in ("Accepteren", "Afwijzen", "Pas je iets aan, download dan de nieuwe PDF"):
        assert absent not in page


def test_a_kept_draft_keeps_the_project_of_its_lines_after_a_copy(on_viewer):  # noqa: F811
    """#550: a relation isn't in the kept values, so the project goes by
    name; one the copy doesn't have leaves the line without."""
    from huismus.expenses.models import Project

    _settings()
    coaching = Project.at_the_bottom("Coaching")
    weg = Project.at_the_bottom("Weg")
    first, second = _draft(), _draft()
    first.lines.update(project=coaching)
    second.lines.update(project=weg)
    drafts.keep_drafts()
    Document.objects.filter(pk__in=[first.pk, second.pk]).delete()
    weg.delete()

    outbox.after_copy()

    assert Document.objects.get(pk=first.pk).lines.get().project == coaching
    assert Document.objects.get(pk=second.pk).lines.get().project is None


def test_an_invoice_issued_on_the_road_takes_its_projects_along(on_viewer):  # noqa: F811
    """#550: the item names the project of each line; the main device finds
    it by name."""
    from huismus.expenses.models import Project

    _settings()
    coaching = Project.at_the_bottom("Coaching")
    invoice = _draft()
    invoice.lines.update(project=coaching)

    road_documents.issue_on_the_road(invoice, pdf=lambda d: PDF)

    item = next(
        outbox.load(entry)
        for entry in outbox.entries()
        if outbox.load(entry)["kind"] == items.INVOICE
    )
    assert items.body(item)["lines"][0]["project"] == "Coaching"
