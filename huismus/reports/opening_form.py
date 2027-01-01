# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The form of the opening balance (issue #110): the day the balance sheet
begins, the bank per account and the VAT still to pay. It starts from what
Huismus knows on that day (ledger.opening) or what was filled in before."""

from datetime import date

from django import forms
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from huismus.business.models import OpeningBalance
from huismus.core.forms import EuroCentsField, HTML5DateInput
from huismus.ledger.journal import account_of_the_bank
from huismus.ledger.opening import Known, KnownBank, quarter_start

from .closing import closed_year_from

BANK_PREFIX = "bank_"
# Worked out again on the server while the user fills it in: JS never
# counts money (CLAUDE.md, hard rule 4).
RECOUNT = {
    "hx-post": "",
    "hx-trigger": "change",
    "hx-target": "#vermogen",
    "hx-select": "#vermogen",
    "hx-swap": "outerHTML",
    "hx-vals": '{"reken": "1"}',
}
# Another day has other amounts: the whole form.
OTHER_DAY = RECOUNT | {"hx-target": "#beginbalans", "hx-select": "#beginbalans"}


class DayForm(forms.Form):
    starts_on = forms.DateField(
        label=gettext_lazy("Je balans begint op"),
        widget=HTML5DateInput(attrs=OTHER_DAY),
    )

    def clean_starts_on(self) -> date:
        day = self.cleaned_data["starts_on"]
        # Not a slip like the year 26: the ledger can't look before year 1.
        if day.year < 1900:
            raise forms.ValidationError(_("Vul een jaar in met vier cijfers, zoals 2026."))
        if day > timezone.localdate():
            raise forms.ValidationError(_("Kies een dag die al geweest is, of vandaag."))
        return day


class OpeningBalanceForm(DayForm):
    def __init__(self, *args, known: Known, saved: OpeningBalance | None, asks_vat: bool, **kwargs):
        super().__init__(*args, **kwargs)
        self.known = known
        # What was filled in before counts for that day only.
        saved = saved if saved is not None and saved.starts_on == known.day else None
        self.initial["starts_on"] = known.day
        self.fields["starts_on"].help_text = _day_help(known)
        for bank in known.banks:
            self._amount(
                BANK_PREFIX + bank.iban,
                bank.name,
                _bank_help(bank, known.day),
                _filled_in(saved, bank) if saved else bank.cents,
            )
        if not known.banks:
            self._amount(
                "bank_cents",
                _("Bank"),
                _("Wat er aan het begin van die dag op je zakelijke rekening stond."),
                saved.bank_cents if saved else None,
            )
        if asks_vat or known.vat_cents or (saved and saved.vat_to_pay_cents):
            self._amount(
                "vat_to_pay_cents",
                _("Btw die je nog moest betalen"),
                _vat_help(known),
                saved.vat_to_pay_cents if saved else known.vat_cents,
            )

    def _amount(self, name: str, label: str, help_text: str, initial: int | None) -> None:
        self.fields[name] = EuroCentsField(
            label=label,
            help_text=help_text,
            widget=forms.TextInput(attrs={"inputmode": "decimal", **RECOUNT}),
        )
        self.initial[name] = initial

    def _cents(self, name: str) -> int:
        """The amount as typed, or as shown when nothing was sent yet."""
        source = self.cleaned_data if self.is_bound else self.initial
        return source.get(name) or 0

    @property
    def equity_cents(self) -> int | None:
        """None while an amount is empty or can't be read: no total rather
        than one that counts it as 0."""
        if self.is_bound and not self.is_valid():
            return None
        if not self.is_bound and any(self.initial[name] is None for name in self.fields):
            return None
        banks = sum(self._cents(name) for name in self.fields if name.startswith(BANK_PREFIX))
        return self.known.equity_cents(banks, self._cents("vat_to_pay_cents"))

    def _values(self) -> dict:
        return {
            "starts_on": self.cleaned_data["starts_on"],
            "banks": {
                bank.iban: self.cleaned_data[BANK_PREFIX + bank.iban] for bank in self.known.banks
            },
            # One amount for the whole bank, only while Huismus knows no
            # account: from the first statement on it is asked per account,
            # and this is 0.
            "bank_cents": self.cleaned_data.get("bank_cents") or 0,
            "vat_to_pay_cents": self.cleaned_data.get("vat_to_pay_cents") or 0,
        }

    def _is_unchanged(self, before: OpeningBalance | None) -> bool:
        """The same day and the same amounts as shown. One amount for the
        whole bank may be shown per account since the first statement: that
        is the same money (account_of_the_bank)."""
        same_day = before is not None and before.starts_on == self.cleaned_data["starts_on"]
        return same_day and not self.has_changed()

    def closed_year_touched(self) -> int | None:
        """The first closed year (#407) that saving changes."""
        before = OpeningBalance.current()
        if before is None or self._is_unchanged(before):
            return None
        return closed_year_from(min(before.starts_on, self.cleaned_data["starts_on"]).year)

    def save(self) -> OpeningBalance:
        opening = OpeningBalance.current() or OpeningBalance()
        if opening.pk and self._is_unchanged(opening):
            return opening
        for name, value in self._values().items():
            setattr(opening, name, value)
        opening.save()
        return opening


def _filled_in(saved: OpeningBalance, bank: KnownBank) -> int | None:
    """What the user filled in for this account before, also when that was
    one amount for the whole bank, before the first statement."""
    if bank.iban == account_of_the_bank(saved):
        return saved.bank_cents
    return saved.banks.get(bank.iban, bank.cents)


def _long(day: date) -> str:
    return date_format(day, "j F Y")


def _day_help(known: Known) -> str:
    firsts = [b.first_statement_on for b in known.banks if b.first_statement_on]
    if not firsts:
        return _("Kies een dag waarvan je weet wat er op je bank stond, zoals 1 januari.")
    return _("Je eerste bankafschrift begint op %(day)s.") % {"day": _long(min(firsts))}


def _bank_help(bank: KnownBank, day: date) -> str:
    if bank.cents is not None:
        return _("Uit je afschrift.")
    if bank.first_statement_on:
        return _(
            "Je eerste afschrift van deze rekening begint op %(first)s. "
            "Vul in wat er op %(day)s op stond."
        ) % {"first": _long(bank.first_statement_on), "day": _long(day)}
    return _("Vul in wat er op %(day)s op stond.") % {"day": _long(day)}


def _vat_help(known: Known) -> str:
    if quarter_start(known.day) == known.day:
        since = known.vat_since
        return _(
            "Je btw over het %(quarter)se kwartaal van %(year)s, zoals Huismus die telt. "
            "Had je hem al betaald? Vul dan 0 in. Kreeg je nog btw terug? Zet er dan een min voor."
        ) % {"quarter": (since.month - 1) // 3 + 1, "year": since.year}
    return _(
        "Je btw vanaf %(since)s, zoals Huismus die telt. Had je een deel al betaald? "
        "Haal dat er dan af. Kreeg je nog btw terug? Zet er dan een min voor."
    ) % {"since": _long(known.vat_since)}
