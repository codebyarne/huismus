# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
from datetime import date

import pytest
from django.db.models import Count

from huismus.demo.history import FIRST_YEAR, LAST_DAY, LAST_YEAR, create_history
from huismus.documents.models import Document, DocumentLine
from huismus.expenses.models import Expense

pytestmark = pytest.mark.django_db


def test_history_is_the_size_of_a_real_administration():
    create_history()

    invoices = Document.objects.filter(kind="invoice")
    years = {d.year for d in invoices.dates("issue_date", "year")}
    assert invoices.count() > 50  # more than one page of the list
    assert years == set(range(FIRST_YEAR, LAST_YEAR + 1))
    assert invoices.filter(status="draft").exists()
    assert Document.objects.filter(kind="quote").count() >= 5


def test_history_is_made_in_a_bounded_number_of_queries(django_assert_max_num_queries):
    # "Probeer met nepdata" waits for this, also on a Raspberry Pi (#395):
    # each query costs there. 9178 before #395, 4259 after it. A new kind of
    # record adds a few; one that adds hundreds should be made in bulk.
    # 4601 on 2026-12-30, after many new kinds a few at a time.
    # 4843 on 2026-12-31: closing last year (#407) reads the whole ledger
    # once, some 230 queries whatever the size of the administration.
    # Measure: CaptureQueriesContext(connection) around create_history().
    with django_assert_max_num_queries(4950):
        create_history()


def test_the_draft_shows_its_total_like_one_made_in_the_editor():
    create_history()

    drafts = Document.objects.filter(kind="invoice", status="draft")
    # The draft from the editor, and the one from last month's hours (#81).
    assert drafts.count() == 2
    assert all(draft.total_cents > 0 for draft in drafts)


def test_history_shows_every_kind_of_thing_huismus_keeps():
    """What the demo set is for: every screen has something to show. A new
    feature that keeps something gets a line here and in huismus/demo/history.py."""
    from huismus.business.models import OpeningBalance, Settings
    from huismus.contacts.models import Contact, ContactPerson
    from huismus.documents.models import Article, EmailLog, RecurringInvoice
    from huismus.documents.snapshots import payee_name
    from huismus.expenses.models import Expense, ExpenseLine

    create_history()

    settings = Settings.load()
    assert not settings.kor_enabled and settings.vat_number and settings.logo
    documents = Document.objects.with_payment_totals()
    invoices = documents.filter(kind="invoice", status="issued")
    # The name on the account (M61): only on the latest invoices.
    assert {payee_name(d) for d in invoices} == {"Atelier De Vries", "E. de Vries"}
    states = {d.payment_state for d in invoices}
    assert {"paid", "unpaid", "partial", "credited"} <= states
    assert sum(d.is_overdue for d in invoices) > 3
    # Older work is paid, as in a real administration.
    assert {d.issue_date.year for d in invoices if d.outstanding_cents} == {LAST_YEAR}
    lines = DocumentLine.objects.filter(document__in=invoices)
    assert {2100, 900} <= set(lines.values_list("tax_rate_bp", flat=True))
    assert lines.filter(reverse_charge=True).exists()
    # Prices including VAT (#362), for a private customer.
    assert invoices.filter(prices_include_vat=True).exists()
    assert lines.filter(quantity=None).exists()
    assert {"uur", "dag", "stuk", "km"} <= set(lines.values_list("unit", flat=True))
    assert invoices.filter(language="en").exists()
    assert invoices.exclude(reopened_at=None).exists()
    assert invoices.exclude(reference="").exists()
    # Your own payment link (#375) on a few, not on all.
    assert invoices.exclude(payment_link="").exists()
    assert invoices.filter(payment_link="").exists()
    # The others get the QR code with the IBAN and the amount (EPC, #375).
    from huismus.documents.payment_link import epc_payload

    assert any(epc_payload(d) for d in invoices.filter(payment_link=""))
    assert invoices.filter(kind="invoice", related_document__kind="quote").exists()
    assert documents.filter(kind="credit_note", status="issued").count() >= 3
    assert {q.status for q in documents.filter(kind="quote")} == {
        "draft",
        "sent",
        "accepted",
        "declined",
        "expired",
    }
    assert RecurringInvoice.objects.filter(stopped_on=None).exists()
    articles = Article.objects.all()
    assert articles.filter(reverse_charge=True).exists()
    assert articles.filter(vat_exempt=True).exists()
    assert {2100, 900} <= set(articles.values_list("tax_rate_bp", flat=True))
    # #554: one with an active project, one with an archived one.
    assert articles.filter(project__archived=False).exists()
    assert articles.filter(project__archived=True).exists()
    assert RecurringInvoice.objects.exclude(stopped_on=None).exists()

    contacts = Contact.objects.all()
    assert contacts.filter(company_name="").exists()  # a private customer
    assert contacts.exclude(country="NL").exists()
    assert contacts.filter(archived=True).exists()
    assert contacts.filter(delivery_method="post").exists()
    assert contacts.filter(birth_date__isnull=False).exists()
    assert ContactPerson.objects.exists()

    mails = EmailLog.objects.all()
    assert mails.filter(reminder=True).exists()
    # A follow-up reminder too (#376), with its own text.
    assert mails.filter(reminder=True, subject__startswith="Nog een herinnering").exists()
    assert mails.filter(succeeded=False).exists()
    assert mails.exclude(e_invoice_name="").exists()
    assert mails.filter(e_invoice_name="", reminder=False).exists()
    assert mails.filter(document__kind="quote").exclude(terms_name="").exists()
    assert not mails.exclude(document__kind="quote").exclude(terms_name="").exists()

    from huismus.hours.models import TimeEntry

    hours = TimeEntry.objects.all()
    assert hours.count() > 100  # more than one page of the list
    assert hours.filter(rate_cents=None).exists()
    assert hours.filter(contact__archived=True).exists()
    assert hours.filter(date__month=9, date__year=LAST_YEAR).exists()
    # Invoices from the hours (#81): issued and paid, one still a draft, and
    # this month's hours still free.
    on_invoices = hours.exclude(invoice=None)
    assert on_invoices.filter(invoice__status="issued", invoice__payments__isnull=False).exists()
    assert on_invoices.filter(invoice__status="draft").exists()
    assert hours.filter(invoice=None, rate_cents__isnull=False).exists()

    from huismus.mileage.models import Trip

    trips = Trip.objects.all()
    assert trips.filter(date__year=LAST_YEAR).count() > 50  # more than one page of the list
    assert not trips.filter(date__year=LAST_YEAR - 1).exists()  # a year without trips
    assert trips.filter(date__year=LAST_YEAR - 2).exists()

    # A series per device (#74): an iPad with invoices of its own, an iPhone
    # without numbers yet; this installation is still the main device.
    from huismus.devices.identity import this_device_letter
    from huismus.devices.models import Device

    assert list(Device.objects.values_list("letter", "name")) == [("B", "iPad"), ("C", "iPhone")]
    ipad = invoices.filter(number__startswith="B-")
    assert ipad.count() == 3
    assert {d.payment_state for d in ipad} >= {"paid", "unpaid"}
    assert not documents.filter(number__startswith="C-").exists()
    assert this_device_letter() == "A"

    # Recorded VAT returns (#377): three quarters, the oldest changed since.
    from huismus.reports.filing import changed_filings
    from huismus.reports.models import VatFiling

    assert VatFiling.objects.count() == 3
    assert changed_filings(today=LAST_DAY) == [VatFiling.objects.first()]

    rates = set(ExpenseLine.objects.values_list("vat_rate", flat=True))
    assert {"21", "9", "reverse_eu", "reverse_non_eu"} <= rates
    assert ExpenseLine.objects.values("expense").annotate(n=Count("pk")).filter(n__gt=1).exists()

    # Paid or received privately (#160, part 2).
    from huismus.documents.models import Payment
    from huismus.expenses.models import ExpensePayment

    assert Expense.objects.filter(paid_privately=True).count() == 1
    # Still to pay (#398): open, late, without a due date, paid by hand,
    # and paid in the year after its date.
    from huismus.expenses import payment

    to_pay = Expense.objects.filter(to_pay=True)
    assert to_pay.count() == 5
    assert payment.open_expenses().count() == 3
    assert to_pay.filter(due_date__isnull=True, payments__isnull=True).count() == 1
    assert any(p.paid_on.year > p.expense.date.year for p in ExpensePayment.objects.all())
    # In parts (part 2): by hand and privately, the rest open.
    partly = [e for e in payment.open_expenses() if e.open_cents != e.amount_cents]
    assert len(partly) == 2
    assert ExpensePayment.objects.filter(privately=True, expense__in=partly).exists()
    assert Payment.objects.filter(received_privately=True).count() == 1

    # The balance sheet begins a year ago (#110).
    assert OpeningBalance.objects.get().vat_to_pay_cents > 0

    # A loan, stock, and last year closed and changed since (#110, #407).
    from huismus.business.models import Loan, StockCount
    from huismus.reports.balance_sheet import compute_balance_sheet
    from huismus.reports.closing import differences
    from huismus.reports.models import YearClosing

    closing = YearClosing.objects.get()
    assert closing.year == LAST_DAY.year - 1
    rows = differences(closing, compute_balance_sheet(closing.year))
    assert rows[0].is_result
    assert rows[0].difference_cents == -12100
    assert Loan.objects.get().opening_cents > 0
    assert StockCount.objects.get().year == closing.year

    # A private account (#160, part 3).
    from huismus.bank.models import PrivateAccount

    assert PrivateAccount.objects.count() == 1

    # Investments (#124): one written off, one over the turn of a year,
    # and one of two lines.
    from huismus.expenses.models import Asset
    from huismus.reports.assets import compute_asset_schedule

    assets = Asset.objects.all()
    assert assets.count() >= 3
    assert any(asset.lines.count() == 2 for asset in assets)
    this_year = compute_asset_schedule(LAST_YEAR).rows
    assert any(row.opening_cents for row in this_year)
    written_off = assets.order_by("in_use_from").first()
    assert written_off.pk not in {row.asset.pk for row in this_year}


def test_the_mess_for_the_browser_tests_goes_on_top_and_adds_up():
    from huismus.business import letterhead
    from huismus.demo.messy import HTML, add_mess

    create_history()
    add_mess()

    invoices = Document.objects.with_payment_totals().filter(kind="invoice", status="issued")
    assert invoices.filter(lines__position=39).exists()
    assert invoices.filter(total_cents__gt=100_000_000).exists()
    assert invoices.filter(contact__company_name=HTML).exists()

    from huismus.mileage.models import Trip

    trips = Trip.objects.all()
    assert trips.filter(distance_km=2000).exists() and trips.filter(distance_km="0.1").exists()
    assert trips.filter(purpose=HTML).exists()
    late = [d for d in invoices if d.is_overdue]
    assert len(late) > 15
    # On letterhead (M56) from the mess on; the history before it without.
    on_paper = [d for d in invoices if letterhead.of_document(d)]
    assert on_paper and len(on_paper) < invoices.count() / 2
    assert all(letterhead.of_document(d).path for d in on_paper)


def test_the_receipts_have_an_einvoice_to_check_and_one_huismus_couldnt_fill():
    """#378: an expense from a supplier's e-invoice, with its PDF and .xml,
    and an .xml in the tray with its reason."""
    from huismus.core.models import Attachment
    from huismus.demo.receipts import add_receipts
    from huismus.expenses import einvoice_expense
    from huismus.expenses.models import Expense

    create_history()
    add_receipts()
    expense = Expense.objects.get(source=einvoice_expense.SOURCE)
    assert expense.needs_review
    assert sorted(a.filename for a in expense.attachments.all()) == [
        "factuur-de-zwaluw.pdf",
        "factuur-de-zwaluw.xml",
    ]
    unknown = Attachment.objects.in_tray().get(file__endswith=".xml")
    assert unknown.read_reason == einvoice_expense.NOT_FILLED


def test_history_has_exempt_work_and_every_choice_for_costs():
    """#282: exempt lines, expense lines for each kind of work, a year with
    an own percentage, a period without revenue, and a correction."""
    from datetime import date

    from huismus.business.models import Settings
    from huismus.expenses.models import ExpenseLine, UsedFor, VatDeductionPercentage
    from huismus.reports.periods import Period
    from huismus.reports.vat_return import compute_vat_return

    create_history()

    assert Settings.load().vat_mixed
    assert DocumentLine.objects.filter(vat_exempt=True).exclude(document__status="draft").exists()
    used = set(ExpenseLine.objects.values_list("used_for", flat=True))
    assert used == {UsedFor.TAXED, UsedFor.EXEMPT, UsedFor.BOTH}
    own = VatDeductionPercentage.objects.get()
    assert compute_vat_return(Period.parse(f"{own.year}-Q2", today=LAST_DAY)).share.own_percent_bp
    quiet = ExpenseLine.objects.get(expense__description="Extra studiodag").expense.date
    month = Period.parse(f"{quiet.year}-{quiet.month:02d}", today=LAST_DAY)
    assert compute_vat_return(month).share.no_revenue
    last_quarter = compute_vat_return(Period.parse(f"{quiet.year}-Q4", today=LAST_DAY))
    assert last_quarter.year_share is not None and last_quarter.year_correction_cents
    assert last_quarter.exempt_revenue_cents
    assert date(quiet.year, 12, 31) < LAST_DAY


def test_history_has_projects_one_of_them_archived():
    """#234: lines with a project in the last years, and an archived one."""
    from huismus.expenses.models import ExpenseLine, Project
    from huismus.reports.year_overview import compute_year_overview

    create_history()

    assert Project.objects.filter(archived=True).count() == 1
    assert ExpenseLine.objects.filter(project__archived=True).exists()
    names = {p.name for p in compute_year_overview(LAST_DAY.year).by_project}
    assert {"Website Molenpad", "Lessen"} <= names


def test_history_has_projects_on_invoice_lines():
    """#550: revenue per project in the last years, an archived project on
    an invoice three years ago, and the block adds up to the year."""
    from huismus.documents.models import DocumentLine
    from huismus.reports.year_overview import compute_year_overview

    create_history()

    assert DocumentLine.objects.filter(project__name="Lessen", document__status="issued").exists()
    assert DocumentLine.objects.filter(project__archived=True, document__kind="invoice").exists()
    overview = compute_year_overview(LAST_DAY.year)
    revenue = {p.name: p.revenue_cents for p in overview.by_project}
    assert revenue["Lessen"] > 0 and revenue["Website Molenpad"] > 0
    assert sum(revenue.values()) + overview.without_project_revenue_cents == overview.revenue_cents


@pytest.mark.parametrize("day", [(1, 1), (1, 2), (2, 4), (2, 5), (3, 1)])
def test_the_history_is_made_early_in_a_year_too(day):
    """ "Probeer met nepdata" goes up to today: on 1 January 2027 it failed."""
    create_history(last_day=date(2027, *day))
    assert not Document.objects.filter(issue_date__gt=date(2027, *day)).exists()
    assert not Expense.objects.filter(date__gt=date(2027, *day)).exists()
