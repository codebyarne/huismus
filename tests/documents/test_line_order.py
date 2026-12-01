# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Issue #428: the lines of a draft in another order, by dragging or with
the arrows.

The order travels in the formset's hidden ORDER field (core/sortable.js
sets it after a drag); without JS an arrow is a submit button
(verplaats=<prefix>:omhoog|omlaag) that shows the editor again with the
line moved, unsaved, like "Artikel toevoegen". The totals never depend on
the order (invariant 3), and an issued document can't be changed
(invariant 1)."""

from datetime import date

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from hypothesis import given
from hypothesis import strategies as st

from huismus.contacts.models import Contact
from huismus.documents.models import Document, DocumentLine
from huismus.documents.totals import compute_totals

pytestmark = pytest.mark.django_db


@pytest.fixture
def logged_in(client):
    user = get_user_model().objects.create_user(username="freelancer", password="s3cret-pass")
    client.force_login(user)
    return client


def _draft(kind="invoice", descriptions=("Ontwerp", "Workshop", "Reiskosten")):
    contact = Contact.objects.create(company_name="Studio Noordwind")
    draft = Document.objects.create(kind=kind, status="draft", contact=contact)
    prices = [45000, 19000, 1234]
    for position, (description, cents) in enumerate(zip(descriptions, prices, strict=False)):
        DocumentLine.objects.create(
            document=draft,
            position=position,
            description=description,
            quantity=1,
            unit_price_cents=cents,
            tax_rate_bp=2100 if position == 1 else 900,
        )
    return draft


def _post(draft, order=None, **extra):
    """The editor's form as the browser sends it, with ORDER per line
    (1, 2, 3 as Django numbers them) unless `order` gives other values."""
    lines = list(draft.lines.all())
    data = {
        "contact": draft.contact_id,
        "issue_date": "",
        "due_date": "",
        "delivery_date": "",
        "language": "nl",
        "currency": "EUR",
        "intro_text": "",
        "footer_text": "",
        "notes": "",
        "lines-TOTAL_FORMS": str(len(lines)),
        "lines-INITIAL_FORMS": str(len(lines)),
        "lines-MIN_NUM_FORMS": "0",
        "lines-MAX_NUM_FORMS": "1000",
    }
    for index, line in enumerate(lines):
        data |= {
            f"lines-{index}-id": str(line.pk),
            f"lines-{index}-description": line.description,
            f"lines-{index}-quantity": "1",
            f"lines-{index}-unit": "",
            f"lines-{index}-unit_price_cents": f"{line.unit_price_cents / 100:.2f}",
            f"lines-{index}-tax_rate_bp": str(line.tax_rate_bp),
        }
        if order is None:
            data[f"lines-{index}-ORDER"] = str(index + 1)
        elif order[index] is not None:
            data[f"lines-{index}-ORDER"] = str(order[index])
    return data | extra


def _edit_url(draft):
    name = "quotes:edit" if draft.kind == "quote" else "documents:edit"
    return reverse(name, args=[draft.pk])


def _saved(draft):
    return list(draft.lines.order_by("position").values_list("description", flat=True))


def test_saving_stores_the_lines_in_the_dragged_order(logged_in):
    draft = _draft()

    logged_in.post(_edit_url(draft), _post(draft, order=[2, 3, 1]))

    assert _saved(draft) == ["Reiskosten", "Ontwerp", "Workshop"]
    assert list(draft.lines.order_by("position").values_list("position", flat=True)) == [0, 1, 2]


def test_a_quote_keeps_the_dragged_order_too(logged_in):
    draft = _draft(kind="quote")

    logged_in.post(_edit_url(draft), _post(draft, order=[3, 1, 2]))

    assert _saved(draft) == ["Workshop", "Reiskosten", "Ontwerp"]


def test_the_totals_stay_the_same_in_another_order(logged_in):
    draft = _draft()
    logged_in.post(_edit_url(draft), _post(draft))
    draft.refresh_from_db()
    before = (draft.subtotal_cents, draft.tax_cents, draft.total_cents)

    logged_in.post(_edit_url(draft), _post(draft, order=[3, 2, 1]))
    draft.refresh_from_db()

    assert (draft.subtotal_cents, draft.tax_cents, draft.total_cents) == before
    assert _saved(draft) == ["Reiskosten", "Workshop", "Ontwerp"]


@given(
    st.permutations(
        [
            (45000, 900),
            (19000, 2100),
            (1234, 900),
            (333, 2100),
            (1, 0),
        ]
    )
)
def test_compute_totals_does_not_depend_on_the_order_of_the_lines(lines):
    """Rounding is per rate group, never per running total."""

    def totals(pairs):
        made = [
            DocumentLine(description="x", quantity=3, unit_price_cents=cents, tax_rate_bp=bp)
            for cents, bp in pairs
        ]
        result = compute_totals(made)
        return result.subtotal_cents, result.tax_cents, result.total_cents

    assert totals(lines) == totals(sorted(lines))


def test_lines_without_an_order_keep_the_order_of_the_form(logged_in):
    """Another client (or an old page) sends no ORDER: nothing moves."""
    draft = _draft()

    logged_in.post(_edit_url(draft), _post(draft, order=[None, None, None]))

    assert _saved(draft) == ["Ontwerp", "Workshop", "Reiskosten"]


def test_arrow_without_js_shows_the_line_moved_and_saves_nothing(logged_in):
    draft = _draft()

    response = logged_in.post(_edit_url(draft), _post(draft, verplaats="lines-2:omhoog"))

    assert response.status_code == 200
    html = response.content.decode()
    assert html.index("Ontwerp") < html.index("Reiskosten") < html.index("Workshop")
    assert 'name="lines-2-ORDER" value="2"' in html
    assert 'name="lines-1-ORDER" value="3"' in html
    assert _saved(draft) == ["Ontwerp", "Workshop", "Reiskosten"]


def test_after_an_arrow_saving_keeps_that_order(logged_in):
    draft = _draft()
    logged_in.post(_edit_url(draft), _post(draft, verplaats="lines-0:omlaag"))

    # The page the arrow showed: Workshop (lines-1) first, Ontwerp second.
    logged_in.post(_edit_url(draft), _post(draft, order=[2, 1, 3]))

    assert _saved(draft) == ["Workshop", "Ontwerp", "Reiskosten"]


def test_arrow_without_js_works_on_a_new_invoice(logged_in):
    data = _post(_draft(), verplaats="lines-1:omhoog")
    for index in range(3):
        data.pop(f"lines-{index}-id")
    data["lines-INITIAL_FORMS"] = "0"
    Document.objects.all().delete()

    response = logged_in.post(reverse("documents:create"), data)

    assert response.status_code == 200
    html = response.content.decode()
    assert html.index("Workshop") < html.index("Ontwerp")
    assert not Document.objects.exists()


def test_an_arrow_for_a_line_that_isnt_there_changes_nothing(logged_in):
    draft = _draft()

    response = logged_in.post(_edit_url(draft), _post(draft, verplaats="lines-9:omhoog"))

    html = response.content.decode()
    assert html.index("Ontwerp") < html.index("Workshop") < html.index("Reiskosten")


def test_an_issued_invoice_cant_be_reordered(logged_in):
    draft = _draft()
    Document.objects.filter(pk=draft.pk).update(
        status="issued", number="2026-001", issue_date=date(2026, 11, 1)
    )

    logged_in.post(_edit_url(draft), _post(draft, order=[3, 2, 1]))
    logged_in.post(_edit_url(draft), _post(draft, verplaats="lines-2:omhoog"))

    assert _saved(draft) == ["Ontwerp", "Workshop", "Reiskosten"]


def test_the_editor_has_a_grip_arrows_and_an_order_per_line(logged_in):
    draft = _draft()

    html = logged_in.get(_edit_url(draft)).content.decode()

    assert "data-sortable" in html
    # Three lines, the blank line to fill in, and the empty one "Regel toevoegen" copies.
    assert html.count("data-sortable-grip") == 5
    assert 'name="verplaats" value="lines-1:omhoog"' in html
    assert 'name="lines-1-ORDER" value="2"' in html
    assert 'type="hidden" name="lines-0-ORDER"' in html


def test_an_issued_invoice_shows_no_grip(logged_in):
    draft = _draft()
    Document.objects.filter(pk=draft.pk).update(
        status="issued", number="2026-001", issue_date=date(2026, 11, 1)
    )

    html = logged_in.get(_edit_url(draft)).content.decode()

    assert "data-sortable-grip" not in html
    assert 'name="verplaats"' not in html


def test_the_blank_line_that_only_moved_stays_blank(logged_in):
    """After a drag core/sortable.js numbers every line, the blank one at
    the bottom too. That alone doesn't make it a line to save."""
    draft = _draft()
    data = _post(draft, order=[2, 1, 3])
    data |= {
        "lines-TOTAL_FORMS": "4",
        "lines-3-description": "",
        "lines-3-quantity": "",
        "lines-3-unit": "",
        "lines-3-unit_price_cents": "",
        "lines-3-tax_rate_bp": "2100",
        "lines-3-ORDER": "4",
    }

    response = logged_in.post(_edit_url(draft), data)

    assert response.status_code == 302
    assert _saved(draft) == ["Workshop", "Ontwerp", "Reiskosten"]


def test_the_pdf_preview_follows_the_order_in_the_form():
    """Voorbeeld-pdf posts the unsaved form: the lines in the dragged order."""
    from huismus.documents.drafts import line_formset
    from huismus.documents.editing import counted_forms

    draft = _draft()
    formset = line_formset(draft, _post(draft, order=[3, 1, 2]))
    formset.is_valid()

    shown = [data["description"] for _form, data in counted_forms(formset)]

    assert shown == ["Workshop", "Reiskosten", "Ontwerp"]
