# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""An investment made from expense lines (#124, product-owner agent
2026-12-19). The rules and their sources: docs/belastingregels.md,
section 9. Huismus doesn't decide what an investment is: the user does.

The cost is never typed: it is what the ledger books for the chosen lines
(ledger.journal.line_cost_cents), so it follows the expense."""

from typing import cast

from django import forms
from django.db import transaction
from django.utils.translation import gettext_lazy as _

from huismus.core.forms import EuroCentsField, HTML5DateInput
from huismus.ledger.journal import line_cost_cents

from .depreciation import MAX_PERCENT, MAX_PERCENT_GOODWILL, max_percent_exceeded
from .models import Asset, AssetKind, ExpenseLine

_BD = "https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/inkomstenbelasting_voor_ondernemers/"
# docs/belastingregels.md, section 9.
WHAT_IS_DEPRECIATION = _BD + "afschrijving/wat_is_afschrijven"
HOW_MUCH = _BD + "afschrijving/hoe_berekent_u_het_bedrag_van_de_afschrijving"
INVESTING = _BD + "investeren_in_bedrijfsmiddelen"
# "Koopt u een bedrijfsmiddel voor minder dan € 450? Dan mag u het bedrag
# in 1 keer aftrekken als kosten." (Investeren in bedrijfsmiddelen.)
ONCE_BELOW_CENTS = 450_00


def expense_cost_cents(expense, no_vat: bool) -> int:
    """What an expense's lines cost, as the ledger books them."""
    return sum(line_cost_cents(line, no_vat) for line in expense.lines.all())


def may_be_investment(expense, no_vat: bool) -> bool:
    """From € 450 on (without VAT where it is deducted) an expense may be
    an investment: below it the source says you may deduct it at once
    (section 9). Only then does the expense page offer it (owner,
    2026-12-19, after Moneybird's "Nieuw" list)."""
    return expense_cost_cents(expense, no_vat) >= ONCE_BELOW_CENTS


def free_lines(expense, asset: Asset | None):
    """The lines of `expense` that can be part of `asset`: not part of
    another investment (a line is in one at most)."""
    lines = expense.lines.all()
    if asset is not None and asset.pk:
        return lines.filter(asset__isnull=True) | lines.filter(asset=asset)
    return lines.filter(asset__isnull=True)


class AssetForm(forms.ModelForm):
    residual_cents = EuroCentsField(
        label=_("Restwaarde"), initial=0, help_text=_("Wat het aan het eind nog waard is.")
    )
    life_years = forms.IntegerField(
        label=_("Gebruiksduur in jaren"),
        min_value=1,
        max_value=100,
        help_text=_(
            "Hoe lang je het denkt te gebruiken, in hele jaren. "
            "Zonder restwaarde minstens 5 jaar, goodwill minstens 10."
        ),
    )
    lines = forms.ModelMultipleChoiceField(
        label=_("Hoort erbij"),
        queryset=ExpenseLine.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        help_text=_("Regels die samen één ding zijn, zoals een computer en zijn beeldscherm."),
    )

    class Meta:
        model = Asset
        fields = ["name", "kind", "in_use_from", "life_years", "residual_cents"]
        labels = {
            "name": _("Naam"),
            "kind": _("Soort"),
            "in_use_from": _("In gebruik vanaf"),
        }
        help_texts = {"in_use_from": _("Huismus rekent per maand, vanaf deze maand.")}
        widgets = {"in_use_from": HTML5DateInput()}

    def __init__(self, *args, line: ExpenseLine, no_vat: bool, **kwargs):
        super().__init__(*args, **kwargs)
        self.line, self.no_vat = line, no_vat
        # The clicked line is always part of it (shown checked and fixed);
        # the other free lines of the expense can be added.
        others = free_lines(line.expense, self.instance).exclude(pk=line.pk)
        lines_field = cast(forms.ModelMultipleChoiceField, self.fields["lines"])
        lines_field.queryset = others
        if not others.exists():
            del self.fields["lines"]
        elif not self.is_bound and self.instance.pk:
            self.initial["lines"] = list(self.instance.lines.exclude(pk=line.pk))

    def clicked_cost_cents(self) -> int:
        return line_cost_cents(self.line, self.no_vat)

    def line_rows(self):
        """Each other line to tick: its checkbox, the line and its cost."""
        for choice in self["lines"]:
            line = choice.data["value"].instance
            yield choice, line, line_cost_cents(line, self.no_vat)

    def chosen_lines(self) -> list[ExpenseLine]:
        extra = self.cleaned_data.get("lines") if "lines" in self.fields else None
        return [self.line, *(extra or [])]

    def cost_cents(self) -> int:
        """The cost of the chosen lines; before validating, of what is
        saved (or the clicked line alone)."""
        if hasattr(self, "cleaned_data"):
            lines = self.chosen_lines()
        elif self.instance.pk:
            lines = list(self.instance.lines.all())
        else:
            lines = [self.line]
        return sum(line_cost_cents(line, self.no_vat) for line in lines)

    def clean(self):
        cleaned = super().clean()
        residual, years = cleaned.get("residual_cents"), cleaned.get("life_years")
        cost = self.cost_cents()
        if residual is not None and (residual < 0 or residual >= cost):
            self.add_error(
                "residual_cents", _("De restwaarde moet lager zijn dan de aanschafwaarde.")
            )
        elif residual is not None and years:
            goodwill = cleaned.get("kind") == AssetKind.GOODWILL
            if max_percent_exceeded(cost, residual, years, goodwill=goodwill):
                self.add_error(
                    "life_years",
                    _(
                        "Per jaar mag het hoogstens %(percent)s%% van de aanschafwaarde zijn. "
                        "Kies meer jaren of een hogere restwaarde."
                    )
                    % {"percent": MAX_PERCENT_GOODWILL if goodwill else MAX_PERCENT},
                )
        return cleaned

    def save(self, commit=True):
        """Always saves (`commit` is ModelForm's): the investment and which
        lines are part of it go together."""
        with transaction.atomic():
            asset = super().save()
            asset.lines.exclude(pk__in=[line.pk for line in self.chosen_lines()]).update(asset=None)
            ExpenseLine.objects.filter(pk__in=[line.pk for line in self.chosen_lines()]).update(
                asset=asset
            )
        return asset
