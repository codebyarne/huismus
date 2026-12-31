# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_POST

from huismus.business.kor_limit import kor_limit_status
from huismus.business.models import Loan, OpeningBalance, Settings, StockCount
from huismus.core.csv_files import Amount, csv_response
from huismus.core.query_params import int_param
from huismus.devices import identity as device_identity
from huismus.documents.models import Document
from huismus.expenses.assets import HOW_MUCH
from huismus.expenses.models import Expense
from huismus.ledger.opening import known_on, suggested_day
from huismus.mileage.listing import year_mileage
from huismus.mileage.trips import DEDUCTION_SOURCE
from huismus.overview.profile import profile

from . import closing as year_closing
from .assets import candidates, compute_asset_schedule
from .balance_sheet import BalanceSheet, compute_balance_sheet
from .closing import closed_year_from, closed_year_of
from .filing import (
    FilingError,
    changed_filings,
    charges_vat,
    differences,
    file_return,
    filing_for,
    overlapping_filing,
    undo_filing,
)
from .icp import compute_icp
from .icp_csv import header as icp_header
from .icp_csv import rows as icp_rows
from .models import VatPayment, YearClosing
from .opening_form import DayForm, OpeningBalanceForm
from .periods import MONTH, QUARTER, YEAR, Period, period_name
from .profit_and_loss import compute_profit_and_loss
from .vat_payment import VatPaymentForm, payment_card
from .vat_return import EXEMPT_NOTE, KOR_NOTE, NOT_COUNTED_TITLES, compute_vat_return
from .vat_return_csv import header as vat_return_header
from .vat_return_csv import rows as vat_return_rows
from .year_overview import CHART_STEPS, chart_step, compute_year_overview

# What the ICP page says instead of figures (huismus-intern/besluiten.md,
# 2026-11-28, "Plan Opgaaf ICP" and "Opgaaf ICP (#168)"): only what Huismus
# does, nothing about whether a return is due; the source for that is
# missing (docs/belastingregels.md).
KOR_NOTE_ICP = _(
    "De KOR staat aan. Dan telt Huismus geen btw, dus dit overzicht heeft geen bedragen. "
    "Of je een opgaaf ICP moet doen, lees je bij de Belastingdienst."
)
EXEMPT_NOTE_ICP = _(
    "Je rekent geen btw. Dan telt Huismus geen btw, dus dit overzicht heeft geen bedragen. "
    "Of je een opgaaf ICP moet doen, lees je bij de Belastingdienst."
)


def _requested_year(request) -> int:
    return int_param(request.GET, "jaar", timezone.localdate().year)


@login_required
def year_overview(request):
    year = _requested_year(request)
    overview = compute_year_overview(year)

    # Per-quarter bar chart: bar heights as whole percentages of the axis
    # (a negative quarter, more credited than invoiced, draws as empty).
    highest = max(
        [q.revenue_cents for q in overview.quarters] + [q.expenses_cents for q in overview.quarters]
    )
    step = chart_step(highest)
    axis_cents = step * CHART_STEPS

    def percent(cents):
        return max(0, cents) * 100 // axis_cents

    bars = [
        {
            "quarter": q,
            "revenue_percent": percent(q.revenue_cents),
            "expenses_percent": percent(q.expenses_cents),
        }
        for q in overview.quarters
    ]
    ticks = [step * n for n in range(CHART_STEPS, -1, -1)]

    # Horizontal bars per category, relative to the largest category.
    largest = max((c.amount_cents for c in overview.by_category), default=0)
    categories = [
        {"category": c, "percent": c.amount_cents * 100 // largest if largest else 0}
        for c in overview.by_category
    ]

    invoices = Document.objects.filter(status="issued", issue_date__year=year)
    return render(
        request,
        "reports/year_overview.html",
        {
            "overview": overview,
            "year": year,
            "this_year": timezone.localdate().year,
            # None while the KOR is off: then there is no card. The limit set
            # now, also for earlier years (no history is kept).
            "kor_limit": kor_limit_status(year),
            "bars": bars,
            "ticks": ticks,
            "categories": categories,
            "invoice_count": invoices.filter(kind="invoice").count(),
            "credit_note_count": invoices.filter(kind="credit_note").count(),
            "expense_count": Expense.objects.filter(date__year=year).count(),
            "show_icp": profile().shows_icp,
            # Kilometers (#125): the distance, the trips, and what you may
            # deduct as information, never in the profit.
            "mileage": year_mileage(year),
            "deduction_source": DEDUCTION_SOURCE,
        },
    )


@login_required
def year_overview_csv(request):
    year = _requested_year(request)
    overview = compute_year_overview(year)
    lines = [(f"Q{quarter.quarter}", quarter) for quarter in overview.quarters]
    lines.append((_("totaal"), overview))
    # Without the KOR: costs without VAT and a column with the input VAT,
    # as on the page (SPEC.md M21, part 3).
    if overview.shows_input_vat:
        header = [_("kwartaal"), _("omzet"), _("kosten zonder btw"), _("voorbelasting"), _("winst")]
        rows = [
            [
                label,
                Amount(totals.revenue_cents),
                Amount(totals.expenses_cents),
                Amount(totals.input_vat_cents),
                Amount(totals.profit_cents),
            ]
            for label, totals in lines
        ]
    else:
        header = [_("kwartaal"), _("omzet"), _("kosten"), _("winst")]
        rows = [
            [
                label,
                Amount(totals.revenue_cents),
                Amount(totals.expenses_cents),
                Amount(totals.profit_cents),
            ]
            for label, totals in lines
        ]
    return csv_response(f"jaaroverzicht-{year}.csv", header, rows)


def _profit_and_loss_context(year: int) -> dict:
    """What the page and its PDF both show (SPEC.md M28)."""
    settings = Settings.load()
    return {
        "statement": compute_profit_and_loss(year),
        "year": year,
        "kor_enabled": settings.kor_enabled,
    }


@login_required
def profit_and_loss(request):
    year = _requested_year(request)
    context = _profit_and_loss_context(year)
    context["this_year"] = timezone.localdate().year
    context["show_icp"] = profile().shows_icp
    return render(request, "reports/profit_and_loss.html", context)


@login_required
def profit_and_loss_pdf(request):
    """A report, not an issued document: the business name and KvK number
    are today's settings, and the language is the user's (SPEC.md M28)."""
    year = _requested_year(request)
    context = _profit_and_loss_context(year)
    return _report_pdf(request, "pdf/profit_and_loss.html", context, f"winst-en-verlies-{year}.pdf")


def _report_pdf(request, template: str, context: dict, filename: str) -> HttpResponse:
    context["business"] = Settings.load()
    context["made_on"] = timezone.localdate()
    # No base_url: the template loads no files, its CSS is inline.
    html = render_to_string(template, context, request=request)
    # Imported here: the app for iPhone and iPad has no WeasyPrint (core/abilities.py).
    from weasyprint import HTML

    response = HttpResponse(HTML(string=html).write_pdf(), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@login_required
def profit_and_loss_csv(request):
    year = _requested_year(request)
    statement = compute_profit_and_loss(year)
    revenue, costs = _("Opbrengsten"), _("Bedrijfskosten")
    rows = [[revenue, _("Omzet"), Amount(statement.revenue_cents)]]
    if statement.depreciation_cents:
        depreciation = _("Afschrijvingen")
        rows.append([depreciation, depreciation, Amount(statement.depreciation_cents)])
    if statement.stock_change_cents:
        change = Amount(statement.stock_change_cents)
        rows.append([_("Voorraad"), _("Verandering van je voorraad"), change])
    rows += [[costs, line.name, Amount(line.amount_cents)] for line in statement.cost_lines]
    # Its own heading, so adding up a heading in a spreadsheet never counts
    # the costs twice.
    rows.append([_("Totaal bedrijfskosten"), statement.costs_label, Amount(statement.costs_cents)])
    if statement.interest_cents:
        interest = Amount(statement.interest_cents)
        rows.append([_("Financiële baten en lasten"), _("Rente op leningen"), interest])
    rows.append([_("Winst"), "", Amount(statement.profit_cents)])
    header = [_("rubriek"), _("regel"), _("bedrag")]
    return csv_response(f"winst-en-verlies-{year}.csv", header, rows)


def _balance_sheet_context(year: int) -> dict:
    """What the page and the PDF of the annual accounts both show."""
    return {"sheet": compute_balance_sheet(year), "year": year}


@login_required
def balance_sheet(request):
    """Rapporten › Balans (#110, design ronde-110-balans). Without an opening
    balance it asks for one; a year before it has no balance sheet."""
    year = _requested_year(request)
    context = _balance_sheet_context(year)
    context["opening"] = OpeningBalance.current()
    context["loan_count"] = Loan.objects.count()
    context["stock_filled_in"] = StockCount.objects.filter(year=year).exists()
    closing = YearClosing.objects.filter(year=year).first()
    context["closing"] = closing
    context["closing_differences"] = (
        year_closing.differences(closing, context["sheet"]) if closing is not None else []
    )
    context["can_open"] = not device_identity.is_viewer()
    context["this_year"] = timezone.localdate().year
    context["show_icp"] = profile().shows_icp
    return render(request, "reports/balance_sheet.html", context)


@login_required
def opening_balance(request):
    """Beginbalans: filled in once, changed any time. `reken` only counts
    again (HTMX, while filling in); another day than the form was made for
    gives the amounts of that day first, before anything is saved."""
    saved = OpeningBalance.current()
    year = _requested_year(request)
    day = saved.starts_on if saved else suggested_day(year)
    same_day = True
    if request.method == "POST":
        typed = DayForm(request.POST)
        # The day the amounts in the form are of.
        shown = DayForm({"starts_on": request.POST.get("voor")})
        if typed.is_valid():
            day = typed.cleaned_data["starts_on"]
            same_day = shown.is_valid() and shown.cleaned_data["starts_on"] == day
        elif shown.is_valid():
            day = shown.cleaned_data["starts_on"]
    form = OpeningBalanceForm(
        request.POST if request.method == "POST" and same_day else None,
        known=known_on(day),
        saved=saved,
        asks_vat=charges_vat(),
    )
    only_count = "reken" in request.POST
    save = request.method == "POST" and same_day and not only_count and form.is_valid()
    # What the balance sheet begins with goes on in every year after it.
    stop = closed_year_from(day.year) if save and "toch_opslaan" not in request.POST else None
    if save and stop is None:
        opening = form.save()
        messages.success(request, _("Beginbalans opgeslagen."))
        # The year asked for, unless it is over before the balance begins.
        year = max(year, opening.starts_on.year)
        return redirect(f"{reverse('reports:balance_sheet')}?jaar={year}")
    return render(
        request,
        "reports/opening_balance.html",
        {
            "form": form,
            "known": form.known,
            "closed_year": stop,
            "year": year,
            "day_changed": request.method == "POST" and not same_day and not only_count,
        },
    )


@login_required
def balance_sheet_csv(request):
    year = _requested_year(request)
    sheet = compute_balance_sheet(year)
    if sheet is None:
        return redirect(f"{reverse('reports:balance_sheet')}?jaar={year}")
    header = [
        _("kant"),
        _("rubriek"),
        _("regel"),
        _("rgs-code"),
        sheet.first_day.isoformat(),
        sheet.last_day.isoformat(),
    ]
    return csv_response(f"balans-{year}.csv", header, _balance_sheet_rows(sheet))


def _balance_sheet_rows(sheet: BalanceSheet) -> list[list]:
    """The rows as on the page, with the RGS code of each. The result and
    private money have no amount on the first day."""

    def heading_rows(side, headings):
        return [
            [side, h.name, row.name, row.rgs, _amount(row.start_cents), _amount(row.end_cents)]
            for h in headings
            for row in h.rows
        ]

    assets, liabilities, equity = _("Activa"), _("Passiva"), _("Ondernemingsvermogen")
    start, end = Amount(sheet.assets_start_cents), Amount(sheet.assets_end_cents)
    return [
        *heading_rows(assets, sheet.assets),
        [assets, _("Totaal activa"), "", "", start, end],
        [
            liabilities,
            equity,
            _("Stand op %(day)s") % {"day": date_format(sheet.first_day, "j F")},
            "BEivKapOnd",
            Amount(sheet.equity_start_cents),
            Amount(sheet.equity_start_cents),
        ],
        *(
            [liabilities, equity, row.name, row.rgs, "", _amount(row.end_cents)]
            for row in sheet.equity_changes
        ),
        [
            liabilities,
            equity,
            _("Stand op %(day)s") % {"day": date_format(sheet.last_day, "j F")},
            "BEivKapOnd",
            "",
            Amount(sheet.equity_end_cents),
        ],
        *heading_rows(liabilities, sheet.liabilities),
        [liabilities, _("Totaal passiva"), "", "", start, end],
    ]


def _amount(cents: int | None):
    return Amount(cents) if cents is not None else ""


@login_required
def annual_accounts_pdf(request):
    """Jaarrekening: the balance sheet and the profit and loss statement,
    each on its own page. A report like profit_and_loss_pdf, made from the
    records as they are now, so it says when."""
    year = _requested_year(request)
    context = _profit_and_loss_context(year) | _balance_sheet_context(year)
    if context["sheet"] is None:
        return redirect(f"{reverse('reports:balance_sheet')}?jaar={year}")
    return _report_pdf(request, "pdf/annual_accounts.html", context, f"jaarrekening-{year}.pdf")


@login_required
def assets(request):
    """Uitgaven › Investeringen (#124, design ronde-124-investeringen): the
    schedule of a year. The tab is there once you have an investment."""
    year = _requested_year(request)
    return render(
        request,
        "reports/assets.html",
        {
            "schedule": compute_asset_schedule(year),
            "candidates": candidates(year),
            "year": year,
            "this_year": timezone.localdate().year,
            "show_icp": profile().shows_icp,
            "how_much_url": HOW_MUCH,
        },
    )


@login_required
def assets_csv(request):
    year = _requested_year(request)
    schedule = compute_asset_schedule(year)
    header = [
        _("investering"),
        _("soort"),
        _("in gebruik vanaf"),
        _("gebruiksduur in jaren"),
        _("aanschafwaarde"),
        _("boekwaarde 1 januari"),
        _("gekocht"),
        _("afschrijving"),
        _("boekwaarde 31 december"),
    ]
    rows = [
        [
            row.asset.name,
            row.asset.get_kind_display(),
            row.asset.in_use_from.isoformat(),
            row.asset.life_years,
            Amount(row.cost_cents),
            Amount(row.opening_cents) if row.opening_cents is not None else "",
            Amount(row.bought_cents) if row.bought_cents is not None else "",
            Amount(row.depreciation_cents),
            Amount(row.closing_cents),
        ]
        for row in schedule.rows
    ]
    return csv_response(f"investeringen-{year}.csv", header, rows)


# The quarters as the VAT return under the KOR names them.
QUARTER_MONTHS = [_("jan–mrt"), _("apr–jun"), _("jul–sep"), _("okt–dec")]


def _kor_year(today) -> dict:
    """With the KOR on there is no return to fill in: the page shows this
    year's revenue per quarter and how close it is to the KOR limit, the
    same figures as the year overview (one function for both). A quarter
    still to come has no figure (None)."""
    year = today.year
    current_quarter = (today.month - 1) // 3 + 1
    overview = compute_year_overview(year)
    return {
        "year": year,
        "quarters": [
            {
                "months": months,
                "revenue_cents": (
                    None if quarter.quarter > current_quarter else quarter.revenue_cents
                ),
            }
            for months, quarter in zip(QUARTER_MONTHS, overview.quarters, strict=True)
        ],
        "limit": kor_limit_status(year),
    }


@login_required
def vat_return(request):
    today = timezone.localdate()
    period = Period.parse(request.GET.get("periode"), today=today)
    report = compute_vat_return(period)
    return render(
        request,
        "reports/vat_return.html",
        {
            "kor_year": _kor_year(today) if report.kor_on else None,
            "report": report,
            "period": period,
            "period_name": period_name(period),
            "kor_note": EXEMPT_NOTE if Settings.load().vat_exempt else KOR_NOTE,
            "titles": NOT_COUNTED_TITLES,
            "show_icp": profile().shows_icp,
            "kinds": [
                (period.as_kind(QUARTER), _("Kwartaal")),
                (period.as_kind(MONTH), _("Maand")),
                (period.as_kind(YEAR), _("Jaar")),
            ],
            **({} if report.kor_on else _filing_context(period, today)),
            "payment_card": None if report.kor_on else payment_card(period, report.balance_cents),
        },
    )


def _filing_context(period: Period, today) -> dict:
    """ "Ik heb aangifte gedaan" and what follows from it (issue #377). Not
    under the KOR: then there is no return (CLAUDE.md, hard rule 7)."""
    filing = filing_for(period)
    overlap = None if filing else overlapping_filing(period)
    return {
        "filing": filing,
        "filing_differences": differences(filing, today=today) if filing else [],
        "overlap": overlap,
        "overlap_name": period_name(Period.parse(overlap.period, today=today)) if overlap else "",
        # Whether the other recorded return holds this period, or this
        # period holds it (a year around a quarter).
        "overlap_holds_period": bool(
            overlap
            and overlap.first_day <= period.first_day
            and overlap.last_day >= period.last_day
        ),
        # Only a finished period: you file once it's over.
        "can_file": not filing and not overlap and period.last_day < today,
        # The one notice for every way a change can come in (a form, the
        # bank, an import, the AI connection): on every period.
        "changed_elsewhere": [
            (changed.period, period_name(Period.parse(changed.period, today=today)))
            for changed in changed_filings(today=today)
            if changed.period != str(period)
        ],
    }


def _posted_period(request) -> Period | None:
    """The period the form sent, or None for one Period.parse() would
    replace by another: never record or undo a period nobody chose."""
    text = request.POST.get("periode", "")
    period = Period.parse(text, today=timezone.localdate())
    return period if str(period) == text else None


def _back_to_period(period: Period):
    return redirect(f"{reverse('reports:vat_return')}?periode={period}")


@login_required
@require_POST
def vat_return_file(request):
    """ "Ik heb aangifte gedaan": keep the amounts of this period."""
    period = _posted_period(request)
    if period is None:
        return redirect("reports:vat_return")
    try:
        file_return(period, now=timezone.now())
    except FilingError as error:
        messages.error(request, str(error))
    return _back_to_period(period)


@login_required
@require_POST
def vat_return_undo(request):
    """ "Ongedaan maken", from the confirmation dialog: forget the amounts."""
    period = _posted_period(request)
    if period is None:
        return redirect("reports:vat_return")
    # Under the KOR there is no button; what was recorded stays (#377).
    if charges_vat():
        undo_filing(period)
    return _back_to_period(period)


@login_required
def vat_payment(request):
    """Btw betaald (#110, design ronde-110-aanvullen): a payment that is on no
    statement in Huismus. A period without the card has nothing to fill in."""
    if request.method == "POST":
        period = _posted_period(request)
        if period is None:
            return redirect("reports:vat_return")
    else:
        period = Period.parse(request.GET.get("periode"), today=timezone.localdate())
    report = compute_vat_return(period)
    card = None if report.kor_on else payment_card(period, report.balance_cents)
    if card is None or card.payment:
        return _back_to_period(period)
    form = VatPaymentForm(request.POST or None, period=period, balance_cents=report.balance_cents)
    save = request.method == "POST" and form.is_valid()
    confirmed = "toch_opslaan" in request.POST
    stop = closed_year_of(form.cleaned_data["paid_on"]) if save and not confirmed else None
    if save and stop is None:
        if form.save():
            messages.success(request, _("Betaling van je btw opgeslagen."))
        else:
            messages.error(request, _("Deze aangifte had al een betaling."))
        return _back_to_period(period)
    return render(
        request,
        "reports/vat_payment.html",
        {
            "form": form,
            "period": period,
            "period_name": period_name(period),
            "closed_year": stop,
        },
    )


@login_required
@require_POST
def vat_payment_undo(request):
    """Terugdraaien of a payment filled in by hand; one from a statement is
    undone on Bank."""
    period = _posted_period(request)
    if period is None:
        return redirect("reports:vat_return")
    if VatPayment.objects.filter(period=str(period)).delete()[0]:
        messages.success(request, _("Betaling van je btw teruggedraaid."))
    return _back_to_period(period)


@login_required
def vat_return_csv(request):
    """The page as a CSV (SPEC.md M21, part 5). With the KOR on the page has
    no figures and no button; this address then leads back to it."""
    period = Period.parse(request.GET.get("periode"), today=timezone.localdate())
    report = compute_vat_return(period)
    if report.kor_on:
        return redirect(f"{reverse('reports:vat_return')}?periode={period}")
    return csv_response(f"btw-aangifte-{period}.csv", vat_return_header(), vat_return_rows(report))


# The source of the ICP page: where the user checks their own case
# (docs/belastingregels.md, "Opgaaf ICP").
ICP_SOURCE = (
    "https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/"
    "btw/zakendoen_met_het_buitenland/goederen_en_diensten_naar_andere_eu_landen/"
    "opgaaf_icp/opgaaf_icp"
)


def _icp_period(request, today) -> Period:
    """A quarter or a month: the services may go "per maand, per kwartaal
    of per jaar", but a year needs a licence, so Huismus offers no year
    (huismus-intern/product/profiel-en-functies.md, row Opgaaf ICP)."""
    period = Period.parse(request.GET.get("periode"), today=today)
    return period.as_kind(QUARTER) if period.kind == YEAR else period


@login_required
def icp(request):
    """The summary for the ICP return (issue #168)."""
    period = _icp_period(request, timezone.localdate())
    report = compute_icp(period)
    return render(
        request,
        "reports/icp.html",
        {
            "report": report,
            "period": period,
            "period_name": period_name(period),
            "kor_note": EXEMPT_NOTE_ICP if Settings.load().vat_exempt else KOR_NOTE_ICP,
            "belastingdienst_url": ICP_SOURCE,
            "show_icp": profile().shows_icp,
            "kinds": [
                (period.as_kind(QUARTER), _("Kwartaal")),
                (period.as_kind(MONTH), _("Maand")),
            ],
        },
    )


@login_required
def icp_csv(request):
    """The page as a CSV. With the KOR on the page has no figures and no
    button; this address then leads back to it."""
    period = _icp_period(request, timezone.localdate())
    report = compute_icp(period)
    if report.kor_on:
        return redirect(f"{reverse('reports:icp')}?periode={period}")
    return csv_response(f"opgaaf-icp-{period}.csv", icp_header(), icp_rows(report))
