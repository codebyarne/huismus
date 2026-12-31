# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""<jaar> afsluiten and Heropenen (issue #407, design ronde-110-aanvullen)."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from huismus.business.models import OpeningBalance
from huismus.core.query_params import int_param

from .balance_sheet import compute_balance_sheet
from .closing import ClosingError, close_year
from .closing_checks import closing_checks
from .models import YearClosing


def _year(request) -> int:
    """The year that is over last, unless the address has another."""
    return int_param(request.GET, "jaar") or timezone.localdate().year - 1


def _balance_sheet_of(year: int):
    return redirect(f"{reverse('reports:balance_sheet')}?jaar={year}")


@login_required
def close(request):
    year, today = _year(request), timezone.localdate()
    if request.method == "POST":
        try:
            close_year(year, now=timezone.now(), today=today)
        except ClosingError as refusal:
            messages.error(request, str(refusal))
        else:
            messages.success(request, _("%(year)s is afgesloten.") % {"year": year})
        return _balance_sheet_of(year)
    opening = OpeningBalance.current()
    sheet = compute_balance_sheet(year) if year < today.year else None
    if sheet is None or opening is None or YearClosing.objects.filter(year=year).exists():
        return _balance_sheet_of(year)
    return render(
        request,
        "reports/close_year.html",
        {"year": year, "checks": closing_checks(sheet, opening)},
    )


@login_required
@require_POST
def reopen(request):
    year = _year(request)
    if YearClosing.objects.filter(year=year).delete()[0]:
        messages.success(request, _("%(year)s is weer open.") % {"year": year})
    return _balance_sheet_of(year)
