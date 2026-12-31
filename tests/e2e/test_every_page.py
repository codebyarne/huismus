# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Visit every page on a real-size administration, in both languages and at
three widths, and fail on whole classes of UI bugs at once.

Many bugs found by clicking around were not about one page but a kind of
mistake that can happen on any page: template syntax on screen, Dutch left
in the English UI, a page that scrolls sideways on a phone, a menu item
shown twice, a button that a phone hides without another way to reach it, a tab cut off,
a JavaScript error. A check per class keeps catching them on
every page, including pages added later: add new pages to `_pages()`.
See BUGS-BY-HAND.md.

JavaScript errors are caught by the `app` fixture (conftest.py).
"""

import functools
import re
from collections import Counter
from pathlib import Path

import pytest

from huismus.business.models import Loan, Settings
from huismus.contacts.models import Contact
from huismus.core import help
from huismus.core.models import Attachment
from huismus.demo import messy
from huismus.demo.history import LAST_YEAR
from huismus.documents.models import Article, Document, RecurringInvoice
from huismus.expenses.models import Asset, Expense, ExpenseCategory, ExpenseLine
from huismus.hours.models import TimeEntry
from huismus.mileage.models import Trip

pytestmark = pytest.mark.django_db(transaction=True)

WIDTHS = [390, 1024, 1440]

# Text that never belongs on screen: template syntax and leaked values.
NEVER_VISIBLE = ["{{", "}}", "{%", "%}", "{#", "#}", "None", "undefined", "NaN", "[object Object]"]

ENGLISH_CATALOG = (
    Path(__file__).resolve().parents[2] / "huismus" / "locale" / "en" / "LC_MESSAGES" / "django.po"
)


def _first(queryset, what):
    """The first object, or a clear failure if the demo history has none."""
    found = queryset.order_by("pk").first()
    assert found is not None, f"huismus/demo/history.py has no {what}; this test needs one"
    return found


def _bank_statement():
    """The demo statement, read in once (reading it again changes nothing),
    with one line skipped, so every block of the bank pages shows."""
    from huismus.bank import demo, reading
    from huismus.bank.models import BankStatement, BankTransaction
    from huismus.demo.history import LAST_DAY

    if not BankStatement.objects.exists():
        reading.read_statement("demo.xml", demo.demo_statement(LAST_DAY))
        reading.skip(BankTransaction.objects.waiting().order_by("-pk").first())
    return BankStatement.objects.get()


def _pages():
    """Every HTML page, with real objects from the history fixture."""
    documents = Document.objects.all()
    issued = _first(documents.filter(kind="invoice", status="issued"), "invoice")
    sent_quote = _first(documents.filter(kind="quote", status="sent"), "quote")
    # A name of a normal length, so a squeezed name field shows (#416).
    long_category = _first(
        ExpenseCategory.objects.filter(name="Opleiding en vakliteratuur"), "category"
    )
    overdue = next(
        (d for d in documents.filter(kind="invoice", status="issued") if d.is_overdue), None
    )
    assert overdue is not None, "huismus/demo/history.py has no overdue invoice"
    statement = _bank_statement()
    to_pay = Expense.objects.filter(to_pay=True)
    bill = _first(to_pay.filter(payments__isnull=True), "expense still to pay")
    paid_by_hand = _first(
        to_pay.filter(payments__bank_line__isnull=True, payments__isnull=False),
        "expense paid by hand",
    )
    investment = _first(Asset.objects.filter(lines__isnull=False).distinct(), "investment")
    plain_line = _first(ExpenseLine.objects.filter(asset__isnull=True), "line")
    pages = [
        "/",
        "/facturen/",
        "/facturen/nieuw/",
        f"/facturen/{_first(documents.filter(kind='invoice', status='draft'), 'draft').pk}/",
        f"/facturen/{issued.pk}/",
        f"/facturen/{issued.pk}/mailen/",
        f"/facturen/{overdue.pk}/",
        f"/facturen/{overdue.pk}/herinnering/",
        f"/facturen/{issued.pk}/pdf/bekijken/",
        # What the demo history has besides plain invoices: a credit note,
        # one in English with VAT reverse charged, and one changed with
        # "Toch bewerken".
        f"/facturen/{_first(documents.filter(kind='credit_note'), 'credit note').pk}/",
        f"/facturen/{_first(documents.filter(language='en', kind='invoice'), 'English').pk}/",
        f"/facturen/{_first(documents.exclude(reopened_at=None), 'reopened invoice').pk}/",
        "/facturen/periodiek/",
        "/facturen/artikelen/",
        f"/facturen/artikelen/?bewerk={_first(Article.objects, 'article').pk}",
        *(f"/facturen/periodiek/{series.pk}/" for series in RecurringInvoice.objects.all()),
        f"/offertes/{_first(documents.filter(kind='quote', status='sent'), 'quote').pk}/mailen/",
        f"/offertes/{sent_quote.pk}/pdf/bekijken/",
        "/offertes/",
        "/offertes/nieuw/",
        # Bankafschrift inlezen (#77), with a statement read in and a line
        # skipped (huismus/bank/demo.py); the flow: tests/e2e/test_bank_statement.py.
        "/bank/",
        f"/bank/?afschrift={statement.pk}",
        "/bank/overgeslagen/",
        # A private account (#160, part 3), marked in the demo history.
        "/bank/rekening/NL44TEST0009876543/",
        "/contacten/",
        "/contacten/nieuw/",
        f"/contacten/{_first(Contact.objects, 'contact').pk}/",
        # Archived customers, a private customer and one with contact persons.
        "/contacten/?archived=1",
        f"/contacten/{_first(Contact.objects.filter(company_name=''), 'private customer').pk}/",
        f"/contacten/{_first(Contact.objects.filter(persons__isnull=False), 'persons').pk}/",
        "/uitgaven/",
        "/uitgaven/nieuw/",
        # Receipts without an expense (SPEC.md M20); with receipts and
        # "Uitgave maken": tests/e2e/test_receipts_folder.py.
        "/uitgaven/bonnetjes/",
        f"/uitgaven/{_first(Expense.objects, 'expense').pk}/",
        # "Nakijken" (SPEC.md M20 part 2b): the filter, and an expense with
        # the notice and "Klopt"; the flow: tests/e2e/test_to_check.py.
        "/uitgaven/?nakijken=1",
        f"/uitgaven/{_first(Expense.objects.filter(needs_review=True), 'expense to check').pk}/",
        # Nog te betalen (#398): the filter, an open bill with its card and its
        # page Betaald (the dialog without JS), and one paid by hand.
        "/uitgaven/?betaling=open",
        f"/uitgaven/{bill.pk}/",
        f"/uitgaven/{bill.pk}/betaald/",
        f"/uitgaven/{paid_by_hand.pk}/",
        # An investment (#124): the expense with it, its page, a line to make
        # one of, and Uitgaven › Investeringen.
        f"/uitgaven/{investment.expense_id}/",
        f"/uitgaven/{investment.expense_id}/regels/{investment.lines.first().pk}/investering/",
        f"/uitgaven/{plain_line.expense_id}/regels/{plain_line.pk}/investering/",
        "/rapporten/investeringen/",
        # Verwerken (huismus/expenses/process_views.py): an expense with a
        # photo, one with a PDF, and a receipt from the tray with a reason
        # (huismus/demo/receipts.py); the flow: tests/e2e/test_process.py.
        *(
            f"/uitgaven/verwerken/uitgave/{expense.pk}/"
            for expense in Expense.objects.filter(needs_review=True)
        ),
        *(
            f"/uitgaven/verwerken/bonnetje/{receipt.pk}/"
            for receipt in Attachment.objects.in_tray()
        ),
        # "Bij welke uitgave hoort dit bonnetje?" (#127): every receipt in
        # the tray (one looks like an expense), also from Verwerken and with
        # a search; the flow: tests/e2e/test_attach_receipt.py.
        *(f"/uitgaven/bonnetjes/{receipt.pk}/uitgave/" for receipt in Attachment.objects.in_tray()),
        *(
            f"/uitgaven/bonnetjes/{receipt.pk}/uitgave/?terug=verwerken&q=a"
            for receipt in Attachment.objects.in_tray()[:1]
        ),
        # A new expense on a phone, the photo first (#188): any receipt in
        # the tray can be that photo.
        *(f"/uitgaven/nieuw/foto/{receipt.pk}/" for receipt in Attachment.objects.in_tray()[:1]),
        # Uren (#80): this month, every month (weeks, totals, "Meer laden"),
        # a customer, and an entry without a rate and one at its extremes
        # (demo.messy); the flow: tests/e2e/test_hours.py.
        "/uren/",
        "/uren/?maand=alle",
        f"/uren/?maand=alle&klant={_first(TimeEntry.objects, 'hours').contact_id}",
        f"/uren/{_first(TimeEntry.objects.filter(rate_cents=None), 'hours without a rate').pk}/",
        f"/uren/{_first(TimeEntry.objects.filter(hours=24), 'a day of hours').pk}/",
        # An invoice from the hours (#81): the oldest month still to invoice,
        # twenty long lines per day (demo.messy), and hours on an invoice.
        "/uren/factuur/",
        "/uren/factuur/?per=dag&klant="
        + str(_first(TimeEntry.objects.filter(rate_cents=8750), "a month of hours").contact_id),
        f"/uren/{_first(TimeEntry.objects.filter(invoice__status='issued'), 'invoiced').pk}/",
        f"/uren/{_first(TimeEntry.objects.filter(invoice__status='draft'), 'on a draft').pk}/",
        # Kilometers (#125): this year, every year ("Meer laden"), the year
        # without trips, and the trips at their extremes (demo.messy); the
        # flow: tests/e2e/test_mileage.py.
        "/kilometers/",
        "/kilometers/?jaar=alle",
        f"/kilometers/?jaar={LAST_YEAR - 1}",
        f"/kilometers/{_first(Trip.objects.filter(distance_km=2000), 'the longest trip').pk}/",
        f"/kilometers/{_first(Trip.objects.filter(distance_km__lt=1), 'a short trip').pk}/",
        "/rapporten/jaaroverzicht/",
        # The profit and loss statement (SPEC.md M28): this year and a full
        # year of the history.
        "/rapporten/winst-en-verlies/",
        "/rapporten/winst-en-verlies/?jaar=2025",
        # The balance sheet (#110): this year, the year it begins, one before.
        "/rapporten/balans/",
        "/rapporten/balans/?jaar=2025",
        "/rapporten/balans/?jaar=2024",
        "/rapporten/balans/beginbalans/",
        # VAT paid by hand, loans, stock (#110, part 2). 2025 is closed
        # (#407), so /rapporten/balans/?jaar=2025 above shows what changed.
        f"/rapporten/btw-aangifte/betaald/?periode={LAST_YEAR}-Q3",
        "/rapporten/leningen/?jaar=2025",
        "/rapporten/leningen/toevoegen/",
        f"/rapporten/leningen/{_first(Loan.objects, 'loan').pk}/",
        "/rapporten/voorraad/?jaar=2025",
        "/rapporten/voorraad/",
        # The VAT return (SPEC.md M21, part 4): a year of the history, with
        # imports and lines without a rate under "Niet meegeteld".
        "/rapporten/btw-aangifte/",
        "/rapporten/btw-aangifte/?periode=2025",
        # The summary for the ICP return (#168): the history has customers
        # in Belgium and Ireland, reverse charged.
        "/rapporten/opgaaf-icp/",
        "/rapporten/opgaaf-icp/?periode=2025-03",
        "/uitgaven/categorieen/",
        f"/uitgaven/categorieen/?bewerk={long_category.pk}",
        f"/uitgaven/categorieen/{_first(ExpenseCategory.objects, 'category').pk}/",
        # Projecten (#234): the history has an archived one, so both tabs.
        "/uitgaven/projecten/",
        "/uitgaven/projecten/?gearchiveerd=1",
        "/importeren/",
        # Huismus's own format (SPEC.md M22); the flow: tests/e2e/test_csv_import.py.
        "/importeren/ander-pakket/",
        "/instellingen/",
        "/instellingen/bedrijf/",
        "/instellingen/kor/",
        "/instellingen/facturen/",
        "/instellingen/huisstijl/",
        "/instellingen/mailen/",
        "/instellingen/menu/",
        # On Docker too (SPEC.md M15); with a linked folder and a backup:
        # test_the_backup_and_update_pages_on_docker_have_no_known_kind_of_ui_bug.
        "/instellingen/back-ups/",
        "/instellingen/back-ups/map/",
        "/instellingen/back-ups/terugzetten/",
        "/instellingen/back-ups/dropbox/",
        "/instellingen/back-ups/webdav/",
        "/instellingen/exporteren/",
        # Apparaten (#74), off; on, and a viewer's pages:
        # tests/e2e/test_devices.py.
        "/instellingen/apparaten/",
        "/instellingen/apparaten/toevoegen/",
        "/instellingen/bonnetjesmap/",
        "/instellingen/bonnetjes-lezen/",
        # Not connected here; connected, with the key: the desktop test below.
        "/instellingen/ai-assistenten/",
        # Docker's, without a new version; with one: the Docker test below.
        "/instellingen/updates/",
        "/instellingen/weergave/",
        "/welkom/bedrijf/",
        "/welkom/werk/",
        # The KOR step only under the KOR; without it, a step you don't
        # get goes on to the next one (issue #259).
        "/welkom/kor/",
        "/welkom/geen-btw/",
        "/welkom/verlegd/?verlegd=nl",
        "/welkom/facturen/",
        "/welkom/logo/",
        "/welkom/klaar/",
        "/welkom/klaar/?kor=later",
        # Only with the sample data; with it (and the welcome card without
        # it): tests/e2e/test_sample_data.py.
        "/nepdata/leegmaken/",
        "/hulp/",
        *(f"/hulp/{slug}/" for slug in help.TOPICS),
    ]
    # A quote in every status: each one shows different actions.
    quotes = documents.filter(kind="quote")
    # order_by(): without it the default ordering joins the DISTINCT and
    # every quote's status comes back once per quote.
    for status in quotes.order_by().values_list("status", flat=True).distinct():
        pages.append(f"/offertes/{_first(quotes.filter(status=status), 'quote').pk}/")
    # The extremes (huismus/demo/messy.py) on their own page, not only
    # in the lists: a name without spaces scrolled the page of an expense,
    # a customer and an invoice sideways (#433).
    extremes = [messy.LONG, messy.NO_SPACES, messy.HTML]
    for contact in Contact.objects.filter(company_name__in=extremes):
        pages.append(f"/contacten/{contact.pk}/")
        # On purpose no quote of theirs yet: € 49.999,00 is wider than the
        # price field on a phone (#520).
        invoice = documents.filter(contact=contact, kind="invoice").order_by("pk").first()
        if invoice:
            pages.append(f"/facturen/{invoice.pk}/")
    pages += [f"/uitgaven/{e.pk}/" for e in Expense.objects.filter(supplier__in=extremes)]
    return pages


def _dutch_ui_texts():
    """The Dutch source texts that have a different English translation.
    On an English page none of them may be visible.

    Read line by line, so only texts on one line count: a multi-line msgid
    (`msgid ""` followed by continuation lines) and texts with placeholders
    or HTML are skipped. That covers the short UI texts this is about
    (labels, buttons, headings) without a .po parser as a dependency.
    Single words shorter than 8 letters are skipped too: words like "Datum"
    also occur in the Dutch demo data."""
    texts = []
    msgid = None
    fuzzy = False
    for line in ENGLISH_CATALOG.read_text(encoding="utf-8").splitlines():
        # A fuzzy translation isn't compiled: that Dutch rightly shows.
        if line.startswith("#,"):
            fuzzy = "fuzzy" in line
        elif line.startswith('msgid "'):
            msgid = None if fuzzy else line[7:-1]
            fuzzy = False
        elif line.startswith('msgstr "') and msgid:
            msgstr = line[8:-1]
            usable = msgstr and msgstr != msgid and not re.search(r"[%{<\\]", msgid)
            if usable and (" " in msgid or len(msgid) >= 8):
                texts.append(msgid)
            msgid = None
    return texts


def _data_texts():
    """Dutch text that comes from the administration itself, not the UI."""
    business = Settings.load()
    texts = [business.business_name, business.kor_text, business.default_footer_text]
    texts += Contact.objects.values_list("company_name", flat=True)
    texts += ExpenseCategory.objects.values_list("name", flat=True)
    from huismus.expenses.models import Project

    texts += Project.objects.values_list("name", flat=True)
    texts += Expense.objects.values_list("description", flat=True)
    texts += Document.objects.values_list("lines__description", flat=True)
    # What a payer typed in a transfer, from the bank statement (#77).
    from huismus.bank.models import BankTransaction

    texts += BankTransaction.objects.values_list("description", flat=True)
    texts += BankTransaction.objects.values_list("counterparty_name", flat=True)
    # The folder of the copy for other devices has one name in every
    # language (issue #74, huismus/devices/store.py): a path, not UI text.
    texts += ["Apps › Huismus › Apparaten", "/backups/Apparaten"]
    # Never a snippet the page must not show: a description "None" would
    # otherwise hide a leaked None everywhere.
    return [text for text in texts if text and text not in NEVER_VISIBLE]


# A placeholder wider than its field is cut off without anything
# scrolling: the search field on Contacten on a phone, 2026-10-30. The
# text is measured in a hidden span beside the field, in the field's font.
# The room is the field's outer width less its borders and padding:
# clientWidth of an input already leaves out the padding in Firefox, not in
# Chromium and WebKit (CI, 2026-10-30: 274 px in Firefox, 322 px in both).
CUT_OFF_PLACEHOLDERS = """() => [...document.querySelectorAll('input[placeholder]')]
    .filter(el => {
        if (!el.placeholder || el.value || !el.checkVisibility()) return false;
        // A placeholder made transparent (next to a column head) can't be cut off.
        if (getComputedStyle(el, '::placeholder').color === 'rgba(0, 0, 0, 0)') return false;
        const style = getComputedStyle(el);
        const text = document.createElement('span');
        text.textContent = el.placeholder;
        for (const name of ['fontStyle', 'fontWeight', 'fontSize', 'fontFamily',
                            'letterSpacing']) {
            text.style[name] = style[name];
        }
        text.style.cssText += 'position:absolute;visibility:hidden;white-space:pre';
        el.after(text);
        const width = text.getBoundingClientRect().width;
        text.remove();
        const room = el.getBoundingClientRect().width
            - parseFloat(style.borderLeftWidth) - parseFloat(style.borderRightWidth)
            - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
        return width > room + 1;
    })
    .map(el => el.placeholder)"""


# A text field squeezed by its neighbours shows a few letters of what's in it:
# on Categorieën › Bewerken at 360 px, "Telefoon en internet" read "Telefoon ("
# (issue #416). A field that cuts off its value is wide enough to read most of it.
SQUEEZED_VALUES = """() => [...document.querySelectorAll(
        'main input:is(:not([type]), [type=text], [type=search], [type=email], [type=url])'
    )].filter(el => {
        if (!el.value || !el.checkVisibility() || el.closest('.sr-only')) return false;
        const style = getComputedStyle(el);
        const text = document.createElement('span');
        text.textContent = el.value;
        for (const name of ['fontStyle', 'fontWeight', 'fontSize', 'fontFamily',
                            'letterSpacing']) {
            text.style[name] = style[name];
        }
        text.style.cssText += 'position:absolute;visibility:hidden;white-space:pre';
        el.after(text);
        const width = text.getBoundingClientRect().width;
        text.remove();
        const room = el.getBoundingClientRect().width
            - parseFloat(style.borderLeftWidth) - parseFloat(style.borderRightWidth)
            - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
        // Cut off, and room for about 12 letters or fewer. A long value in a
        // field of a normal width scrolls, as in any field (a place without
        // spaces in Van on Kilometers, half the width of a phone).
        return width > room + 1 && room < 110;
    })
    .map(el => el.name || el.outerHTML.slice(0, 60))"""


# An empty field with no border, no background of its own and no placeholder
# is invisible: you can't see where to click (the quantity and unit of an
# invoice line, feedback 2026-11-06). Every field you can type in shows itself.
INVISIBLE_FIELDS = """() => [...document.querySelectorAll(
        'main :is(textarea, select, '
        + 'input:not([type=hidden], [type=checkbox], [type=radio], [type=file]))'
    )].filter(el => {
        if (el.value || el.placeholder || el.readOnly || el.disabled) return false;
        if (!el.checkVisibility() || el.closest('.sr-only')) return false;
        const style = getComputedStyle(el);
        const none = color => color === 'transparent' || color === 'rgba(0, 0, 0, 0)';
        const border = ['Top', 'Right', 'Bottom', 'Left'].some(side =>
            parseFloat(style[`border${side}Width`]) > 0 && !none(style[`border${side}Color`]));
        return !border && none(style.backgroundColor);
    })
    .map(el => el.name || el.outerHTML.slice(0, 60))"""


# A field with text smaller than 16px makes Safari on an iPhone zoom in when
# you tap it, and the page stays zoomed in (the app on an iPhone, the owner
# 2026-12-09). On a phone-wide screen every field you type in is 16px or more.
ZOOMING_FIELDS = """() => [...document.querySelectorAll(
        ':is(textarea, select, '
        + 'input:not([type=hidden], [type=checkbox], [type=radio], [type=file], '
        + '[type=submit], [type=button], [type=range], [type=color]))'
    )].filter(el => el.checkVisibility() && !el.closest('.sr-only')
        && parseFloat(getComputedStyle(el).fontSize) < 16)
    .map(el => el.name || el.outerHTML.slice(0, 60))"""


# The line under a row of Instellingen or Apparaten breaks onto a next line,
# never ends in "…": "1 meekijker · kopie bijgewerkt o…" at 390 px
# (verify-e2e, issue #74). Any such line whose text is wider than its box.
CUT_OFF_LINES = """() => [...document.querySelectorAll('.settings-line, .settings-title')]
    .filter(el => el.checkVisibility() && el.scrollWidth > el.clientWidth + 1)
    .map(el => el.innerText.trim().slice(0, 40))"""


# A tab row that scrolls sideways with a hidden scrollbar cuts the last tab
# off ("Cr…" on Facturen at a medium width) without anything showing that
# there is more: nothing scrolls the page, so the check on that sees nothing
# (feedback 2026-10-31). Every tab must be wholly inside its row, and the row
# inside the window: the row breaks onto a next line instead.
CUT_OFF_TABS = """() => [...document.querySelectorAll('.tab')]
    .filter(el => {
        if (!el.checkVisibility()) return false;
        const box = el.getBoundingClientRect();
        const row = (el.closest('.tabs') || document.documentElement).getBoundingClientRect();
        const right = Math.min(row.right, document.documentElement.clientWidth);
        // 1px slack: positions are fractions and round differently.
        return box.left < Math.max(row.left, 0) - 1 || box.right > right + 1;
    })
    .map(el => el.innerText.trim())"""


# Tabs in a card with a visible edge keep room above them: an inline
# padding:0 on the filter tabs of Facturen, Offertes and Klanten put them
# against the card's top edge on a phone (the owner, 2026-11-30).
TABS_AGAINST_THE_EDGE = """() => [...document.querySelectorAll('.card .tab')]
    .filter(el => {
        if (!el.checkVisibility()) return false;
        const card = el.closest('.card');
        const style = getComputedStyle(card);
        const edge = parseFloat(style.borderTopWidth) > 0
            && style.borderTopColor !== 'rgba(0, 0, 0, 0)';
        return edge && el.getBoundingClientRect().top - card.getBoundingClientRect().top < 8;
    })
    .map(el => el.innerText.trim())"""


# A menu (popover) whose button is in sight must open inside the window:
# "Sorteren" on Klanten and Offertes hung half off the left edge of a phone
# (#204). Opened and closed here in one go; layout is worked out at once.
# That measures the place the CSS gives it. Where app.js places the menu (a
# browser without anchor positioning) it does so after the menu has opened:
# test_on_a_phone_sorteren_opens_its_menu_under_the_button covers that.
MENUS_OFF_SCREEN = """() => [...document.querySelectorAll('[popover]')]
    .filter(menu => {
        const button = document.querySelector(`[popovertarget="${menu.id}"]`);
        if (!button || !button.checkVisibility() || menu.matches(':popover-open')) return false;
        menu.showPopover();
        const box = menu.getBoundingClientRect();
        menu.hidePopover();
        const page = document.documentElement;
        // 1px slack: positions are fractions and round differently.
        return box.left < -1 || box.top < -1
            || box.right > page.clientWidth + 1 || box.bottom > page.clientHeight + 1;
    })
    .map(menu => menu.id)"""


# A boosted link takes over the htmx attributes of every element around it.
# In the editor "Tekst aanpassen" under the KOR text sat in the block of the
# live totals: it sent the whole invoice along (hx-include) and the answer
# was never shown (hx-swap="none"), so the click did nothing (2026-11-21).
# Such a block says hx-disinherit="*"; a link that means it has its own hx-get.
# Inheriting where to put the answer is fine: the sort links in a list's
# toolbar refresh only the results, as meant.
INHERITING_LINKS = """() => {
    const breaks = el => ['hx-include', 'hx-vals', 'hx-params'].some(name => el.hasAttribute(name))
        || /(^|\\s)none(\\s|$)/.test(el.getAttribute('hx-swap') || '');
    return [...document.querySelectorAll('a[href]')].filter(link => {
        if (link.closest('[hx-boost]')?.getAttribute('hx-boost') !== 'true') return false;
        if (link.hasAttribute('hx-get') || link.target === '_blank') return false;
        for (let el = link.parentElement; el; el = el.parentElement) {
            if (el.hasAttribute('hx-disinherit')) return false;
            if (breaks(el)) return true;
        }
        return false;
    }).map(link => link.textContent.trim().slice(0, 40));
}"""


@functools.cache
def _any_of(snippets):
    """One pattern for all snippets, each as a whole word or phrase. A
    search per snippet took most of an English test's time: about a
    thousand texts, on every page. The longest first, so a phrase is found
    as itself rather than as a word inside it."""
    by_length = sorted(snippets, key=len, reverse=True)
    return re.compile(rf"(?<!\w)(?:{'|'.join(map(re.escape, by_length))})(?!\w)")


def _problems_on(page, path, language, dutch, data):
    problems = []
    response = page.goto(page.base + path)
    if response.status != 200:
        problems.append(f"HTTP {response.status}")
    # goto waited for the load event; the checks measure text, so the web
    # fonts must be in too. No networkidle: that waits half a second of
    # silence on every page, while no page fetches anything after loading.
    page.evaluate("document.fonts.ready.then(() => true)")
    lang = page.locator("html").get_attribute("lang")
    if lang != language:
        problems.append(f"lang={lang!r}, verwacht {language!r}")
    # Text from the administration itself (names, descriptions) may contain
    # anything; only what the templates add is checked.
    text = page.locator("body").inner_text()
    for snippet in data:
        text = text.replace(snippet, "")
    # Code in the help pages is typed as is ({vervaldatum} in an English
    # mail text too), not a UI text.
    for snippet in page.locator(".help-text code").all_inner_texts():
        text = text.replace(snippet, "")
    # Nor is a menu name of another package in bold, marked as its own
    # language (**<span lang="nl">…</span>** on an English package page,
    # issue #164). Only that marking: a lang anywhere else is still checked.
    marked = f".help-text strong > span[lang]:not([lang='{language}'])"
    for snippet in page.locator(marked).all_inner_texts():
        text = text.replace(snippet, "")
    # The mail page of a quote shows the line that goes to the customer, in
    # the language of the quote (#559).
    marked = f"#akkoord-mee .help > span[lang]:not([lang='{language}'])"
    for snippet in page.locator(marked).all_inner_texts():
        text = text.replace(snippet, "")
    for snippet in NEVER_VISIBLE:
        if re.search(rf"(?<!\w){re.escape(snippet)}(?!\w)", text):
            problems.append(f"zichtbaar: {snippet!r}")
    if dutch:
        for snippet in sorted(set(_any_of(tuple(dutch)).findall(text))):
            problems.append(f"Nederlands op de Engelse pagina: {snippet!r}")
    menu = Counter(label.strip() for label in page.locator(".sidebar .nav > a").all_inner_texts())
    doubles = sorted(label for label, times in menu.items() if times > 1)
    if doubles:
        problems.append(f"dubbel in het menu: {doubles}")
    overflow = page.evaluate(
        "document.documentElement.scrollWidth - document.documentElement.clientWidth"
    )
    if overflow > 1:
        problems.append(f"scrolt {overflow}px opzij")
    # A button wider than its cell doesn't scroll the page: it sticks into the
    # next cell, or only shows by luck in the row's padding (w-min in the
    # stacked view, 2026-10-30).
    sticking_out = page.evaluate(
        """() => [...document.querySelectorAll(
            '.table td :is(.btn, .input, .pill, select, textarea)'
        )].filter(el => {
            const cell = el.closest('td').getBoundingClientRect();
            const box = el.getBoundingClientRect();
            // 1px slack: positions are fractions and round differently.
            return box.width > 0 && (box.left < cell.left - 1 || box.right > cell.right + 1);
        }).map(el => el.outerHTML.slice(0, 60))"""
    )
    if sticking_out:
        problems.append(f"steekt buiten de tabelcel: {sorted(set(sticking_out))}")
    # A table wider than its card was cut off by overflow: hidden: on the year
    # overview "Winst" and "Voorbelasting" were gone at 390px (2026-11-07).
    # It must be in a .table-wrap that scrolls.
    clipped = page.evaluate(
        """() => [...document.querySelectorAll('.table-wrap')].filter(wrap => {
            const table = wrap.querySelector('.table');
            return table && getComputedStyle(wrap).overflowX === 'hidden'
                && table.scrollWidth > wrap.clientWidth + 1;
        }).map(wrap => wrap.textContent.trim().slice(0, 40))"""
    )
    if clipped:
        problems.append(f"tabel rechts afgeknipt: {clipped}")
    # A word without spaces in one cell squeezed the cell next to it to a
    # letter per line (Kilometers, verify-e2e 2026-11-28): a cell with text
    # is never narrower than a few letters.
    squeezed = page.evaluate(
        """() => [...document.querySelectorAll('.table td')].filter(cell => {
            const box = cell.getBoundingClientRect();
            const text = cell.textContent.trim();
            return box.width > 0 && box.width < 40 && text.length > 20;
        }).map(cell => cell.textContent.trim().slice(0, 40))"""
    )
    if squeezed:
        problems.append(f"tabelkolom samengedrukt: {sorted(set(squeezed))[:5]}")
    # The footer promised "/ zoeken" on every page, where "/" did nothing
    # (feedback 2026-10-31): a shortcut hint only where the shortcut works.
    hints_search = page.locator(".shortcut-hint .kbd", has_text="/").count() > 0
    has_search = page.locator("main input[type=search]").count() > 0
    if hints_search != has_search:
        problems.append(f"sneltoets-hint '/' {hints_search}, zoekveld {has_search}")
    # The browser refuses "voorbeeld.nl" in type=url before Huismus can add
    # https:// (the owner, 2026-12-30): use core.forms.WebAddressInput.
    if page.locator("input[type=url]").count():
        problems.append("webadres met type=url: de browser eist https://")
    cut_off = page.evaluate(CUT_OFF_PLACEHOLDERS)
    if cut_off:
        problems.append(f"placeholder afgeknipt: {sorted(set(cut_off))}")
    squeezed_values = page.evaluate(SQUEEZED_VALUES)
    if squeezed_values:
        problems.append(f"veld te smal voor wat erin staat: {sorted(set(squeezed_values))}")
    invisible = page.evaluate(INVISIBLE_FIELDS)
    if invisible:
        problems.append(
            f"leeg veld zonder rand, achtergrond of placeholder: {sorted(set(invisible))}"
        )
    if page.viewport_size["width"] <= 760:
        zooming = page.evaluate(ZOOMING_FIELDS)
        if zooming:
            problems.append(f"veld kleiner dan 16px, iOS zoomt in: {sorted(set(zooming))}")
    cut_off_lines = page.evaluate(CUT_OFF_LINES)
    if cut_off_lines:
        problems.append(f"regel afgekapt: {sorted(set(cut_off_lines))[:5]}")
    cut_off_tabs = page.evaluate(CUT_OFF_TABS)
    if cut_off_tabs:
        problems.append(f"tab afgeknipt: {sorted(set(cut_off_tabs))}")
    against_the_edge = page.evaluate(TABS_AGAINST_THE_EDGE)
    if against_the_edge:
        problems.append(f"tab tegen de bovenrand van zijn kaart: {sorted(set(against_the_edge))}")
    off_screen = page.evaluate(MENUS_OFF_SCREEN)
    if off_screen:
        problems.append(f"menu opent buiten beeld: {sorted(off_screen)}")
    inheriting = page.evaluate(INHERITING_LINKS)
    if inheriting:
        problems.append(f"link erft htmx van een blok eromheen: {sorted(set(inheriting))}")
    under_feedback = page.evaluate(UNDER_THE_FEEDBACK_BUTTON)
    if under_feedback:
        problems.append(f"onder de knop Feedback: {sorted(set(under_feedback))}")
    overlapping = page.evaluate(CELLS_OVER_EACH_OTHER)
    if overlapping:
        problems.append(f"tabelcellen over elkaar: {sorted(set(overlapping))}")
    return problems


def test_the_link_check_reports_a_link_in_a_live_block_and_only_that(page):
    page.set_content(
        '<body hx-boost="true">'
        '<div hx-post="/x" hx-swap="none"><a href="/a">erft</a>'
        '<a href="/b" hx-boost="false">uit</a><a href="/c" hx-get="/c">eigen</a></div>'
        '<div hx-post="/x" hx-swap="none" hx-disinherit="*"><a href="/d">los</a></div>'
        '<a href="/e">gewoon</a></body>'
    )
    assert page.evaluate(INHERITING_LINKS) == ["erft"]


def test_the_placeholder_check_reports_a_cut_off_text_and_only_that(page):
    text = "Zoek op naam, klantnummer of plaats"
    font = "font: 13px sans-serif"
    page.set_content(f'<span style="{font}; white-space: pre">{text}</span>')
    width = page.locator("span").bounding_box()["width"]
    # Padding and a border as on .input-sm, and just enough room for the
    # text: Firefox leaves the padding out of an input's clientWidth, which
    # once made the check count it twice (2026-10-30).
    field = f"{font}; box-sizing: border-box; padding: 0 10px 0 38px; border: 1px solid"
    outside = 38 + 10 + 2  # padding left and right, two borders
    page.set_content(
        # Fits with 2 px to spare, and 10 px too narrow.
        f'<input style="{field}; width: {width + outside + 2}px" placeholder="{text}">'
        # A space more, to tell the two apart in the result.
        f'<input style="{field}; width: {width + outside - 10}px" placeholder="{text} ">'
    )
    assert page.evaluate(CUT_OFF_PLACEHOLDERS) == [f"{text} "]


def test_the_value_check_reports_a_squeezed_field_and_only_that(page):
    font = "font: 14px sans-serif; box-sizing: border-box; padding: 0 8px"
    value = "Telefoon en internet"
    page.set_content(
        "<main>"
        f'<input name="squeezed" style="{font}; width: 70px" value="{value}">'
        f'<input name="wide" style="{font}; width: 300px" value="{value}">'
        f'<input name="short" style="{font}; width: 50px" value="3">'
        # A long value in a wide field scrolls, as in any field.
        f'<input name="long" style="{font}; width: 300px" value="{value * 4}">'
        "</main>"
    )
    assert page.evaluate(SQUEEZED_VALUES) == ["squeezed"]


def test_the_field_check_reports_an_empty_field_you_cannot_see_and_only_that(page):
    quiet = "border: 1px solid transparent; background: transparent"
    page.set_content(
        "<main>"
        f'<input name="invisible" style="{quiet}">'
        f'<input name="placeholder" style="{quiet}" placeholder="Aantal">'
        f'<input name="filled" style="{quiet}" value="2">'
        '<input name="border" style="border: 1px solid #ccc; background: transparent">'
        f'<textarea name="quiet-textarea" style="{quiet}"></textarea>'
        "</main>"
    )
    assert sorted(page.evaluate(INVISIBLE_FIELDS)) == ["invisible", "quiet-textarea"]


def test_the_zoom_check_reports_a_field_smaller_than_16px_and_only_that(page):
    page.set_content(
        "<main>"
        '<input name="small" style="font-size: 15px">'
        '<input name="big" style="font-size: 16px">'
        '<select name="small-select" style="font-size: 13px"><option>a</option></select>'
        '<input type="checkbox" name="box" style="font-size: 10px">'
        '<input name="hidden" style="font-size: 10px; display: none">'
        "</main>"
    )
    assert sorted(page.evaluate(ZOOMING_FIELDS)) == ["small", "small-select"]


def test_the_tab_check_reports_a_row_that_cuts_tabs_off_and_not_one_that_breaks(page):
    tabs = '<a class="tab">Alle</a><a class="tab">Concepten</a><a class="tab">Creditnota\'s</a>'
    style = "<style>.tab { white-space: nowrap; padding: 0 20px; font: 16px sans-serif }</style>"
    row = "display: flex; width: 200px"
    # Scrolling sideways with a hidden scrollbar, as .tabs once did.
    page.set_content(f'{style}<nav class="tabs" style="{row}; overflow-x: auto">{tabs}</nav>')
    assert page.evaluate(CUT_OFF_TABS) != []
    # The same tabs breaking onto a next line, as .tabs does now.
    page.set_content(f'{style}<nav class="tabs" style="{row}; flex-wrap: wrap">{tabs}</nav>')
    assert page.evaluate(CUT_OFF_TABS) == []


def test_the_edge_check_reports_tabs_against_a_card_s_top_and_not_with_room(page):
    tabs = '<a class="tab">Alle</a><a class="tab">Concepten</a>'
    card = "border: 1px solid #999"
    page.set_content(
        f'<section class="card" style="{card}"><nav class="tabs">{tabs}</nav></section>'
    )
    assert page.evaluate(TABS_AGAINST_THE_EDGE) == ["Alle", "Concepten"]
    roomy = '<nav class="tabs" style="padding-top: 16px">'
    page.set_content(f'<section class="card" style="{card}">{roomy}{tabs}</nav></section>')
    assert page.evaluate(TABS_AGAINST_THE_EDGE) == []
    # Without an edge (a list card on a wide screen) the tabs may start at the top.
    no_edge = '<section class="card" style="border: 1px solid transparent">'
    page.set_content(f'{no_edge}<nav class="tabs">{tabs}</nav></section>')
    assert page.evaluate(TABS_AGAINST_THE_EDGE) == []


# The Feedback button floats over the page. On a page shorter than the
# window the action bar is not at the bottom of the window (the footer is
# below it), and the button lay on "Opslaan": you couldn't click it (#280).
# Nothing you can press in the action bar is under the button, at the top of
# the page and at its end.
# Two cells of one row on the same spot: stacked on a phone, the price of an
# article lay over Bewerken, because both took the right-hand column
# (BUGS-BY-HAND.md, 2026-11-28).
CELLS_OVER_EACH_OTHER = """() => {
    const problems = [];
    for (const row of document.querySelectorAll('.table tr')) {
        const boxes = [...row.children]
            .map(cell => [cell, cell.getBoundingClientRect()])
            .filter(([, box]) => box.width > 0 && box.height > 0);
        for (let i = 0; i < boxes.length; i++) {
            for (let j = i + 1; j < boxes.length; j++) {
                const [a, b] = [boxes[i][1], boxes[j][1]];
                // 1px slack: positions are fractions and round differently.
                const across = Math.min(a.right, b.right) - Math.max(a.left, b.left);
                const down = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
                if (across > 1 && down > 1) {
                    problems.push(boxes[i][0].textContent.trim().slice(0, 30));
                }
            }
        }
    }
    return problems;
}"""


def test_the_cell_check_reports_two_cells_on_one_spot_and_only_that(page):
    grid = "display: grid; grid-template-columns: 100px 100px"
    page.set_content(
        '<table class="table"><tbody>'
        f'<tr style="{grid}"><td>apart</td><td>ook apart</td></tr>'
        f'<tr style="{grid}"><td style="grid-column: 2; grid-row: 1">erover</td>'
        '<td style="grid-column: 2; grid-row: 1">eronder</td></tr>'
        "</tbody></table>"
    )
    assert page.evaluate(CELLS_OVER_EACH_OTHER) == ["erover"]


UNDER_THE_FEEDBACK_BUTTON = """async () => {
    const button = document.getElementById('feedback-knop');
    if (!button || !button.checkVisibility()) return [];
    const covered = () => {
        const over = button.getBoundingClientRect();
        return [...document.querySelectorAll('.actionbar :is(a, button, input, select)')]
            .filter(el => {
                if (!el.checkVisibility()) return false;
                const box = el.getBoundingClientRect();
                return box.width > 0 && box.left < over.right && box.right > over.left
                    && box.top < over.bottom && box.bottom > over.top;
            })
            .map(el => (el.innerText || el.getAttribute('aria-label') || el.name || '').trim());
    };
    if (!document.querySelector('.actionbar')) return [];
    // feedback.js moves the button after a scroll, and it gets there a few
    // frames later (the tests reduce motion: a transition of 1 ms).
    const frame = () => new Promise(done => requestAnimationFrame(done));
    const settled = async () => { await frame(); await frame(); await frame(); };
    await settled();
    const found = covered();
    window.scrollTo(0, document.documentElement.scrollHeight);
    await settled();
    found.push(...covered());
    window.scrollTo(0, 0);
    await settled();
    return found;
}"""


# One test per language and width, not one per width: each visits every
# page, and six shorter tests spread over the cores (pytest -n auto) where
# three long ones kept the gate waiting for the last.
@pytest.mark.parametrize("language", ["nl", "en"])
@pytest.mark.parametrize("width", WIDTHS)
def test_every_page_in_both_languages_has_no_known_kind_of_ui_bug(app, history, width, language):
    app.set_viewport_size({"width": width, "height": 800})
    # First the pages: _pages() reads in a bank statement, whose texts
    # _data_texts() must then know.
    pages = _pages()
    check = _dutch_ui_texts() if language == "en" else []
    data = sorted(_data_texts(), key=len, reverse=True)
    found = []
    app.context.add_cookies([{"name": "django_language", "value": language, "url": app.base}])
    for path in pages:
        for problem in _problems_on(app, path, language, check, data):
            found.append(f"{language} {path} @ {width}px — {problem}")
    assert found == [], "\n".join(found)


@pytest.mark.parametrize("width", WIDTHS)
def test_the_backup_and_update_pages_on_docker_have_no_known_kind_of_ui_bug(
    app, history, width, settings, tmp_path, monkeypatch
):
    from huismus.core import auto_backups, updates

    # A folder linked in and a backup in it (SPEC.md M15), so all shows.
    settings.DESKTOP = False
    linked = tmp_path / "backups"
    linked.mkdir()
    monkeypatch.setattr(auto_backups, "LINKED_FOLDER", linked)
    monkeypatch.setattr(auto_backups, "MOUNTINFO", tmp_path / "geen-proc")
    auto_backups.choose_folder(linked)
    auto_backups.make_backup()
    # A newer version with another X.Y, so the notice and the longest
    # instructions on Updates show (core.update_views._docker).
    updates.update_status(
        available={
            "version": "99.0.0",
            "page_url": "https://github.com/codebyarne/huismus/releases/tag/v99.0.0",
            "asset_url": "",
            "asset_name": "",
            "sha256": "",
        }
    )
    app.set_viewport_size({"width": width, "height": 800})
    dutch = _dutch_ui_texts()
    data = sorted([*_data_texts(), str(tmp_path)], key=len, reverse=True)
    found = []
    for language in ["nl", "en"]:
        app.context.add_cookies([{"name": "django_language", "value": language, "url": app.base}])
        for path in [
            "/",
            "/instellingen/",
            "/instellingen/back-ups/",
            "/instellingen/back-ups/map/",
            "/instellingen/back-ups/terugzetten/",
            "/instellingen/updates/",
        ]:
            check = dutch if language == "en" else []
            for problem in _problems_on(app, path, language, check, data):
                found.append(f"{language} {path} @ {width}px — {problem}")
    assert found == [], "\n".join(found)


@pytest.mark.parametrize("width", WIDTHS)
def test_the_backup_pages_with_a_cloud_have_no_known_kind_of_ui_bug(
    app, history, width, monkeypatch
):
    from huismus.core import cloud_backups
    from tests.cloud_fakes import ADDRESS, PASSWORD, USERNAME, FakeWebDAV

    # WebDAV linked, the code saved and a backup there (SPEC.md M15 step 2).
    dav = FakeWebDAV()
    dav.install(monkeypatch)
    cloud_backups.link_webdav(ADDRESS, USERNAME, PASSWORD)
    cloud_backups.new_code()
    cloud_backups.confirm_code()
    cloud_backups.upload_backup()
    app.set_viewport_size({"width": width, "height": 800})
    dutch = _dutch_ui_texts()
    data = sorted([*_data_texts(), ADDRESS.rstrip("/")], key=len, reverse=True)
    found = []
    try:
        for language in ["nl", "en"]:
            app.context.add_cookies(
                [{"name": "django_language", "value": language, "url": app.base}]
            )
            for path in [
                "/instellingen/back-ups/",
                "/instellingen/back-ups/herstelcode/",
                "/instellingen/back-ups/terugzetten/",
                "/instellingen/back-ups/webdav/",
                "/instellingen/back-ups/webdav/?opnieuw",
            ]:
                check = dutch if language == "en" else []
                for problem in _problems_on(app, path, language, check, data):
                    found.append(f"{language} {path} @ {width}px — {problem}")
    finally:
        dav.close()
    assert found == [], "\n".join(found)


# Pages only the desktop app has (SPEC.md M11), and the ones that change
# there. With a backup folder, one backup and a newer version, so all show.
DESKTOP_PAGES = [
    "/",
    "/instellingen/",
    "/instellingen/back-ups/",
    "/instellingen/back-ups/map/",
    "/instellingen/back-ups/terugzetten/",
    "/instellingen/updates/",
    "/instellingen/updates/bijwerken/",
    "/instellingen/wachtwoord/",
    "/instellingen/ai-assistenten/",
]


@pytest.mark.parametrize("width", WIDTHS)
def test_the_desktop_app_s_pages_have_no_known_kind_of_ui_bug(
    app, history, width, settings, tmp_path, monkeypatch
):
    from huismus.assistants import key
    from huismus.core import auto_backups, updates

    # Connected, so the address and the full key show (SPEC.md M16).
    key.create()
    settings.DESKTOP = True
    settings.WINDOW_TOKEN = "window-token"
    app.context.add_cookies([{"name": "huismus_window", "value": "window-token", "url": app.base}])
    # Sync folders with paths as long as real ones: a long path must wrap,
    # not push the page sideways on a phone (found by verify-e2e).
    home = tmp_path / "Users" / "janedoewithaverylongname"
    icloud = home / "Library" / "Mobile Documents" / "com~apple~CloudDocs"
    icloud.mkdir(parents=True)
    (
        home
        / "Library"
        / "CloudStorage"
        / "GoogleDrive-jane.doe.with.a.long.name@example.org"
        / "My Drive"
    ).mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    auto_backups.choose_folder(icloud)
    auto_backups.make_backup()
    # A newer version found, so the update pages show it.
    updates.update_status(
        available={
            "version": "99.0.0",
            "page_url": "https://github.com/codebyarne/huismus/releases/tag/v99.0.0",
            "asset_url": "https://example.invalid/Huismus-99.0.0-macos.dmg",
            "asset_name": "Huismus-99.0.0-macos.dmg",
            "sha256": "ab" * 32,
        }
    )
    app.set_viewport_size({"width": width, "height": 800})
    dutch = _dutch_ui_texts()
    # The paths are this computer's, not text of the app.
    data = sorted([*_data_texts(), str(tmp_path)], key=len, reverse=True)
    found = []
    for language in ["nl", "en"]:
        app.context.add_cookies([{"name": "django_language", "value": language, "url": app.base}])
        for path in DESKTOP_PAGES:
            check = dutch if language == "en" else []
            for problem in _problems_on(app, path, language, check, data):
                found.append(f"{language} {path} @ {width}px — {problem}")
    assert found == [], "\n".join(found)


# The actions on a page (buttons and links) outside the navigation, which
# differs per width on purpose (sidebar vs. tab bar) and has its own test in
# test_walkthrough.py. An action counts as reachable when it is visible, or
# sits in a closed popover menu whose opening button is visible; that the
# menu then shows it is test_browser.py's job (test_on_a_phone_...).
ACTIONS_JS = """
() => {
  const nav = ".sidebar, .tabbar, .mtop, #plus-menu, #meer-menu";
  const visible = (el) => el.checkVisibility();
  const reachable = (el) => {
    if (visible(el)) return true;
    // Folded: the heading that opens it is there to press.
    const opens = el.closest("details:not([open])")?.querySelector("summary")
      ?? el.closest(".help-group")?.querySelector("label");
    if (opens) return visible(opens);
    const menu = el.closest("[popover]");
    if (!menu || menu.matches(":popover-open")) return false;
    return [...document.querySelectorAll(`[popovertarget="${menu.id}"]`)].some(visible);
  };
  // Moved into one of the phone's own menus counts as reachable: the overview's "Uitgave"
  // is in the + there (#189). Only those menus: any other link to the same place doesn't.
  const places = new Set([...document.querySelectorAll("#plus-menu a[href], #meer-menu a[href]")]
    .filter(reachable).map((el) => el.getAttribute("href")));
  const out = [];
  for (const el of document.querySelectorAll("a[href], button")) {
    if (el.closest(nav) || el.closest("dialog") || el.hasAttribute("popovertarget")) continue;
    // One line: a notice's link stands beside its text on a wide screen and runs on in it
    // on a phone: a line break in one and a space in the other.
    // textContent, not innerText: a tile that hides a line on a phone is still the same action.
    const text = el.getAttribute("aria-label") || el.textContent || "";
    const name = text.replace(/\s+/g, " ").trim();
    const where = el.getAttribute("href") || el.getAttribute("formaction") || "";
    out.push({
      key: `${name} ${where}`.trim(), visible: visible(el),
      reachable: reachable(el) || places.has(where),
    });
  }
  return out;
}
"""


def test_every_action_on_a_wide_screen_can_be_reached_on_a_narrow_one(app, history):
    """A narrow screen may move an action into a menu, never drop it."""
    found = []
    for path in _pages():
        app.set_viewport_size({"width": WIDTHS[-1], "height": 800})
        app.goto(app.base + path)
        wide = {a["key"] for a in app.evaluate(ACTIONS_JS) if a["visible"]}
        for width in WIDTHS[:-1]:
            app.set_viewport_size({"width": width, "height": 800})
            reachable = {a["key"] for a in app.evaluate(ACTIONS_JS) if a["reachable"]}
            for key in sorted(wide - reachable):
                found.append(f"{path} @ {width}px — onbereikbaar: {key!r}")
    assert found == [], "\n".join(found)


# Everything in the sidebar (its links, the "Nieuw" menu, the language
# switch, logging out), keyed by where it goes; and whether the same key is
# reachable in the phone's navigation (top bar, tab bar, its + and "Meer" menus).
NAVIGATION_JS = """
() => {
  const visible = (el) => el.checkVisibility();
  const reachable = (el) => {
    if (visible(el)) return true;
    const menu = el.closest("[popover]");
    if (!menu || menu.matches(":popover-open")) return false;
    return [...document.querySelectorAll(`[popovertarget="${menu.id}"]`)].some(visible);
  };
  // Where it goes: a link's href, a button's form action (plus its
  // name=value). Two nameless buttons posting to one URL would look alike.
  const key = (el) => {
    if (el.matches("a")) return el.getAttribute("href");
    const form = el.closest("form");
    const value = el.name ? ` ${el.name}=${el.value}` : "";
    return `${form ? form.getAttribute("action") : ""}${value}`;
  };
  const actions = (scope) => [...document.querySelectorAll(scope)].flatMap((root) =>
    [...root.querySelectorAll("a[href], button")].filter((el) => !el.hasAttribute("popovertarget"))
  );
  const phoneNav = ".mtop, .tabbar, #plus-menu, #meer-menu";
  const phone = new Set(actions(phoneNav).filter(reachable).map(key));
  return actions(".sidebar")
    .filter((el) => !phone.has(key(el)))
    .map((el) => `${(el.innerText || "").trim()} ${key(el)}`);
}
"""


def test_everything_in_the_sidebar_can_be_reached_on_a_phone(app, history):
    """The phone has no sidebar: its top bar, tab bar and its + and "Meer"
    menus must offer everything the sidebar does. The sub-items of Uitgaven
    are tabs above its pages, one tap on Uitgaven away."""
    app.set_viewport_size({"width": WIDTHS[0], "height": 800})
    app.goto(app.base + "/uitgaven/")
    tabs = app.locator(".sub-tabs a:visible").evaluate_all(
        "links => links.map((link) => link.getAttribute('href'))"
    )
    assert len(tabs) == 3
    found = []
    for path in _pages():
        app.goto(app.base + path)
        for missing in app.evaluate(NAVIGATION_JS):
            if missing.split()[-1] in tabs:
                continue
            found.append(f"{path} @ {WIDTHS[0]}px — niet op de telefoon: {missing!r}")
    assert found == [], "\n".join(found)
