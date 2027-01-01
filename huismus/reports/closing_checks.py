# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What to go over before closing a year (issue #407, design
ronde-110-aanvullen). Only a list: the year can be closed with something
on it still open."""

from dataclasses import dataclass
from datetime import date, timedelta

from django.db.models import Exists, OuterRef
from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from huismus.bank.models import BankTransaction
from huismus.business.models import OpeningBalance, StockCount
from huismus.core.models import Attachment
from huismus.documents.models import Document
from huismus.expenses.models import Expense
from huismus.ledger.stock import stock_at_start

from .balance_sheet import BalanceSheet, waiting_lines
from .filing import charges_vat
from .models import VatFiling


@dataclass
class Check:
    key: str
    title: str
    text: str
    # Where to finish it; empty when there is nothing left to do.
    url: str = ""

    @property
    def done(self) -> bool:
        return not self.url


def closing_checks(sheet: BalanceSheet, opening: OpeningBalance) -> list[Check]:
    checks = [
        _bank(sheet.last_day),
        _vat(sheet),
        _drafts(sheet.year),
        _receipts(sheet.year),
        _stock(sheet.year, opening),
    ]
    return [check for check in checks if check is not None]


def _bank(last_day: date) -> Check | None:
    """None without a statement: then there is nothing to process."""
    if not BankTransaction.objects.exists():
        return None
    title, waiting = _("Bankregels"), waiting_lines(last_day)
    count = waiting.count()
    if not count:
        return Check("bank", title, _("Alles is verwerkt."))
    text = ngettext(
        "%(count)s bankregel is nog niet verwerkt.",
        "%(count)s bankregels zijn nog niet verwerkt.",
        count,
    ) % {"count": count}
    only_skipped = not waiting.exclude(state=BankTransaction.State.SKIPPED).exists()
    return Check("bank", title, text, reverse("bank:skipped" if only_skipped else "bank:statement"))


def _vat(sheet: BalanceSheet) -> Check | None:
    """The first day no recorded return covers, from the day the balance
    sheet begins. None without a VAT return (KOR, or no VAT)."""
    if not charges_vat():
        return None
    title, day = _("Btw-aangiftes"), sheet.first_day
    filings = VatFiling.objects.filter(last_day__gte=day).order_by("first_day")
    for filing in filings:
        if filing.first_day <= day <= filing.last_day:
            day = filing.last_day + timedelta(days=1)
    if day > sheet.last_day:
        return Check("btw", title, _("Voor het hele jaar vastgelegd."))
    period = f"{day.year}-Q{(day.month + 2) // 3}"
    url = f"{reverse('reports:vat_return')}?periode={period}"
    return Check("btw", title, _("Nog niet voor het hele jaar vastgelegd."), url)


def _drafts(year: int) -> Check:
    count = Document.objects.filter(
        kind__in=("invoice", "credit_note"), status="draft", issue_date__year=year
    ).count()
    if not count:
        return Check("concepten", _("Concepten"), _("Er staat niets meer in concept."))
    text = ngettext(
        "%(count)s factuur van %(year)s staat nog in concept.",
        "%(count)s facturen van %(year)s staan nog in concept.",
        count,
    ) % {"count": count, "year": year}
    url = f"{reverse('documents:list')}?tab=concepten&jaar={year}"
    return Check("concepten", _("Concepten"), text, url)


def _receipts(year: int) -> Check:
    attached = Attachment.objects.filter(expense=OuterRef("pk"))
    count = Expense.objects.filter(~Exists(attached), date__year=year).count()
    if not count:
        return Check("bonnetjes", _("Bonnetjes"), _("Elke uitgave heeft een bonnetje."))
    text = ngettext(
        "%(count)s uitgave heeft geen bonnetje.",
        "%(count)s uitgaven hebben geen bonnetje.",
        count,
    ) % {"count": count}
    url = f"{reverse('expenses:list')}?bonnetje=geen&jaar={year}"
    return Check("bonnetjes", _("Bonnetjes"), text, url)


def _stock(year: int, opening: OpeningBalance) -> Check:
    if StockCount.objects.filter(year=year).exists():
        return Check("voorraad", _("Voorraad"), _("Ingevuld op 31 december."))
    if not stock_at_start(opening, year):
        return Check("voorraad", _("Voorraad"), _("Je hebt geen voorraad ingevuld."))
    text = _("Nog niet geteld op 31 december.")
    return Check("voorraad", _("Voorraad"), text, f"{reverse('reports:stock')}?jaar={year}")
