# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The overview (Overzicht) with its notices, the first steps
(onboarding) and "Probeer met nepdata"."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.translation import get_language
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_POST

from huismus.business.forms import SettingsPartForm
from huismus.business.kor_limit import kor_limit_status
from huismus.business.models import Settings
from huismus.core import (
    abilities,
    app_store,
    auto_backups,
    help,
    maintenance,
    site_urls,
    updates,
)
from huismus.core.backup_views import sign_in_again
from huismus.core.models import UserPreferences
from huismus.devices import identity as device_identity
from huismus.devices import state as device_state
from huismus.devices.begin_views import FILLED_FROM_APP
from huismus.documents.models import Document
from huismus.documents.numbering import NumberingError, next_numbers_if_issued_today
from huismus.documents.recurring_views import make_drafts_and_say_so
from huismus.expenses.inbox_views import new_receipts_context
from huismus.reports.year_overview import compute_year_overview

from . import feedback_views, sample_data
from .dashboard import month_bars, onboarding_steps, outstanding_invoices
from .onboarding import BY_SLUG, STEPS, Round, WorkForm, steps_for
from .todo import current_todo


def _road_waiting() -> list[dict]:
    """Per viewer, how many of its items wait (design O07)."""
    from django.db.models import Count

    from huismus.devices.models import Device, RoadItem

    names = dict(Device.objects.values_list("letter", "name"))
    counted = (
        RoadItem.objects.filter(state=RoadItem.WAITING)
        .values("letter")
        .annotate(count=Count("pk"))
        .order_by("letter")
    )
    return [
        {
            "letter": row["letter"],
            "name": names.get(row["letter"], row["letter"]),
            "count": row["count"],
        }
        for row in counted
    ]


@login_required
def home(request):
    """Overzicht: this year's revenue per month, what's outstanding, the
    list "Te doen" (overview.todo) and the latest invoices. Until there are contacts or
    documents, a welcome with the Moneybird import and a checklist."""
    # A viewer has its overview, also empty: a phone that began (issue #74,
    # step 6e), or one linked to a new administration.
    first_time = sample_data.is_empty() and not device_identity.is_viewer()
    updated_to = _updated_to(first_time)
    if first_time and (settings.IOS or not abilities.makes_files()):
        # The app for iPhone and iPad, never a main device: only linking,
        # without the menu (design K00 in the app, issue #74, step 6c).
        return render(
            request,
            "devices/app_welcome.html",
            {"site_help_url": site_urls.site_help_url(get_language(), "apparaten")},
        )
    if first_time:
        steps = onboarding_steps()
        return render(
            request,
            "core/home.html",
            {
                "first_time": True,
                "steps": steps,
                "steps_done": sum(1 for step in steps if step["done"]),
            },
        )

    # Recurring invoices (#82) make their drafts when Huismus is opened; on
    # the main device only: a viewer's copy is replaced by the next one
    # (issue #74).
    from huismus.devices import sync as device_sync

    viewer = device_identity.is_viewer()
    make_drafts_and_say_so(request)
    now = timezone.localtime()
    today = now.date()
    outstanding = outstanding_invoices()
    overview = compute_year_overview(today.year)
    return render(
        request,
        "core/home.html",
        {
            "first_time": False,
            # No invoice or credit note in any status yet: one card to make the
            # first, in place of the invoice figures (#186).
            "has_invoices": Document.objects.filter(kind__in=["invoice", "credit_note"]).exists(),
            "today": today,
            "outstanding": outstanding,
            "year": today.year,
            "overview": overview,
            # The year overview's revenue per month, as bars (#215).
            "month_bars": month_bars(overview.monthly_revenue_cents, current_month=today.month),
            "kor_limit": kor_limit_status(today.year),
            "todo": current_todo(today, outstanding),
            "latest_invoices": Document.objects.filter(kind="invoice", status="issued")
            .with_payment_totals()
            .order_by("-issue_date", "-pk")[:5],
            **({} if viewer else _backup_context(now)),
            **_update_notices(request),
            # Apparaten (issue #74): a day without a copy (H12), or the
            # administration moved to another device (H13).
            "devices_warning": None if viewer else device_sync.warning(),
            # Something of the road that waits (O07, step 5).
            "road_waiting": [] if viewer else _road_waiting(),
            "updated_to": updated_to,
            "app_store_notice": _app_store_notice(request.user, viewer),
            **new_receipts_context(),
        },
    )


def _updated_to(first_time: bool) -> str:
    """The version "Huismus is bijgewerkt naar …" names, or "". Nothing was
    updated for a new administration or the sample data: for them the
    overview marks the running version seen, so the notice is only for an
    administration that was there before (huismus-intern/besluiten.md,
    2026-11-12). A GET that writes, on purpose: like the toasts, the
    overview is where a notice is used up."""
    if first_time or sample_data.in_use():
        updates.mark_seen()
        return ""
    return updates.updated_to()


def _update_notices(request) -> dict:
    """The new-version banner (M11, huismus/core/updates.py), also in Docker.
    In the desktop app also,
    once, the toast after an update that didn't get installed: shown now, so
    cleared now (desktop/app.py sets it)."""
    status = updates.load_status()
    if status.not_installed:
        messages.error(
            request,
            _("Bijwerken naar %(version)s is niet gelukt. Je gebruikt nog versie %(current)s.")
            % {"version": status.not_installed, "current": updates.current_version()},
        )
        updates.update_status(not_installed="")
    return {
        "new_release": updates.available(),
        "release_waiting": updates.ready_to_install(),
        "release_downloading": updates.being_downloaded(),
        "release_needs_macos": updates.needs_macos_label(),
    }


def _app_store_notice(user, viewer: bool) -> bool:
    """ "Huismus is er ook voor iPhone en iPad" on the overview (issue #539,
    product-owner agent 2026-12-19): once Apple approved the app, never in
    the app itself, on a main device with nothing linked, not while the
    sample data is in (you can't link then), until it's closed."""
    if viewer or not app_store.link_on_this_device() or sample_data.in_use():
        return False
    if device_state.load().is_on:
        return False
    return not UserPreferences.objects.filter(user=user, app_store_notice_closed=True).exists()


@login_required
@require_POST
def app_store_notice_closed(request):
    """The close button of that notice: gone for good. With HTMX only the
    notice goes; without JS, back to the overview."""
    UserPreferences.objects.update_or_create(
        user=request.user, defaults={"app_store_notice_closed": True}
    )
    if request.headers.get("HX-Request"):
        return HttpResponse()
    return redirect("home")


@login_required
@require_POST
def updated_seen(request):
    """The close button of "Huismus is bijgewerkt" on the overview. With
    HTMX only the notice goes; without JS, back to the overview."""
    updates.mark_seen()
    if request.headers.get("HX-Request"):
        return HttpResponse()
    return redirect("home")


def _backup_context(now) -> dict:
    """The backup banner and "Laatste back-up" line (M11, M15)."""
    return {
        "backup_warning": auto_backups.warning(now),
        "last_backup": auto_backups.last_success(),
    }


@login_required
@require_POST
def sample_data_fill(request):
    """ "Probeer met nepdata" on the welcome card (huismus/overview/sample_data.py)."""
    try:
        sample_data.fill()
    except sample_data.NotEmpty:
        pass  # A second click, or another tab: the overview shows what there is.
    except maintenance.Busy:
        messages.error(request, _("Huismus is even bezig. Probeer het zo nog eens."))
    return redirect("home")


CLEARED = _("De nepdata is weg. Je begint met een lege administratie.")


@login_required
def sample_data_clear(request):
    """ "Weer leegmaken": a page to confirm, then back to how it was."""
    if not sample_data.in_use():
        if request.method == "POST":
            # Meant for the second request of a double click without
            # JavaScript: the first one cleared it, and the browser dropped
            # its answer (huismus-intern/besluiten.md, 2026-10-31). From an old tab
            # the toast is just as true: there is no sample data.
            messages.success(request, CLEARED)
        return redirect("home")
    if request.method == "POST":
        username = request.user.get_username()
        try:
            sample_data.clear()
        except maintenance.Busy:
            messages.error(request, _("Huismus is even bezig. Probeer het zo nog eens."))
            return redirect("sample_data_clear")
        sign_in_again(request, username)
        messages.success(request, CLEARED)
        return redirect("home")
    return render(request, "core/sample_data_clear.html")


@login_required
def onboarding_start(request):
    return redirect("onboarding", STEPS[0].slug)


@login_required
def onboarding(request, slug):
    """One step of the step-by-step start: a part of the settings page, or
    the questions of Je werk. Saving goes on to the next step this user
    gets; the last one to the done page."""
    if slug not in BY_SLUG:
        raise Http404
    current = Round.from_query(request.GET)
    instance = Settings.load()
    shown = steps_for(instance, current)
    step = BY_SLUG[slug]
    if step not in shown:
        # A step this user doesn't get (the KOR step with the KOR off, say):
        # on to the next one that is theirs.
        return redirect(_next_step_url(instance, current, step))
    index = shown.index(step)

    if step.slug == "werk":
        if request.method == "POST":
            form = WorkForm(request.POST)
            if form.is_valid():
                current = form.save(instance)
                return redirect(_next_step_url(Settings.load(), current, step))
        else:
            form = WorkForm.from_settings(instance, current)
    elif request.method == "POST":
        form = SettingsPartForm(request.POST, request.FILES, instance=instance, fields=step.fields)
        if form.is_valid():
            try:
                form.save()
            except NumberingError as error:
                form.add_error(None, str(error))
            else:
                return redirect(_next_step_url(Settings.load(), current, step))
    else:
        form = SettingsPartForm(instance=instance, fields=step.fields)

    return render(
        request,
        "core/onboarding.html",
        {
            "form": form,
            "step": step,
            "steps": shown,
            "step_number": index + 1,
            "previous_url": current.url(shown[index - 1].slug) if index else None,
            "is_last": index + 1 == len(shown),
            "done_url": current.url("klaar"),
            "settings": instance,
            "kor_help_url": help.url("kor-en-btw"),
            # Filled in with the answers from the app (issue #74, step 6e,
            # design T08): on the two steps it filled in.
            "filled_from_app": step.slug in ("bedrijf", "werk")
            and request.session.get(FILLED_FROM_APP, False),
            # From the saved settings: a rejected form has changed instance.
            "next_numbers": next_numbers_if_issued_today(Settings.load()),
        },
    )


def _next_step_url(settings, current, step):
    """The step after this one, among the steps the saved settings give."""
    shown = steps_for(settings, current)
    later = [item for item in shown if STEPS.index(item) > STEPS.index(step)]
    return current.url(later[0].slug if later else "klaar")


@login_required
def onboarding_done(request):
    request.session.pop(FILLED_FROM_APP, None)
    return feedback_views.render_done_page(request)
