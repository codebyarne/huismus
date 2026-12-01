# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""An e-invoice chosen on the pages (#378): on Nieuwe uitgave it is filled
in and opens in Verwerken; on an expense there is, it is added with its
PDF and the fields stay."""

import datetime

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from huismus.core.demo_einvoice import invoice, line, subtotal
from huismus.core.models import Attachment
from huismus.expenses import batch
from huismus.expenses.lines import ExpenseLineInput, create_expense
from huismus.expenses.models import Expense, VatRate

pytestmark = pytest.mark.django_db


@pytest.fixture
def logged_in(client):
    get_user_model().objects.create_user(username="freelancer", password="s3cret-pass")
    client.login(username="freelancer", password="s3cret-pass")
    return client


def _new(client, xml=None, **typed):
    data = {
        "date": "2026-12-01",
        "supplier": "",
        "description": "",
        "lines-TOTAL_FORMS": "1",
        "lines-INITIAL_FORMS": "0",
        "lines-MIN_NUM_FORMS": "1",
        "lines-MAX_NUM_FORMS": "1000",
        "lines-0-description": "",
        "lines-0-amount_cents": "",
        "lines-0-vat_info_cents": "",
        "lines-0-category": "",
        "lines-0-vat_rate": "",
        "receipt-file": SimpleUploadedFile("factuur-wolk.xml", xml or invoice()),
        **typed,
    }
    return client.post(reverse("expenses:create"), data, follow=True)


def test_an_einvoice_on_a_new_expense_opens_it_in_verwerken(logged_in):
    response = _new(logged_in)
    expense = Expense.objects.get()
    assert response.redirect_chain[0][0] == batch.Item(batch.EXPENSE, expense.pk).url()
    assert expense.needs_review
    assert expense.amount_cents == 14520
    assert "Wat je zelf invulde" not in response.content.decode()


def test_what_was_typed_is_not_kept_and_the_page_says_so(logged_in):
    response = _new(logged_in, supplier="Zelf getypt", **{"lines-0-amount_cents": "9,99"})
    expense = Expense.objects.get()
    assert expense.supplier == "Hosting De Wolk B.V."
    assert "Wat je zelf invulde, is niet bewaard." in response.content.decode()


def test_an_xml_huismus_cant_fill_opens_at_the_receipt_with_the_reason(logged_in):
    response = _new(logged_in, xml=b"<iets>anders</iets>")
    receipt = Attachment.objects.in_tray().get()
    assert response.redirect_chain[0][0] == batch.Item(batch.RECEIPT, receipt.pk).url()
    assert "Huismus kan deze e-factuur niet invullen." in response.content.decode()
    assert not Expense.objects.exists()


def test_a_broken_xml_gives_the_form_back_with_the_reason(logged_in):
    response = _new(logged_in, xml=b"<niet af")
    assert "Huismus kan dit xml-bestand niet openen." in response.content.decode()
    assert not Attachment.objects.exists()


def test_an_einvoice_on_an_expense_there_is(logged_in):
    expense = create_expense(
        [ExpenseLineInput("Hosting", 9999, 0, None, VatRate.ZERO)],
        date=datetime.date(2026, 1, 2),
        supplier="Zelf getypt",
    )
    logged_in.post(
        reverse("expenses:receipt_upload", args=[expense.pk]),
        {"file": SimpleUploadedFile("wolk.xml", invoice())},
    )
    expense.refresh_from_db()
    assert expense.supplier == "Zelf getypt"
    assert sorted(a.filename for a in expense.attachments.all()) == ["wolk.pdf", "wolk.xml"]


def test_reverse_charge_without_kor_asks_for_the_vat_on_klopt(logged_in):
    xml = invoice(
        country="DE",
        lines=line("Software", "100.00", category="AE", percent="0"),
        subtotals=subtotal("100.00", "0.00", category="AE", percent="0"),
        tax_total="0.00",
        exclusive="100.00",
        inclusive="100.00",
    )
    _new(logged_in, xml=xml)
    expense = Expense.objects.get()
    only = expense.lines.get()
    response = logged_in.post(
        batch.Item(batch.EXPENSE, expense.pk).url(),
        {
            "date": "2026-11-20",
            "supplier": expense.supplier,
            "description": expense.description,
            "lines-TOTAL_FORMS": "1",
            "lines-INITIAL_FORMS": "1",
            "lines-MIN_NUM_FORMS": "1",
            "lines-MAX_NUM_FORMS": "1000",
            "lines-0-id": str(only.pk),
            "lines-0-description": only.description,
            "lines-0-amount_cents": "100,00",
            "lines-0-vat_info_cents": "",
            "lines-0-category": "",
            "lines-0-vat_rate": VatRate.REVERSE_EU,
            "klopt": "1",
        },
    )
    assert response.status_code == 200
    assert "Vul het btw-bedrag in" in response.content.decode()
    expense.refresh_from_db()
    assert expense.needs_review


def test_an_einvoice_chosen_on_the_phone_opens_in_verwerken(logged_in):
    response = logged_in.post(
        reverse("expenses:photo_upload"),
        {"file": SimpleUploadedFile("factuur-wolk.xml", invoice())},
    )
    expense = Expense.objects.get()
    assert response.url == batch.Item(batch.EXPENSE, expense.pk).url()


def test_verwerken_shows_the_pdf_large_and_the_xml_below_it(logged_in):
    _new(logged_in)
    expense = Expense.objects.get()
    page = logged_in.get(batch.Item(batch.EXPENSE, expense.pk).url()).content.decode()
    assert "factuur-wolk.pdf" in page
    assert "E-factuur (xml) · factuur-wolk.xml" in page
    assert "Huismus vulde deze uitgave in uit de e-factuur van Hosting De Wolk B.V." in page
    assert "Kies een categorie." in page


def test_verwerken_says_reverse_charge_vat_is_yours_and_links_the_help(logged_in):
    xml = invoice(
        country="DE",
        lines=line("Software", "100.00", category="AE", percent="0"),
        subtotals=subtotal("100.00", "0.00", category="AE", percent="0"),
        tax_total="0.00",
        exclusive="100.00",
        inclusive="100.00",
    )
    _new(logged_in, xml=xml)
    expense = Expense.objects.get()
    page = logged_in.get(batch.Item(batch.EXPENSE, expense.pk).url()).content.decode()
    assert "Btw verlegd: op de e-factuur staat geen btw." in page
    assert 'aria-describedby="verlegd-hint"' in page
    assert "#btw-verlegd" in page


def test_an_xml_huismus_cant_fill_never_shows_its_text_as_a_receipt(logged_in):
    response = _new(logged_in, xml=b"<iets>geheime tekst</iets>")
    page = response.content.decode()
    assert "geheime tekst" not in page
    assert "E-factuur (xml) · factuur-wolk.xml" in page
    assert "<img" not in page.split('aria-label="Bonnetje"')[1].split("</section>")[0]


def test_with_the_kor_no_reverse_charge_hint(logged_in):
    from huismus.business.models import Settings

    business = Settings.load()
    business.kor_enabled = True
    business.kor_text = "Vrijgesteld van btw (KOR)."
    business.save()
    xml = invoice(
        country="DE",
        lines=line("Software", "100.00", category="AE", percent="0"),
        subtotals=subtotal("100.00", "0.00", category="AE", percent="0"),
        tax_total="0.00",
        exclusive="100.00",
        inclusive="100.00",
    )
    _new(logged_in, xml=xml)
    expense = Expense.objects.get()
    page = logged_in.get(batch.Item(batch.EXPENSE, expense.pk).url()).content.decode()
    assert "Btw verlegd: op de e-factuur staat geen btw." not in page


@pytest.mark.parametrize(("language", "anchor"), [("nl", "btw-verlegd"), ("en", "reverse-charge")])
def test_the_help_has_the_anchor_verwerken_links_to(logged_in, language, anchor):
    from django.utils import translation

    with translation.override(language):
        page = logged_in.get(reverse("help:page", args=["uitgaven"]), HTTP_ACCEPT_LANGUAGE=language)
    assert f'id="{anchor}"' in page.content.decode()


def test_the_expense_page_says_it_came_from_the_einvoice(logged_in):
    _new(logged_in)
    expense = Expense.objects.get()
    page = logged_in.get(reverse("expenses:edit", args=[expense.pk])).content.decode()
    # One full stop after "B.V.", not two.
    assert "uit de e-factuur van Hosting De Wolk B.V. Kies een categorie." in page
    assert "Je AI-assistent vulde" not in page
    assert 'aria-label="E-factuur verwijderen"' in page


def test_the_expense_page_lists_the_pdf_before_the_xml(logged_in):
    _new(logged_in)
    expense = Expense.objects.get()
    page = logged_in.get(reverse("expenses:edit", args=[expense.pk])).content.decode()
    assert page.index("factuur-wolk.pdf") < page.index("factuur-wolk.xml")
