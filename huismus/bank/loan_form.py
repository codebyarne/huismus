# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bank › Lening (issue #110, design ronde-110-aanvullen): which loan a bank
line is of, and how much of a payment is interest."""

from django import forms
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from huismus.business.models import Loan, OpeningBalance
from huismus.core.forms import EuroCentsField
from huismus.ledger.loans import owed_now

from .models import BankTransaction

# Worked out again on the server while the user fills it in: JS never
# counts money (CLAUDE.md, hard rule 4).
RECOUNT = {
    "hx-post": "",
    "hx-trigger": "change",
    "hx-target": "#aflossing",
    "hx-select": "#aflossing",
    "hx-swap": "outerHTML",
    "hx-vals": '{"reken": "1"}',
}


class LoanLineForm(forms.Form):
    loan = forms.ModelChoiceField(
        queryset=Loan.objects.all(),
        label=gettext_lazy("Lening"),
        empty_label=None,
        widget=forms.Select(attrs={"class": "select", **RECOUNT}),
    )
    interest_cents = EuroCentsField(
        label=gettext_lazy("Waarvan rente"),
        required=False,
        help_text=gettext_lazy(
            "Dat staat op het overzicht van wie je het geld leende. De rente komt in Winst en "
            "verlies, de rest gaat van je schuld af."
        ),
        widget=forms.TextInput(attrs={"inputmode": "decimal", **RECOUNT}),
    )

    def __init__(self, *args, line: BankTransaction, chosen: Loan | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.line = line
        self.initial["loan"] = chosen or Loan.objects.first()
        if line.is_outgoing:
            self.initial["interest_cents"] = 0
        else:
            del self.fields["interest_cents"]

    def clean_interest_cents(self) -> int:
        cents = self.cleaned_data["interest_cents"] or 0
        if cents < 0:
            raise forms.ValidationError(_("Vul nul in, of een bedrag boven nul."))
        if cents > self.line.gross_cents:
            raise forms.ValidationError(_("De rente kan niet meer zijn dan je betaalde."))
        return cents

    @property
    def interest(self) -> int:
        if not self.is_bound:
            return 0
        return self.cleaned_data.get("interest_cents") or 0

    @property
    def change_cents(self) -> int | None:
        """Borrowed or paid back with this line, without a sign; None while
        something can't be read."""
        if self.is_bound and not self.is_valid():
            return None
        return self.line.gross_cents - self.interest

    @property
    def owed_after_cents(self) -> int | None:
        change = self.change_cents
        loan = self.cleaned_data["loan"] if self.is_bound and change is not None else None
        loan = loan or self.initial["loan"]
        if change is None or loan is None:
            return None
        opening = OpeningBalance.current()
        if opening is not None and self.line.booked_on < opening.starts_on:
            # In the debt filled in for that day already (ledger.loans).
            return owed_now(loan)
        return owed_now(loan) + (-change if self.line.is_outgoing else change)
