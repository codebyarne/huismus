# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The M8 app shell in huismus/templates/base.html: navigation, logout, language."""

import pytest
from django.contrib.auth import get_user_model
from django.contrib.messages import constants as message_levels
from django.urls import reverse
from django.utils import translation

from huismus.business.models import Settings

pytestmark = pytest.mark.django_db


@pytest.fixture
def logged_in(client):
    user = get_user_model().objects.create_user(username="freelancer", password="s3cret-pass")
    client.force_login(user)
    return client


def test_current_section_is_marked_in_the_navigation(logged_in):
    html = logged_in.get(reverse("contacts:list")).content.decode()
    assert f'href="{reverse("contacts:list")}" aria-current="page"' in html
    assert f'href="{reverse("documents:list")}" aria-current="page"' not in html


def test_expenses_subnavigation_only_shows_inside_expenses(logged_in):
    categories = reverse("expenses:category_list")
    assert '<div class="sub">' not in logged_in.get(reverse("contacts:list")).content.decode()
    html = logged_in.get(categories).content.decode()
    assert '<div class="sub">' in html
    assert f'href="{categories}" aria-current="page"' in html


def test_investeringen_is_a_page_of_uitgaven(logged_in):
    """The owner, 2026-12-28: a click under Uitgaven used to jump to Rapporten."""
    investments = reverse("reports:assets")
    html = logged_in.get(investments).content.decode()
    sidebar = html.split('class="sidebar"', 1)[1].split("</aside>", 1)[0]
    assert f'href="{investments}" aria-current="page"' in sidebar
    assert f'href="{reverse("reports:index")}" aria-current="page"' not in sidebar
    assert reverse("expenses:category_list") in sidebar
    # Not a tab of the reports any more; the profit and loss statement links to it.
    overview = logged_in.get(reverse("reports:year_overview")).content.decode()
    assert "Btw-aangifte" in overview and f'class="tab" href="{investments}"' not in overview
    assert f'href="{investments}?jaar=' in (
        logged_in.get(reverse("reports:profit_and_loss")).content.decode()
    )


@pytest.mark.parametrize(
    "name",
    ["expenses:list", "expenses:category_list", "reports:assets"],
)
def test_the_sub_items_of_uitgaven_are_tabs_on_a_phone(logged_in, name):
    """A phone has no sidebar (the owner, 2026-12-28); Meer leaves them out."""
    html = logged_in.get(reverse(name)).content.decode()
    tabs = html.split('class="tabs sub-tabs"', 1)[1].split("</nav>", 1)[0]
    assert tabs.count('class="tab"') == 3
    assert tabs.count("aria-current") == 1
    assert f'href="{reverse(name)}" aria-current="page"' in tabs
    meer = html.split('id="meer-menu"', 1)[1].split("</div>", 1)[0]
    for sub_item in ("expenses:category_list", "reports:assets"):
        assert reverse(sub_item) not in meer


def test_artikelen_is_an_item_of_its_own(logged_in):
    """The owner, 2026-12-28: articles are for quotes as much as for invoices."""
    articles = reverse("documents:article_list")
    html = logged_in.get(reverse("documents:list")).content.decode()
    sidebar = html.split('class="sidebar"', 1)[1].split("</aside>", 1)[0]
    assert f'href="{articles}"' in sidebar
    assert '<div class="sub">' not in sidebar
    html = logged_in.get(articles).content.decode()
    sidebar = html.split('class="sidebar"', 1)[1].split("</aside>", 1)[0]
    assert f'href="{articles}" aria-current="page"' in sidebar
    assert f'href="{reverse("documents:list")}" aria-current="page"' not in sidebar
    meer = html.split('id="meer-menu"', 1)[1].split("</div>", 1)[0]
    assert f'href="{articles}"' in meer


@pytest.mark.parametrize("show_expenses", [True, False])
def test_projecten_is_an_item_of_its_own(logged_in, show_expenses):
    """The owner, 2026-12-31: a project is for invoices and quotes as much as
    for expenses, so it stays in the menu when Uitgaven is hidden."""
    Settings.objects.update_or_create(pk=1, defaults={"show_expenses": show_expenses})
    projects = reverse("expenses:project_list")
    html = logged_in.get(reverse("documents:list")).content.decode()
    sidebar = html.split('class="sidebar"', 1)[1].split("</aside>", 1)[0]
    assert sidebar.count(f'href="{projects}"') == 1
    meer = html.split('id="meer-menu"', 1)[1].split("</div>", 1)[0]
    assert f'href="{projects}"' in meer

    html = logged_in.get(projects).content.decode()
    sidebar = html.split('class="sidebar"', 1)[1].split("</aside>", 1)[0]
    assert sidebar.count('aria-current="page"') == 1
    assert f'href="{projects}" aria-current="page"' in sidebar
    assert '<div class="sub">' not in sidebar
    assert 'class="tabs sub-tabs"' not in html


def test_the_year_overview_is_under_rapporten_not_under_uitgaven(logged_in):
    html = logged_in.get(reverse("reports:year_overview")).content.decode()
    sidebar = html.split('class="sidebar"', 1)[1].split("</aside>", 1)[0]
    assert f'href="{reverse("reports:index")}" aria-current="page"' in sidebar
    assert '<div class="sub">' not in sidebar
    assert reverse("reports:year_overview") not in sidebar


def test_logout_is_a_post_form(logged_in):
    html = logged_in.get(reverse("home")).content.decode()
    assert f'method="post" action="{reverse("logout")}"' in html
    response = logged_in.post(reverse("logout"))
    assert response.status_code == 302
    assert logged_in.get(reverse("home")).status_code == 302


@pytest.fixture
def restore_language():
    # LocaleMiddleware activates the chosen language for this thread and
    # doesn't reset it, so without this later tests would run in English.
    yield
    translation.activate("nl")


def test_language_switch_changes_the_ui_language(logged_in, restore_language):
    response = logged_in.post(reverse("set_language"), {"language": "en", "next": reverse("home")})
    assert response.status_code == 302
    html = logged_in.get(reverse("home")).content.decode()
    # Only the active language, not a translated string: CI doesn't run
    # compilemessages, so the .mo catalogs don't exist there.
    assert '<html lang="en">' in html


def test_messages_render_as_toasts_with_their_level(logged_in, settings):
    # The settings screen adds a success message on save; any level works the
    # same way, so check the mapping with the message framework directly.
    from django.contrib.messages.storage.fallback import FallbackStorage
    from django.template.loader import render_to_string
    from django.test import RequestFactory

    request = RequestFactory().get("/")
    request.session = logged_in.session
    storage = FallbackStorage(request)
    storage.add(message_levels.ERROR, "Iets ging mis")
    html = render_to_string("core/_toasts.html", {"messages": storage})
    assert 'class="toast flash-error"' in html
    assert 'role="alert"' in html


def test_login_language_switch_is_not_nested_in_the_login_form(client):
    # A <form> inside a <form> is dropped by the HTML parser: NL/EN would
    # then submit the login form instead of switching the language.
    html = client.get(reverse("login")).content.decode()
    login_form_end = html.index("</form>")
    assert html.index('class="lang"') > login_form_end


def test_file_downloads_are_not_boosted(logged_in):
    # hx-boost would swap a CSV or PDF response into the page instead of
    # downloading it.
    html = logged_in.get(reverse("reports:year_overview")).content.decode()
    assert f"{reverse('reports:year_overview_csv')}?jaar=" in html
    csv_link = html.split(reverse("reports:year_overview_csv"), 1)[1].split(">", 1)[0]
    assert 'hx-boost="false"' in csv_link


@pytest.mark.parametrize(
    ("url_name", "kwargs", "section", "subsection"),
    [
        ("home", {}, "home", None),
        ("documents:list", {}, "documents", None),
        ("expenses:list", {}, "expenses", None),
        ("expenses:receipt_upload", {"pk": 1}, "expenses", None),
        ("reports:year_overview_csv", {}, "reports", None),
        ("expenses:category_delete", {"pk": 1}, "expenses", "categories"),
        ("documents:article_list", {}, "articles", None),
        ("expenses:project_list", {}, "projects", None),
        ("expenses:project_edit", {"pk": 1}, "projects", None),
        ("reports:assets", {}, "expenses", "investments"),
        ("reports:assets_csv", {}, "reports", None),
        ("documents:edit", {"pk": 1}, "documents", None),
    ],
)
def test_navigation_marks_one_section_and_at_most_one_subsection(
    rf, url_name, kwargs, section, subsection
):
    from django.urls import resolve

    from huismus.overview.context_processors import navigation

    request = rf.get(reverse(url_name, kwargs=kwargs))
    request.resolver_match = resolve(request.path)
    assert navigation(request) == {"nav_section": section, "nav_subsection": subsection}


def test_sidebar_has_one_item_called_importeren(logged_in):
    # Importeren is the Moneybird import; two identical labels were easy to
    # mix up.
    html = logged_in.get(reverse("expenses:list")).content.decode()
    sidebar = html.split('class="sidebar"', 1)[1].split("</aside>", 1)[0]
    assert sidebar.count(">Importeren<") == 1
