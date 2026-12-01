# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
import posixpath

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.templatetags.static import static
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_POST
from django.views.static import serve as static_serve

from huismus.business.forms import SettingsPartForm
from huismus.business.kor_limit import kor_limit_status
from huismus.business.models import Settings
from huismus.documents.models import Document
from huismus.documents.numbering import NumberingError, next_numbers_if_issued_today
from huismus.documents.recurring_views import make_drafts_and_say_so
from huismus.expenses.inbox_views import new_receipts_context
from huismus.reports.year_overview import compute_year_overview

from . import (
    auto_backups,
    desktop,
    feedback_views,
    help,
    login_throttle,
    maintenance,
    sample_data,
    updates,
)
from .backup_views import sign_in_again
from .dashboard import month_bars, onboarding_steps, outstanding_invoices
from .onboarding import BY_SLUG, STEPS, Round, WorkForm, steps_for
from .todo import current_todo


class LoginView(auth_views.LoginView):
    """Django's login, plus the "Ingelogd blijven op dit apparaat" checkbox.

    Unchecked, the session ends when the browser closes (set_expiry(0));
    checked, Django's default SESSION_COOKIE_AGE applies.

    In the desktop app (SPEC.md M11, design D6) only the password: the one
    user with a password is filled in hidden, and the session always ends
    when the app closes, so the app asks it at every start.
    """

    template_name = "registration/login.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # After a POST, so the attempt that reached the limit already
        # explains why, rather than "wrong password" once more.
        context["locked"] = login_throttle.is_locked()
        if settings.DESKTOP:
            # Never None here in practice: without a password the window is
            # signed in by itself and never sees this page.
            user = desktop.user_with_password()
            context["desktop_username"] = user.get_username() if user else ""
        return context

    def form_valid(self, form):
        response = super().form_valid(form)
        # In the desktop app always: it asks the password at every start.
        if settings.DESKTOP or not self.request.POST.get("remember"):
            self.request.session.set_expiry(0)
        return response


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
    list "Te doen" (core.todo) and the latest invoices. Until there are contacts or
    documents, a welcome with the Moneybird import and a checklist."""
    first_time = sample_data.is_empty()
    updated_to = _updated_to(first_time)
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
    from huismus.devices import identity as device_identity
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
    """ "Probeer met nepdata" on the welcome card (huismus/core/sample_data.py)."""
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
    return feedback_views.render_done_page(request)


# The only directories under data/ that pages link to (the logo, receipts,
# imported PDFs). The rest of data/ — the database itself, backups, import
# staging — is never served, not even after login.
SERVED_MEDIA_DIRS = ("logo/", "attachments/")


@login_required
def media(request, path):
    """Serve the logo and attachments from data/.

    WhiteNoise only serves STATIC_URL; nothing else serves MEDIA_URL out of
    the box, in DEBUG or otherwise. django.views.static.serve isn't hardened
    for high-traffic production use, but this app is single-user and
    low-traffic, and — unlike Django's own DEBUG-only `static()` helper —
    gating it behind login matters here, since data/ holds private
    business documents, not just the logo.
    """
    # Normalised the same way static_serve does, so "logo/../db.sqlite3"
    # is checked as the "db.sqlite3" it would actually serve.
    normalized = posixpath.normpath(path).lstrip("/")
    if not normalized.startswith(SERVED_MEDIA_DIRS):
        raise Http404
    response = static_serve(request, normalized, document_root=settings.MEDIA_ROOT)
    if response.get("Content-Type", "").startswith("application/pdf"):
        # Verwerken shows a PDF receipt in a frame on Huismus's own page
        # (process.html); every other response keeps DENY
        # (XFrameOptionsMiddleware leaves a header that is already set).
        response["X-Frame-Options"] = "SAMEORIGIN"
    else:
        # Anything else is shown in a sandbox: a file that isn't the picture
        # its place says (an .svg or .html) can run no script as the logged-in
        # user. A picture in an <img> looks the same; the browser's PDF viewer
        # needs to run, so a PDF goes without.
        response["Content-Security-Policy"] = "sandbox"
    response["X-Content-Type-Options"] = "nosniff"
    return response


def favicon(request):
    """Pages without an icon link of their own (the Django admin) make the
    browser ask for /favicon.ico; send it to the icon base.html links to."""
    return redirect(static("core/favicon.svg"))


# Error pages (M8). One template; the view only chooses the texts. No
# error code on the page (docs/schrijfwijzer.md): the status is for the browser.
def _error(request, status, title, text):
    return render(request, "errors/error.html", {"title": title, "text": text}, status=status)


def page_not_found(request, exception=None):
    return _error(
        request,
        404,
        _("Deze pagina bestaat niet"),
        _(
            "Misschien is de link oud of zit er een typefout in. "
            "Je gegevens zijn gewoon waar ze waren."
        ),
    )


def permission_denied(request, exception=None):
    return _error(
        request,
        403,
        _("Hier heb je geen toegang toe"),
        _(
            "Je account mag deze pagina niet openen. "
            "Ga terug naar het overzicht, of log in met een ander account."
        ),
    )


def server_error(request):
    # Not "nothing was saved": after a crash Huismus can't know that.
    return _error(
        request,
        500,
        _("Huismus kon deze pagina niet laden"),
        _(
            "Er ging iets mis in Huismus, niet bij jou. Probeer het over een minuut "
            "nog eens. Gaat het weer mis, start Huismus dan opnieuw."
        ),
    )


def csrf_failure(request, reason=""):
    """settings.CSRF_FAILURE_VIEW: a form sent after its page stood open
    too long (or from another tab after logging out). Django rejects it
    before any view runs, so nothing was saved. Reloading this page would
    send the same form again, hence "go back"."""
    return _error(
        request,
        403,
        _("Dit formulier is verlopen"),
        _(
            "De pagina stond te lang open, of je logde in een ander tabblad uit. "
            "Er is niets opgeslagen. Ga terug, laad het formulier opnieuw en vul "
            "het nog een keer in."
        ),
    )
