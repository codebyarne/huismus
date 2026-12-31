# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Je balans aanvullen (issue #110, design ronde-110-aanvullen): what
Huismus can't know from the invoices, expenses and the bank. The loans per
year, adding and changing one, and the stock, once a year. The opening
balance, the third of them, is in views.opening_balance."""

from datetime import date

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST

from huismus.bank.models import BankTransaction
from huismus.business.models import Loan, OpeningBalance, Settings, StockCount
from huismus.core.forms import EuroCentsField
from huismus.core.query_params import int_param
from huismus.ledger.loans import loan_years
from huismus.ledger.stock import stock_at_start

from .closing import closed_year_from

# Worked out again on the server while the user fills it in.
RECOUNT = {
    "hx-post": "",
    "hx-trigger": "change",
    "hx-target": "#verschil",
    "hx-select": "#verschil",
    "hx-swap": "outerHTML",
    "hx-vals": '{"reken": "1"}',
}


def _year(request) -> int:
    return int_param(request.GET, "jaar") or timezone.localdate().year


def _first_day(opening: OpeningBalance | None, year: int) -> date:
    """1 January, or the day the balance sheet begins in this year."""
    first = date(year, 1, 1)
    if opening is not None and opening.starts_on.year == year:
        return opening.starts_on
    return first


@login_required
def loans(request):
    """Leningen <jaar>: per loan what was owed, borrowed, paid back and paid
    in interest."""
    year = _year(request)
    first_day = _first_day(OpeningBalance.current(), year)
    return render(
        request,
        "reports/loans.html",
        {
            "years": loan_years(first_day, date(year, 12, 31)),
            "year": year,
            "first_day": first_day,
            "this_year": timezone.localdate().year,
        },
    )


def _closed_year_touched(form: "LoanForm") -> int | None:
    """The closed year (#407) a loan changes: one with a debt when the
    balance sheet began."""
    opening = OpeningBalance.current()
    if opening is None or not {"opening_cents", "long_term"} & set(form.changed_data):
        return None
    owed = form.cleaned_data["opening_cents"] or form.initial["opening_cents"]
    return closed_year_from(opening.starts_on.year) if owed else None


class LoanForm(forms.ModelForm):
    long_term = forms.TypedChoiceField(
        label=gettext_lazy("Looptijd"),
        choices=[
            ("ja", gettext_lazy("Langer dan een jaar")),
            ("nee", gettext_lazy("Een jaar of korter")),
        ],
        coerce=lambda answer: answer == "ja",
        help_text=gettext_lazy(
            "Daarmee zet Huismus hem bij de langlopende of de kortlopende schulden."
        ),
        widget=forms.Select(attrs={"class": "select"}),
    )

    class Meta:
        model = Loan
        fields = ["name", "lender", "long_term"]

    def __init__(self, *args, opening: OpeningBalance | None, **kwargs):
        super().__init__(*args, **kwargs)
        self.initial["long_term"] = "ja" if self.instance.long_term else "nee"
        if opening is not None:
            day = date_format(opening.starts_on, "j F Y")
            self.fields["opening_cents"] = EuroCentsField(
                label=_("Schuld op %(day)s") % {"day": day},
                help_text=_(
                    "Had je de lening al toen je balans begon? Vul in wat je toen nog "
                    "moest aflossen."
                ),
                required=False,
            )
            self.initial["opening_cents"] = self.instance.opening_cents

    def clean_opening_cents(self) -> int:
        cents = self.cleaned_data["opening_cents"] or 0
        if cents < 0:
            raise forms.ValidationError(_("Vul nul in, of een bedrag boven nul."))
        return cents

    def save(self, commit=True) -> Loan:
        self.instance.opening_cents = self.cleaned_data.get(
            "opening_cents", self.instance.opening_cents
        )
        return super().save(commit)


@login_required
def loan_add(request):
    """`regel`: the bank line to book on it next (bank.views.loan)."""
    return _loan_page(request, None)


@login_required
def loan_edit(request, pk):
    return _loan_page(request, get_object_or_404(Loan, pk=pk))


def _loan_page(request, loan: Loan | None):
    year = _year(request)
    line = BankTransaction.objects.filter(pk=int_param(request.GET, "regel") or 0).first()
    opening = OpeningBalance.current()
    form = LoanForm(request.POST or None, instance=loan, opening=opening)
    save = request.method == "POST" and form.is_valid()
    stop = _closed_year_touched(form) if save and "toch_opslaan" not in request.POST else None
    if save and stop is None:
        saved = form.save()
        messages.success(request, _("%(loan)s opgeslagen.") % {"loan": saved.name})
        if line is not None:
            return redirect(f"{reverse('bank:loan', args=[line.pk])}?lening={saved.pk}")
        return redirect(f"{reverse('reports:loans')}?jaar={year}")
    return render(
        request,
        "reports/loan.html",
        {
            "form": form,
            "loan": loan,
            "line": line,
            "closed_year": stop,
            "year": year,
            # A loan with lines stays: they'd have no place in the books.
            "can_delete": loan is not None and not loan.bank_lines.exists(),
            # Named in the dialog that asks before deleting.
            "delete_closed_year": closed_year_from(opening.starts_on.year)
            if opening is not None and loan is not None and loan.opening_cents
            else None,
        },
    )


@login_required
@require_POST
def loan_delete(request, pk):
    loan = get_object_or_404(Loan, pk=pk)
    if loan.bank_lines.exists():
        messages.error(request, _("Op deze lening staan nog bankregels. Draai die eerst terug."))
        return redirect("reports:loan_edit", pk=loan.pk)
    loan.delete()
    messages.success(request, _("%(loan)s verwijderd.") % {"loan": loan.name})
    return redirect("reports:loans")


class StockForm(forms.Form):
    start_cents = EuroCentsField(widget=forms.TextInput(attrs={"inputmode": "decimal", **RECOUNT}))
    end_cents = EuroCentsField(
        required=False, widget=forms.TextInput(attrs={"inputmode": "decimal", **RECOUNT})
    )

    def __init__(self, *args, opening: OpeningBalance, year: int, **kwargs):
        super().__init__(*args, **kwargs)
        self.opening, self.year = opening, year
        start, end = self.fields["start_cents"], self.fields["end_cents"]
        first_day = _first_day(opening, year)
        start.label = _("Voorraad op %(day)s") % {"day": date_format(first_day, "j F Y")}
        end.label = _("Voorraad op %(day)s") % {"day": date_format(date(year, 12, 31), "j F Y")}
        end.help_text = (
            _("Tel wat je nog hebt liggen en reken met wat je ervoor betaalde.")
            if Settings.load().no_vat
            else _("Tel wat je nog hebt liggen en reken met wat je ervoor betaalde, zonder btw.")
        )
        counted = StockCount.objects.filter(year=year).first()
        self.initial = {
            "start_cents": stock_at_start(opening, year),
            "end_cents": counted.cents if counted else None,
        }

    def clean(self):
        for name in ("start_cents", "end_cents"):
            if (self.cleaned_data.get(name) or 0) < 0:
                self.add_error(name, _("Vul nul in, of een bedrag boven nul."))
        return self.cleaned_data

    @property
    def change_cents(self) -> int | None:
        """More stock at the end of the year, or below zero less; None while
        an amount is missing."""
        if self.is_bound and not self.is_valid():
            return None
        source = self.cleaned_data if self.is_bound else self.initial
        start, end = source.get("start_cents"), source.get("end_cents")
        return None if start is None or end is None else end - start

    @property
    def less_cents(self) -> int:
        return -(self.change_cents or 0)

    def closed_year_touched(self) -> int | None:
        """The first closed year (#407) that saving changes. The stock on
        1 January is that of the end of last year."""
        if self.cleaned_data["start_cents"] != self.initial["start_cents"]:
            begins_here = self.opening.starts_on.year == self.year
            return closed_year_from(self.year if begins_here else self.year - 1)
        changed = self.cleaned_data["end_cents"] != self.initial["end_cents"]
        return closed_year_from(self.year) if changed else None

    def save(self) -> None:
        start, end = self.cleaned_data["start_cents"], self.cleaned_data["end_cents"]
        if start != self.initial["start_cents"]:
            if self.opening.starts_on.year == self.year:
                self.opening.stock_cents = start
                self.opening.save()
            else:
                # The stock on 1 January is that of the end of last year.
                StockCount.objects.update_or_create(year=self.year - 1, defaults={"cents": start})
        if end is None:
            StockCount.objects.filter(year=self.year).delete()
        else:
            StockCount.objects.update_or_create(year=self.year, defaults={"cents": end})


@login_required
def stock(request):
    """Voorraad <jaar>. Not for a year without a balance sheet, nor one
    that is still to come."""
    year = _year(request)
    opening = OpeningBalance.current()
    if opening is None or not opening.starts_on.year <= year <= timezone.localdate().year:
        return redirect(f"{reverse('reports:balance_sheet')}?jaar={year}")
    form = StockForm(request.POST or None, opening=opening, year=year)
    save = request.method == "POST" and "reken" not in request.POST and form.is_valid()
    confirmed = "toch_opslaan" in request.POST
    stop = form.closed_year_touched() if save and not confirmed else None
    if save and stop is None:
        form.save()
        messages.success(request, _("Voorraad opgeslagen."))
        return redirect(f"{reverse('reports:balance_sheet')}?jaar={year}")
    return render(request, "reports/stock.html", {"form": form, "year": year, "closed_year": stop})
