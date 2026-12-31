# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The page Investering (#124, design ronde-124-investeringen): one or
more lines of an expense as an investment, and "Geen investering meer"."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_POST

from huismus.business.models import Settings
from huismus.reports.closing import closed_year_of

from . import assets
from .models import Asset, Expense, ExpenseLine


@login_required
def asset_edit(request, pk, line_pk):
    """The investment of a line: a new one, or the one it is part of. Main
    device only (devices.viewer_routes): a viewer sees it on the expense."""
    expense = get_object_or_404(Expense, pk=pk)
    line = get_object_or_404(ExpenseLine, pk=line_pk, expense=expense)
    asset = line.asset or Asset(
        expense=expense,
        name=(line.description or expense.description or expense.supplier)[:200],
        in_use_from=expense.date,
    )
    no_vat = Settings.load().no_vat
    form = assets.AssetForm(request.POST or None, instance=asset, line=line, no_vat=no_vat)
    save = request.method == "POST" and form.is_valid()
    stop = None
    if save and "toch_opslaan" not in request.POST and (form.has_changed() or asset.pk is None):
        # From the purchase on its costs are spread over other years (#407).
        stop = closed_year_of(expense.date)
    if save and stop is None:
        form.save()
        messages.success(request, _("Investering bewaard."))
        return redirect("expenses:edit", pk=expense.pk)
    cost = form.cost_cents()
    return render(
        request,
        "expenses/asset.html",
        {
            "expense": expense,
            "line": line,
            "form": form,
            "closed_year": stop,
            "cost_cents": cost,
            "with_vat": no_vat,
            "below_once": cost < assets.ONCE_BELOW_CENTS,
            "what_is_url": assets.WHAT_IS_DEPRECIATION,
            "how_much_url": assets.HOW_MUCH,
            "investing_url": assets.INVESTING,
        },
    )


@login_required
@require_POST
def asset_delete(request, pk, asset_pk):
    """Geen investering meer: its lines count as costs again."""
    asset = get_object_or_404(Asset, pk=asset_pk, expense_id=pk)
    asset.delete()
    messages.success(request, _("Geen investering meer. De regels tellen weer als kosten."))
    return redirect("expenses:edit", pk=pk)
