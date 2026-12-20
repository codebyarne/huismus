# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A project per invoice, quote and credit note line (#550, SPEC.md M53
part 2; product-owner agent 2026-12-20): the field in the editor only once
there is a project, kept by every way of saving that doesn't send it,
carried along by a quote that becomes an invoice and by a credit note (also
an archived one), by a copy and the next recurring invoice only when
active. An issued line's project never changes; Toch bewerken is the way."""

from datetime import date

import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, connection
from django.urls import reverse

from huismus.contacts.models import Contact
from huismus.documents.drafts import copy_document, create_credit_note
from huismus.documents.issuing import issue
from huismus.documents.models import Document, DocumentLine, ImmutableDocumentError
from huismus.documents.quoting import convert_to_invoice
from huismus.documents.reopening import reopen, undo_reopen
from huismus.expenses.models import Project

from .test_pdf import _configure_settings

pytestmark = pytest.mark.django_db


@pytest.fixture
def logged_in(client):
    client.force_login(get_user_model().objects.create_user(username="f", password="s3cret-pass"))
    return client


def _draft(kind="invoice", project=None, **fields):
    _configure_settings()
    contact = Contact.objects.create(company_name="Klant BV")
    document = Document.objects.create(
        kind=kind, status="draft", contact=contact, issue_date=date(2026, 3, 1), **fields
    )
    DocumentLine.objects.create(
        document=document, description="Coaching", unit_price_cents=7500, project=project
    )
    return document


def _form(document, **line):
    data = {
        "contact": document.contact.pk,
        "attention_contact": document.contact.pk,
        "language": "nl",
        "currency": "EUR",
        "lines-TOTAL_FORMS": "1",
        "lines-INITIAL_FORMS": "1",
        "lines-MIN_NUM_FORMS": "0",
        "lines-MAX_NUM_FORMS": "1000",
        "lines-0-id": str(document.lines.get().pk),
        "lines-0-description": "Coaching",
        "lines-0-quantity": "1",
        "lines-0-unit_price_cents": "75,00",
        "lines-0-tax_rate_bp": "0",
    }
    data.update({f"lines-0-{name}": value for name, value in line.items()})
    return data


def test_without_a_project_the_editor_has_no_field(logged_in):
    draft = _draft()

    page = logged_in.get(reverse("documents:edit", args=[draft.pk])).content.decode()

    assert "line-project" not in page


def test_the_editor_saves_and_clears_the_project_of_a_line(logged_in):
    coaching = Project.at_the_bottom("Coaching")
    draft = _draft()
    url = reverse("documents:edit", args=[draft.pk])
    assert 'class="line-project"' in logged_in.get(url).content.decode()

    logged_in.post(url, _form(draft, project=str(coaching.pk)))
    assert draft.lines.get().project == coaching

    logged_in.post(url, _form(draft, project=""))
    assert draft.lines.get().project is None


def test_saving_without_the_field_keeps_the_project(logged_in):
    """A page from before #550, or a form that doesn't send it."""
    coaching = Project.at_the_bottom("Coaching")
    draft = _draft(project=coaching)

    logged_in.post(reverse("documents:edit", args=[draft.pk]), _form(draft, description="Nieuw"))

    line = draft.lines.get()
    assert (line.description, line.project) == ("Nieuw", coaching)


def test_an_archived_project_stays_on_its_line_but_is_not_offered_for_another(logged_in):
    old = Project.objects.create(name="Najaar 2025", archived=True)
    Project.at_the_bottom("Coaching")
    draft = _draft(project=old)

    page = logged_in.get(reverse("documents:edit", args=[draft.pk])).content.decode()

    assert page.count("Najaar 2025 (gearchiveerd)") == 1  # its own line, not the blank one
    logged_in.post(reverse("documents:edit", args=[draft.pk]), _form(draft, project=str(old.pk)))
    assert draft.lines.get().project == old


def test_a_project_alone_is_no_new_line(logged_in):
    coaching = Project.at_the_bottom("Coaching")
    draft = _draft()
    data = _form(draft) | {
        "lines-TOTAL_FORMS": "2",
        "lines-1-tax_rate_bp": "0",
        "lines-1-project": str(coaching.pk),
    }

    logged_in.post(reverse("documents:edit", args=[draft.pk]), data)

    assert draft.lines.count() == 1


def test_a_quote_that_becomes_an_invoice_takes_the_project_along_also_archived():
    old = Project.objects.create(name="Najaar 2025", archived=True)
    quote = _draft("quote", project=old)

    invoice = convert_to_invoice(quote)

    assert invoice.lines.get().project == old


def test_a_credit_note_takes_the_project_of_the_invoice_lines():
    old = Project.objects.create(name="Najaar 2025", archived=True)
    invoice = issue(_draft(project=old))

    credit_note = create_credit_note(Document.objects.with_payment_totals().get(pk=invoice.pk))

    assert credit_note.lines.get().project == old


@pytest.mark.parametrize("archived", [False, True])
def test_a_copy_takes_an_active_project_along_not_an_archived_one(archived):
    project = Project.objects.create(name="Coaching", archived=archived)
    invoice = issue(_draft(project=project))

    copy = copy_document(invoice)

    assert copy.lines.get().project == (None if archived else project)


def test_an_issued_line_keeps_its_project_in_the_model_and_the_database():
    coaching = Project.at_the_bottom("Coaching")
    line = issue(_draft()).lines.get()

    line.project = coaching
    with pytest.raises(ImmutableDocumentError):
        line.save()
    with pytest.raises(IntegrityError, match="immutable"), connection.cursor() as cursor:
        cursor.execute(
            "UPDATE documents_documentline SET project_id = %s WHERE id = %s",
            [coaching.pk, line.pk],
        )


def test_undoing_toch_bewerken_puts_the_project_back():
    _configure_settings()
    coaching = Project.at_the_bottom("Coaching")
    invoice = issue(_draft(project=coaching))
    reopen(invoice)
    invoice.lines.update(project=None)

    undo_reopen(invoice)

    assert invoice.lines.get().project == coaching


def test_undoing_toch_bewerken_after_the_project_was_deleted_leaves_the_line_without():
    _configure_settings()
    gone = Project.at_the_bottom("Weg")
    invoice = issue(_draft(project=gone))
    reopen(invoice)
    invoice.lines.update(project=None)
    gone.delete()

    undo_reopen(invoice)

    assert invoice.lines.get().project is None


def test_a_project_on_an_invoice_line_cannot_be_deleted(logged_in):
    coaching = Project.at_the_bottom("Coaching")
    issue(_draft(project=coaching))

    page = logged_in.get(reverse("expenses:project_list")).content.decode()
    assert "Coaching verwijderen: niet mogelijk, het is in gebruik" in page

    response = logged_in.post(reverse("expenses:project_delete", args=[coaching.pk]), follow=True)
    assert Project.objects.filter(pk=coaching.pk).exists()
    assert "Het staat bij een uitgave, factuur of offerte." in response.content.decode()


def test_renaming_or_archiving_a_project_changes_no_document(logged_in):
    coaching = Project.at_the_bottom("Coaching")
    invoice = issue(_draft(project=coaching))
    before = Document.objects.values().get(pk=invoice.pk)

    coaching.name = "Coaching 1-op-1"
    coaching.archived = True
    coaching.save()

    assert Document.objects.values().get(pk=invoice.pk) == before
    assert invoice.lines.get().project_id == coaching.pk


def test_the_pdf_does_not_show_the_project():
    from huismus.documents.pdf import render_pdf

    from .test_pdf import _pdf_text

    invoice = issue(_draft(project=Project.at_the_bottom("Geheime werkvorm")))

    assert "Geheime werkvorm" not in _pdf_text(render_pdf(invoice))
