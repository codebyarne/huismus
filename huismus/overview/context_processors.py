# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which navigation item is active, decided once for sidebar and tab bar;
and whether the desktop app signed the window in without a password."""

from django.conf import settings

from huismus.core import abilities, auto_backups
from huismus.core.appearance import theme_of
from huismus.core.desktop import has_no_password
from huismus.overview.feedback_views import QuickFeedbackForm, initial_email
from huismus.overview.profile import BANK, EXPENSES, HOURS, MILEAGE, QUOTES, profile

# Routes that have their own item in the sidebar's sub-navigation, per
# section. Every other route of the section (list, form, receipts, delete)
# belongs to the section's item itself.
SUBSECTIONS = {
    "expenses": {
        "category_list": "categories",
        "category_edit": "categories",
        "category_delete": "categories",
        "assets": "investments",
    },
}

# Pages with a place in the menu other than their URL's (owner, 2026-12-28):
# Investeringen belongs to Uitgaven, and Artikelen, for invoices and quotes
# alike, is an item of its own. So is Projecten (owner, 2026-12-31): a project
# is for invoices, quotes and expenses.
MOVED = {
    ("reports", "assets"): "expenses",
    ("documents", "article_list"): "articles",
    ("documents", "article_edit"): "articles",
    ("documents", "article_delete"): "articles",
    ("expenses", "project_list"): "projects",
    ("expenses", "project_edit"): "projects",
    ("expenses", "project_delete"): "projects",
}


def navigation(request):
    """nav_section: the URL namespace ("documents", "expenses", ...), the
    section a page moved to (MOVED), or "home". nav_subsection: set only for
    SUBSECTIONS, so the sidebar marks either a section ("Uitgaven") or one of
    its sub-items as the current page, never both."""
    match = request.resolver_match
    if match is None:
        return {"nav_section": None, "nav_subsection": None}
    section = match.namespace or match.url_name
    # Apparaten is a page of Instellingen (issue #74).
    if section == "devices":
        section = "business"
    section = MOVED.get((section, match.url_name), section)
    subsection = SUBSECTIONS.get(section, {}).get(match.url_name)
    return {"nav_section": section, "nav_subsection": subsection}


def stored_settings(request):
    """The settings row as it is, read once per request and shared by the
    context processors. Read, never write: a page (the import's dry run)
    may leave the settings row unmade. Not there yet: the defaults."""
    from huismus.business.models import Settings

    if not hasattr(request, "_huismus_settings"):
        request._huismus_settings = Settings.objects.filter(pk=1).first() or Settings()
    return request._huismus_settings


def parts(request):
    """show_quotes, show_hours, show_expenses, show_mileage, show_bank: whether a
    part is in the
    sidebar and under "Nieuw" (#260, overview.profile.parts_shown).
    menu_tab: what the tab bar's fourth place holds, "expenses", else "quotes",
    else "contacts" (huismus-intern/besluiten.md, 2026-11-22); the values
    are the names nav_section has. menu_more: the sections behind "Meer",
    everything the tab bar has no place for; it lists their links and is
    marked on their pages. The sub-items of Uitgaven are not in it: on a phone
    they are tabs above its pages (expenses/_tabs.html; owner, 2026-12-28)."""
    if not getattr(request, "user", None) or not request.user.is_authenticated:
        return {}
    shown = profile(stored_settings(request)).parts_shown
    if EXPENSES in shown:
        tab = "expenses"
    elif QUOTES in shown:
        tab = "quotes"
    else:
        tab = "contacts"
    # Named menu_*: a view's own "tab" (the tabs of Facturen) would win.
    meer = {"reports", "imports", "business", "help", "articles", "projects"}
    if QUOTES in shown:
        meer.add("quotes")
    # Never in the tab bar: its fourth place stays as decided at #260.
    if HOURS in shown:
        meer.add("hours")
    if MILEAGE in shown:
        meer.add("mileage")
    if BANK in shown:
        meer.add("bank")
    meer.add("contacts")
    meer.discard(tab)
    return {
        "show_quotes": QUOTES in shown,
        "show_hours": HOURS in shown,
        "show_expenses": EXPENSES in shown,
        "show_mileage": MILEAGE in shown,
        "show_bank": BANK in shown,
        "menu_tab": tab,
        "menu_more": meer,
    }


def desktop(request):
    """desktop: running as the desktop app (SPEC.md M11).
    ios: the app for iPhone and iPad (issue #74, step 6c), a desktop app too.
    desktop_without_password: the logout button is left out, since the
    window would only be signed in again (huismus/core/desktop.py)."""
    return {
        "desktop": settings.DESKTOP,
        "ios": settings.IOS,
        "desktop_without_password": has_no_password(request.user),
    }


def makes_files(request):
    """makes_pdf: this installation makes PDFs and e-invoices (also the app
    for iPhone and iPad, step 6f); makes_files: also Word files, the
    auditfile, HEIC and XML receipts (not the app). huismus/core/abilities.py."""
    return {"makes_pdf": abilities.makes_pdf(), "makes_files": abilities.makes_files()}


def sample_data(request):
    """sample_data_in_use: the banner with "Weer leegmaken" on every page
    (huismus/overview/sample_data.py)."""
    return {"sample_data_in_use": auto_backups.sample_data_in_use()}


def theme(request):
    """theme: what the signed-in user chose on Instellingen → Weergave
    ("light" or "dark"), or "" to follow the system, as before anyone is
    signed in (core.appearance_views)."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {"theme": ""}
    return {"theme": theme_of(user)}


def feedback_panel(request):
    """The empty form of the feedback button, for base.html, with the page
    it is on and the address of the business (huismus/overview/feedback_views.py)."""
    if not getattr(request, "user", None) or not request.user.is_authenticated:
        return {}
    initial = {"page": request.path, **initial_email(stored_settings(request))}
    return {"quick_feedback_form": QuickFeedbackForm(initial=initial)}
