# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""No form on a viewer that its server refuses (issue #74; product-owner
agent 2026-12-02; BUGS-BY-HAND.md).

A viewer only reads: devices.middleware refuses a POST to every address
that isn't its own. A form that posts there anyway shows the user a page
that refuses, without telling them what happened (verify-e2e found the
expense page with Opslaan). This opens every page of
tests/e2e/test_every_page.py as a viewer and fails on any form, button or
htmx request that would post to such an address: the whole kind, also for
a page added later."""

import re
from html.parser import HTMLParser
from urllib.parse import urlsplit

import pytest
from django.urls import Resolver404, resolve

from huismus.devices import identity, viewer_routes
from huismus.devices import state as device_state
from tests.business.test_views import _login

pytestmark = pytest.mark.django_db


class _Posts(HTMLParser):
    """Every address a page would POST to: form actions, formaction on a
    button, hx-post."""

    def __init__(self, page: str):
        super().__init__()
        self.page = page
        self.found: list[str] = []
        self._forms: list[bool] = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "form":
            post = (attrs.get("method") or "get").lower() == "post"
            self._forms.append(post)
            if post:
                self.found.append(attrs.get("action") or self.page)
        if "formaction" in attrs and attrs.get("formmethod", "post").lower() != "get":
            if self._forms and self._forms[-1]:
                self.found.append(attrs["formaction"] or self.page)
        if attrs.get("hx-post") is not None:
            self.found.append(attrs["hx-post"] or self.page)

    def handle_endtag(self, tag):
        if tag == "form" and self._forms:
            self._forms.pop()


def _route(address: str, page: str) -> str | None:
    path = urlsplit(address).path or urlsplit(page).path
    try:
        return viewer_routes.route_name(resolve(path))
    except Resolver404:
        return None


def test_no_page_of_a_viewer_has_a_form_its_server_refuses(client, data_dir):
    from huismus.core.demo_history import create_history
    from huismus.core.demo_messy import add_mess
    from huismus.core.demo_receipts import add_receipts
    from tests.e2e.test_every_page import _pages

    # As the history fixture of the browser tests (tests/e2e/conftest.py).
    create_history()
    add_mess()
    add_receipts()
    pages = _pages()
    _login(client)
    identity.become_viewer("Q")  # the demo has numbers of B already
    device_state.save(
        device_state.State(first_done=True, seq=1, main_name="Huismus thuis", place="folder")
    )
    pages += _documents_of_the_road()
    found = []
    for page in pages:
        response = client.get(page)
        if response.status_code != 200 or "html" not in response.get("Content-Type", ""):
            continue  # refused as a whole, or a file
        posts = _Posts(page)
        posts.feed(response.content.decode())
        for address in posts.found:
            name = _route(address, page)
            if name in viewer_routes.ROAD_OWN and _own_draft(address, page):
                continue  # a draft this viewer made (step 5c)
            if name not in viewer_routes.OWN | viewer_routes.ROAD:
                found.append(f"{page}: een formulier naar {address} ({name})")
    assert not found, "Een meekijker weigert deze, haal ze weg:\n" + "\n".join(sorted(set(found)))


def _own_draft(address: str, page: str) -> bool:
    from huismus.devices.middleware import own_draft

    path = urlsplit(address).path or urlsplit(page).path
    return own_draft(resolve(path).kwargs.get("pk"))


def _documents_of_the_road() -> list[str]:
    """Step 5c: a draft invoice and quote made on this viewer (editable), and
    an invoice issued and a quote sent here (fixed, with Mailen and Pdf)."""
    import uuid

    from django.urls import reverse

    from huismus.contacts.models import Contact
    from huismus.devices import road_documents
    from huismus.documents.models import Document, DocumentLine

    contact = Contact.objects.filter(archived=False, customer_number__gt="").first()
    pages = []
    for kind, act in (("invoice", None), ("quote", None), ("invoice", "issue"), ("quote", "send")):
        document = Document.objects.create(
            kind=kind, status="draft", contact=contact, onderweg_id=uuid.uuid4()
        )
        DocumentLine.objects.create(document=document, description="Werk", unit_price_cents=100)
        if act == "issue":
            road_documents.issue_on_the_road(document, pdf=lambda d: b"%PDF-1.7")
        elif act == "send":
            road_documents.send_on_the_road(document, pdf=lambda d: b"%PDF-1.7")
        name = "quotes:edit" if kind == "quote" else "documents:edit"
        pages.append(reverse(name, args=[document.pk]))
    return pages


def test_the_check_sees_a_form_and_a_button(client):
    posts = _Posts("/contacten/1/")
    posts.feed(
        '<form method="post"><button formaction="/facturen/1/kopieren/">K</button></form>'
        '<form method="get" action="/zoek/"></form><div hx-post="/vertel/"></div>'
    )
    assert posts.found == ["/contacten/1/", "/facturen/1/kopieren/", "/vertel/"]
    assert re.match(r"contacts:", _route("/contacten/1/", "/"))


class _Addresses(HTMLParser):
    """Every address a page links to, posts to or loads."""

    def __init__(self):
        super().__init__()
        self.found: list[str] = []

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if value and name in ("href", "action", "formaction", "hx-get", "hx-post", "src"):
                self.found.append(value)


PDF_ROUTES = {
    "documents:pdf",
    "documents:pdf_embed",
    "documents:pdf_page",
    "quotes:pdf_page",
}


def test_without_files_no_page_links_to_what_it_cant_make(client, data_dir, settings):
    """The app for iPhone and iPad (issue #74, step 6b; product-owner agent
    2026-12-03, B): what needs WeasyPrint or lxml is no link, no form and no
    button, on every page of test_every_page; a PDF link opens a PDF from
    the copy; no page fails."""
    from huismus.core.demo_history import create_history
    from huismus.core.demo_messy import add_mess
    from huismus.core.demo_receipts import add_receipts
    from tests.e2e.test_every_page import _pages

    create_history()
    add_mess()
    add_receipts()
    pages = _pages()
    _login(client)
    identity.become_viewer("Q")
    device_state.save(
        device_state.State(first_done=True, seq=1, main_name="Huismus thuis", place="folder")
    )
    settings.HUISMUS_MAKES_FILES = False
    pages += _documents_of_the_road()
    found, checked = [], {}
    for page in pages:
        response = client.get(page)
        if response.status_code >= 500:
            found.append(f"{page}: {response.status_code}")
            continue
        if response.status_code != 200 or "html" not in response.get("Content-Type", ""):
            continue
        addresses = _Addresses()
        addresses.feed(response.content.decode())
        for address in addresses.found:
            if address.startswith(("#", "mailto:", "http", "data:", "javascript:")):
                continue
            name = _route(address, page)
            if name in viewer_routes.NEEDS_FILES:
                found.append(f"{page}: {address} ({name})")
            elif name in PDF_ROUTES:
                if address not in checked:
                    checked[address] = client.get(address).status_code
                if checked[address] != 200:
                    found.append(f"{page}: {address} geeft {checked[address]}")
    assert not found, "Zonder pdf en lxml kan dit niet:\n" + "\n".join(sorted(set(found)))
