# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
import mimetypes
import posixpath

from django.conf import settings
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.templatetags.static import static
from django.utils.http import content_disposition_header
from django.utils.translation import gettext_lazy as _
from django.views.static import serve as static_serve

from huismus.business import letterhead, terms

from . import desktop, login_throttle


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


# The only directories under data/ that pages link to (the logo, receipts,
# imported PDFs, the user's terms and conditions and letterhead). The rest of data/ — the
# database itself, backups, import staging — is never served, not even after
# login.
SERVED_MEDIA_DIRS = ("logo/", "attachments/", "voorwaarden/", "briefpapier/")


@login_required
def media(request, path):
    """Serve the logo, attachments, terms and conditions and letterhead
    from data/.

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
    # From the name, as static_serve does: a 304 has no Content-Type, and the
    # browser puts the headers of a 304 on the copy it kept.
    is_pdf = mimetypes.guess_type(normalized)[0] == "application/pdf"
    if is_pdf:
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
    # A replaced logo can keep its address (logo/logo.png). Without this the
    # browser shows its old copy for a while; now it asks first, and a file
    # that didn't change costs a 304 (Last-Modified).
    if normalized.startswith("logo/"):
        response["Cache-Control"] = "private, no-cache"
    name = terms.file_name(normalized) or letterhead.file_name(normalized)
    if name:
        response["Content-Disposition"] = content_disposition_header(False, name)
    if settings.IOS and "bekijken" in request.GET and is_pdf:
        # A PDF receipt in the app for iPhone and iPad: the viewer of iOS
        # shows it full screen, and the page stays (core.ios_downloads;
        # app.js asks with "?bekijken" when you tap "Bonnetje openen").
        response["Content-Disposition"] = content_disposition_header(
            False, name or posixpath.basename(normalized)
        )
        response.ios_preview = True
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
