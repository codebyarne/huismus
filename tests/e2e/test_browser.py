# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The main paths through the app, in a real browser."""

import re
from io import BytesIO
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
from PIL import Image
from playwright.sync_api import expect

from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.documents.models import Document
from huismus.expenses.models import Expense

pytestmark = pytest.mark.django_db(transaction=True)

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "moneybird-example-data"
# The dry run and "doorvoeren" read a whole export, and Firefox and WebKit on
# CI sometimes need more than the default for that (16 s, 2026-12-30).
IMPORT_TIMEOUT = 45000

SIDEBAR = [
    ("Overzicht", "/"),
    ("Facturen", "/facturen/"),
    ("Offertes", "/offertes/"),
    ("Klanten", "/contacten/"),
    ("Uitgaven", "/uitgaven/"),
    ("Importeren", "/importeren/"),
    ("Instellingen", "/instellingen/"),
]


def _send_import(page, button):
    """Send an import form and wait for the next page. The click waits too in
    Chromium, but in WebKit it can come back before the page is there."""
    with page.expect_navigation(timeout=IMPORT_TIMEOUT):
        page.click(button, timeout=IMPORT_TIMEOUT)


def test_sidebar_navigation_reaches_every_section_and_marks_it(app):
    for label, path in SIDEBAR:
        app.locator(".sidebar .nav > a", has_text=label).click()
        expect(app).to_have_url(app.base + path)
        expect(app.locator(".sidebar .nav > a[aria-current=page]")).to_have_text(label)


def test_two_quick_clicks_end_on_the_page_of_the_last_one(app):
    # The page of the first click replaced the menu while the second was on
    # its way: htmx then showed the second page under the first one's address.
    held = []
    for path in ("/contacten/", "/facturen/"):
        app.route(f"**{path}", lambda route: held.append(route))
    app.locator(".sidebar .nav > a", has_text="Klanten").click()
    app.locator(".sidebar .nav > a", has_text="Facturen").click()
    with app.expect_response("**/contacten/"):
        held[0].continue_()
    app.wait_for_timeout(500)
    held[1].continue_()

    expect(app.locator("main h1")).to_have_text("Facturen")
    expect(app).to_have_url(app.base + "/facturen/")
    app.unroute("**/contacten/")
    app.unroute("**/facturen/")


def test_a_slow_page_shows_the_sparrow_until_it_is_there(app):
    sparrow = app.locator("#pagina-laden")
    expect(sparrow).to_be_hidden()
    held = []
    app.route("**/contacten/", lambda route: held.append(route))
    app.locator(".sidebar .nav > a", has_text="Klanten").click()

    expect(sparrow).to_be_visible()
    expect(sparrow).to_have_attribute("aria-label", "Pagina laden…")
    held.pop().continue_()
    expect(app).to_have_url(app.base + "/contacten/")
    expect(app.locator("#pagina-laden")).to_be_hidden()
    app.unroute("**/contacten/")


def test_clicking_the_current_section_again_stays_there(app):
    link = app.locator(".sidebar .nav a", has_text="Overzicht").first
    app.goto(app.base + "/facturen/")
    link.click()
    expect(app).to_have_url(app.base + "/")
    link.click()
    expect(app).to_have_url(app.base + "/")
    link.dblclick()
    expect(app).to_have_url(app.base + "/")


def test_a_list_row_is_clickable_and_never_covers_the_menu(app, contact):
    app.goto(app.base + "/contacten/")
    app.locator("tr.is-link td[data-cell=secondary]").click()
    expect(app).to_have_url(re.compile(r"/contacten/\d+/"))
    # Safari used to stretch the row link over the whole screen, so a second
    # click on the menu opened the first row instead.
    app.goto(app.base + "/")
    link = app.locator(".sidebar .nav a", has_text="Klanten")
    link.click()
    link.dblclick()
    expect(app).to_have_url(app.base + "/contacten/")


def test_create_and_issue_an_invoice_with_live_totals(app, contact):
    app.goto(app.base + "/facturen/nieuw/")

    # Customer picker: type to filter, Enter to choose; the address follows.
    picker = app.locator("input[role=combobox]")
    picker.fill("korrel")
    picker.press("Enter")
    expect(app.locator("#aan-adres")).to_contain_text("Utrecht")

    line = app.locator("[data-formset-forms=lines] .line").first
    line.locator("textarea[name$=-description]").fill("Uren")
    line.locator("input[name$=-quantity]").fill("2,5")
    line.locator("input[name$=-unit_price_cents]").fill("85")
    # Computed by the server while typing (documents:preview), nothing saved.
    expect(app.locator("#lines-0-totaal")).to_have_text("€ 212,50")
    # The KOR is off here: a new line starts at 21% (SPEC.md M18).
    expect(app.locator("#totalen")).to_contain_text("21% btw")
    expect(app.locator("#totalen")).to_contain_text("257,13")
    assert Document.objects.count() == 0

    app.click("#uitgeven-knop")
    expect(app.locator("#uitgeven")).to_contain_text("257,13")
    # The click waits until the issued invoice's page has loaded; WebKit on
    # CI sometimes needs more than the default 5 s for that.
    app.click("#uitgeven button[value=uitgeven]", timeout=30000)

    expect(app.locator("h1")).to_contain_text("Factuur")
    expect(app.locator(".pill-final").first).to_be_visible()
    invoice = Document.objects.get()
    assert (invoice.status, invoice.total_cents) == ("issued", 25713)
    expect(app.locator("h1")).to_contain_text(invoice.number)

    # The PDF button opens the PDF page; Downloaden there names the file
    # after the invoice number.
    app.locator(".page-head a.btn", has_text="PDF").click()
    expect(app.locator("h1")).to_have_text(f"{invoice.number}.pdf")
    with app.expect_download() as download:
        app.get_by_role("link", name="Downloaden").click()
    assert download.value.suggested_filename == f"{invoice.number}.pdf"


def test_an_invoice_with_21_and_9_percent_shows_the_vat_per_rate(app, contact):
    """For a business that charges VAT (SPEC.md M18): a rate per line, the
    VAT per rate under the subtotal, worked out by the server."""
    app.goto(app.base + "/facturen/nieuw/")
    picker = app.locator("input[role=combobox]")
    picker.fill("korrel")
    picker.press("Enter")

    first = app.locator("[data-formset-forms=lines] .line").first
    expect(first.locator("select[name$=-tax_rate_bp]")).to_have_value("2100")
    first.locator("textarea[name$=-description]").fill("Ontwerp")
    first.locator("input[name$=-unit_price_cents]").fill("1000")
    app.click("[data-formset-add=lines]")
    second = app.locator("[data-formset-forms=lines] .line").nth(1)
    second.locator("textarea[name$=-description]").fill("Boek")
    second.locator("input[name$=-unit_price_cents]").fill("100")
    second.locator("select[name$=-tax_rate_bp]").select_option("900")

    totals = app.locator("#totalen")
    expect(totals).to_contain_text("9% btw")
    expect(totals).to_contain_text("9,00")
    expect(totals).to_contain_text("21% btw")
    expect(totals).to_contain_text("210,00")
    expect(totals).to_contain_text("1.319,00")

    app.click("#uitgeven-knop")
    app.click("#uitgeven button[value=uitgeven]", timeout=30000)
    expect(app.locator(".pill-final").first).to_be_visible()
    invoice = Document.objects.get()
    totals_stored = (invoice.subtotal_cents, invoice.tax_cents, invoice.total_cents)
    assert totals_stored == (110000, 21900, 131900)
    expect(app.locator("dl.totals")).to_contain_text("9% btw")
    expect(app.locator("dl.totals")).to_contain_text("21% btw")


def test_a_verlegd_line_is_issued_with_the_text_from_the_settings(app, contact):
    """Btw verlegd (SPEC.md M18): a choice per line; issuing without the
    text says where to fill it in."""
    app.goto(app.base + "/facturen/nieuw/")
    picker = app.locator("input[role=combobox]")
    picker.fill("korrel")
    picker.press("Enter")
    line = app.locator("[data-formset-forms=lines] .line").first
    line.locator("textarea[name$=-description]").fill("Advies")
    line.locator("input[name$=-unit_price_cents]").fill("500")
    line.locator("select[name$=-tax_rate_bp]").select_option("verlegd")
    expect(app.locator("#totalen")).to_contain_text("500,00")

    app.click("#uitgeven-knop")
    app.click("#uitgeven button[value=uitgeven]", timeout=30000)
    expect(app.locator("body")).to_contain_text("Vul eerst de tekst bij btw verlegd in")
    assert Document.objects.get().status == "draft"

    business = Settings.load()
    business.reverse_charge_text = "Btw verlegd (voorbeeldtekst)."
    business.save()
    app.click("#uitgeven-knop")
    app.click("#uitgeven button[value=uitgeven]", timeout=30000)
    expect(app.locator(".pill-final").first).to_be_visible()
    expect(app.locator("table")).to_contain_text("verlegd")
    invoice = Document.objects.get()
    assert invoice.reverse_charge_text_snapshot == "Btw verlegd (voorbeeldtekst)."
    assert (invoice.tax_cents, invoice.total_cents) == (0, 50000)


def test_the_t_a_v_line_follows_the_customer_and_lands_on_the_pdf(app, contact):
    # As in Moneybird: a contact has persons, a document picks one.
    from huismus.contacts.models import Contact, ContactPerson

    contact.attention = "Joke Jansen"
    contact.save()
    ContactPerson.objects.create(contact=contact, name="Piet de Boer")
    other = Contact.objects.create(company_name="Studio Noordwind", city="Zwolle")
    ContactPerson.objects.create(contact=other, name="Anna Smit")

    app.goto(app.base + "/facturen/nieuw/")
    picker = app.locator("input[role=combobox]")
    picker.fill("korrel")
    picker.press("Enter")
    choice = app.locator("#aan-tav select")
    expect(choice).to_have_value("Joke Jansen")
    choice.select_option("Piet de Boer")

    picker.fill("noordwind")
    picker.press("Enter")
    expect(app.locator("#aan-adres")).to_contain_text("Zwolle")
    expect(choice).to_have_value("")
    expect(choice.locator("option")).to_have_text(["Niemand", "Anna Smit"])
    choice.select_option("Anna Smit")

    line = app.locator("[data-formset-forms=lines] .line").first
    line.locator("textarea[name$=-description]").fill("Uren")
    line.locator("input[name$=-unit_price_cents]").fill("85")
    app.click("button[value=opslaan]")
    expect(app).to_have_url(re.compile(r"/facturen/\d+/"))
    expect(app.locator("#aan-tav select")).to_have_value("Anna Smit")
    assert Document.objects.get().attention == "Anna Smit"


def test_saving_while_the_live_totals_are_on_their_way_waits_for_them(app, contact):
    # The browser sends the form itself (app.js). Leaving the page would cut
    # off the live totals still underway, which htmx reports as an error
    # (the app fixture fails on it); so the form waits for them.
    held = []

    def hold_the_totals(route):
        held.append(route)

    app.route("**/facturen/nieuw/voorbeeld/", hold_the_totals)
    app.goto(app.base + "/facturen/nieuw/")
    picker = app.locator("input[role=combobox]")
    line = app.locator("[data-formset-forms=lines] .line").first
    # The first change sends them; the others queue behind it.
    with app.expect_request("**/facturen/nieuw/voorbeeld/"):
        picker.fill("korrel")
        picker.press("Enter")
        line.locator("input[name$=-unit_price_cents]").fill("85")
        line.locator("textarea[name$=-description]").fill("Uren")

    app.get_by_role("button", name="Concept opslaan").click(no_wait_after=True)
    # Without the wait, the save is there within a few milliseconds.
    app.wait_for_timeout(300)
    assert Document.objects.count() == 0
    for route in held:
        route.continue_()

    expect(app.locator(".flash-success").first).to_contain_text("Concept opgeslagen")
    assert Document.objects.get().lines.get().description == "Uren"


def test_a_request_whose_element_is_gone_does_not_hold_up_the_forms(app):
    # BUGS-BY-HAND.md, 2026-11-13: in the desktop app "Koppel met Claude"
    # did nothing. An htmx request had gone out from an element that was gone
    # by the time its answer came (a part that fetches itself every few
    # seconds, replaced by a boosted page change). htmx tells only that
    # element, so the document never heard the request had ended, and every
    # form after it waited for it, for as long as the window stayed open.
    held = []
    app.route("**/vastgelopen/", lambda route: held.append(route))
    app.goto(app.base + "/instellingen/ai-assistenten/")
    with app.expect_request("**/vastgelopen/"):
        app.evaluate(
            """() => {
                const part = document.createElement("div");
                part.setAttribute("hx-get", "/vastgelopen/");
                part.setAttribute("hx-trigger", "load");
                document.body.append(part);
                htmx.process(part);
            }"""
        )
    app.evaluate("() => document.querySelector('[hx-get=\"/vastgelopen/\"]').remove()")
    held[0].fulfill(status=200, body="")

    app.get_by_role("button", name="Koppelen").click()
    expect(app.locator("#sleutel")).to_be_attached()


def test_a_form_sent_once_ignores_the_next_click_until_back(app):
    # A double click made the browser cut off the first request and send the
    # form again; after "Leegmaken" or "Terugzetten" the second one found the
    # database already replaced (BUGS-BY-HAND.md). Every POST form: the first
    # one goes, the next is stopped, and "back" (pageshow) makes the page
    # usable again. A listener after app.js's sees what it decided.
    app.goto(app.base + "/")
    prevented = app.evaluate(
        """() => {
            const form = [...document.querySelectorAll("form[method=post]")]
                .find((f) => f.textContent.includes("Probeer met nepdata"));
            const seen = [];
            document.addEventListener("submit", (event) => {
                seen.push(event.defaultPrevented);
                event.preventDefault();  // keep this page for the next step
            }, true);
            form.requestSubmit();
            form.requestSubmit();
            window.dispatchEvent(new PageTransitionEvent("pageshow", { persisted: true }));
            form.requestSubmit();
            // A form whose answer opens in a new tab (the editor's
            // "Voorbeeld-pdf") leaves nothing: it stays clickable.
            window.dispatchEvent(new PageTransitionEvent("pageshow", { persisted: true }));
            const tab = document.createElement("button");
            tab.formTarget = "_blank";
            form.append(tab);
            form.requestSubmit(tab);
            form.requestSubmit(tab);
            form.requestSubmit();
            return seen;
        }"""
    )
    assert prevented == [False, True, False, False, False, False]


def test_tab_in_the_last_cell_adds_a_line(app):
    app.goto(app.base + "/facturen/nieuw/")
    lines = app.locator("[data-formset-forms=lines] .line")
    expect(lines).to_have_count(1)
    lines.first.locator("select").focus()
    app.keyboard.press("Tab")
    expect(lines).to_have_count(2)
    expect(lines.nth(1).locator("textarea[name$=-description]")).to_be_focused()


APPEARANCE = "/instellingen/weergave/"


def _save_appearance(page, *labels):
    """Instellingen → Weergave: click each choice by its visible label (the
    radios themselves are hidden inside .seg), then Opslaan / Save."""
    page.goto(page.base + APPEARANCE)
    for label in labels:
        page.locator("#weergave label", has_text=label).click()
    page.locator("button[type=submit][form=weergave]").click()


def test_switching_language_translates_the_page_and_sets_lang(app):
    _save_appearance(app, "English")
    expect(app.locator("html")).to_have_attribute("lang", "en")
    expect(app.locator("h1")).to_have_text("Appearance")
    expect(app.locator(".toast")).to_be_visible()
    expect(app.locator(".sidebar .nav a").nth(1)).to_have_text("Invoices")

    app.locator(".sidebar .nav a", has_text="Invoices").click()
    expect(app.locator("h1")).to_have_text("Invoices")
    expect(app.locator("html")).to_have_attribute("lang", "en")

    _save_appearance(app, "Nederlands")
    expect(app.locator("html")).to_have_attribute("lang", "nl")
    expect(app.locator("h1")).to_have_text("Weergave")


def _background(page):
    return page.evaluate("getComputedStyle(document.body).backgroundColor")


def test_the_paper_of_a_document_stays_white_in_dark(app, contact):
    # The owner, 2026-11-15: on dark paper a logo made for white disappears, and the
    # page suggests the invoice itself comes out dark.
    app.emulate_media(color_scheme="dark")
    app.goto(app.base + "/facturen/nieuw/")
    paper = app.locator("article.paper")
    expect(paper).to_be_visible()

    def style(selector, prop):
        return app.evaluate(
            "([s, p]) => getComputedStyle(document.querySelector(s))[p]", [selector, prop]
        )

    assert _background(app) != "rgb(255, 255, 255)"  # the page around it is dark
    assert style("article.paper", "backgroundColor") == "rgb(255, 255, 255)"
    assert style("article.paper", "color") == "rgb(12, 35, 37)"
    # What you type on the paper is dark on white too.
    assert style("article.paper .input", "backgroundColor") == "rgb(255, 255, 255)"
    assert style("article.paper .input", "color") == "rgb(12, 35, 37)"


def test_a_chosen_theme_beats_the_system_and_stays_after_a_reload(app, browser):
    # A tester, 2026-10-31: Huismus only followed the system's light/dark.
    app.emulate_media(color_scheme="light")
    light = _background(app)

    _save_appearance(app, "Donker")
    expect(app.locator("html")).to_have_attribute("data-theme", "dark")
    dark = _background(app)
    assert dark != light
    expect(app.locator("#weergave input[name=theme][value=dark]")).to_be_checked()

    # Through a page swap (hx-boost) and a reload the choice stays.
    app.locator(".sidebar .nav a", has_text="Facturen").click()
    expect(app.locator("h1")).to_have_text("Facturen")
    app.reload()
    expect(app.locator("html")).to_have_attribute("data-theme", "dark")
    assert _background(app) == dark

    # Kept for the user, not the browser: a second browser sees it too.
    other = browser.new_context(locale="nl-NL", color_scheme="light")
    other.add_cookies(app.context.cookies())
    page = other.new_page()
    page.goto(app.base + "/")
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    other.close()

    # Light while the system is dark, and back to the system.
    app.emulate_media(color_scheme="dark")
    _save_appearance(app, "Licht")
    expect(app.locator("html")).to_have_attribute("data-theme", "light")
    assert _background(app) == light
    _save_appearance(app, "Systeem")
    expect(app.locator("#weergave input[name=theme][value='']")).to_be_checked()
    expect(app.locator("html")).not_to_have_attribute("data-theme", re.compile(".*"))
    assert _background(app) == dark


def _focus_line(page, selector):
    """The outline an element shows when the keyboard puts the focus on it."""
    page.keyboard.press("Tab")  # the keyboard was used last, so focus() shows the line
    page.locator(selector).first.focus()
    return page.locator(selector).first.evaluate(
        """el => {
            const s = getComputedStyle(el);
            return {shown: el.matches(':focus-visible'), style: s.outlineStyle,
                    width: s.outlineWidth, colour: s.outlineColor, offset: s.outlineOffset};
        }"""
    )


def test_a_ghost_button_shows_the_same_focus_line_as_a_link(app):
    # #151: without an edge or a fill, the soft ring of .btn was hard to see on a
    # ghost button. It now gets the full line of a link (:focus-visible in huismus.css):
    # 2px, in --primary, 2px away. Written out here and not measured on a link: WebKit
    # reports another width for a link that got the focus from a script.
    _save_appearance(app, "Nederlands")  # a toast, with its ghost ×
    primary = app.evaluate(
        """() => { const probe = document.createElement('i');
                   probe.style.color = 'var(--primary)'; document.body.append(probe);
                   const colour = getComputedStyle(probe).color; probe.remove(); return colour; }"""
    )
    line = {"shown": True, "style": "solid", "width": "2px", "colour": primary, "offset": "2px"}
    assert _focus_line(app, "button.btn-ghost[type=reset]") == line
    assert _focus_line(app, ".toast button.btn-ghost") == line


def test_the_bin_of_an_invoice_line_shows_that_focus_line_and_a_click_shows_none(app, contact):
    # The bin is a ghost label around a hidden checkbox: the line is on the label.
    app.goto(app.base + "/facturen/nieuw/")
    bin_ = app.locator("label.remove-toggle").first
    app.keyboard.press("Tab")
    bin_.locator("input").focus()
    line = bin_.evaluate(
        """el => { const s = getComputedStyle(el);
                   el.style.color = 'var(--primary)';
                   return [s.outlineStyle, s.outlineWidth, s.outlineOffset,
                           s.outlineColor === s.color]; }"""
    )
    assert line == ["solid", "2px", "2px", True]
    # Only for the keyboard: after a click there is no line.
    app.goto(app.base + APPEARANCE)
    button = app.locator("button.btn-ghost[type=reset]")
    button.click()
    expect(button).to_be_focused()
    assert button.evaluate("el => getComputedStyle(el).outlineStyle") == "none"


def test_a_quiet_delete_button_shows_a_full_focus_line_too(app):
    # Same problem, same line, in the button's own red (PO, 2026-11-20).
    app.goto(app.base + APPEARANCE)
    app.evaluate(
        """() => document.querySelector('main').insertAdjacentHTML('beforeend',
            '<button type="button" class="btn btn-danger-quiet" id="weg">Verwijderen…</button>')"""
    )
    line = _focus_line(app, "#weg")
    assert line["shown"] and (line["style"], line["width"], line["offset"]) == (
        "solid",
        "2px",
        "2px",
    )
    danger = app.evaluate("getComputedStyle(document.querySelector('#weg')).color")
    assert line["colour"] == danger


def test_the_sidebar_and_more_menu_have_no_switches_left(app):
    # Taal en thema moved to Instellingen → Weergave (huismus-intern/besluiten.md,
    # 2026-10-31): linksonder only Hulp and Uitloggen.
    expect(app.locator(".sidebar-foot form.lang")).to_have_count(0)
    expect(app.locator(".sidebar-foot")).to_contain_text("Hulp")
    expect(app.locator(".sidebar-foot")).to_contain_text("Uitloggen")
    app.set_viewport_size({"width": 360, "height": 740})
    app.click(".tabbar button[popovertarget=meer-menu]")
    expect(app.locator("#meer-menu form.lang")).to_have_count(0)
    expect(app.locator("#meer-menu")).to_contain_text("Uitloggen")


def test_live_search_filters_and_keeps_focus(app, contact):
    from huismus.contacts.models import Contact

    Contact.objects.create(company_name="Studio Noordwind", city="Groningen")
    app.goto(app.base + "/contacten/")
    search = app.locator("input[name=q]")
    search.press_sequentially("noord")
    expect(app.locator("#contacten-tabel")).to_contain_text("Studio Noordwind")
    expect(app.locator("#contacten-tabel")).not_to_contain_text("Bakkerij De Korrel")
    expect(search).to_be_focused()


@pytest.mark.parametrize("path", ["/contacten/", "/facturen/", "/offertes/", "/uitgaven/"])
def test_clearing_a_live_search_leaves_one_q_in_the_address(app, history, path):
    # With hx-get="" htmx built on the current address, so after typing
    # and clearing it read ?q=Bakkerij&q= (found by verify-e2e, 2026-10-30).
    # history: an empty list shows no search field.
    app.goto(app.base + path)
    search = app.locator("input[name=q]")
    search.press_sequentially("ba")
    expect(app).to_have_url(re.compile(r"[?&]q=ba(&|$)"))
    search.fill("")
    expect(app).to_have_url(re.compile(r"[?&]q=(&|$)"))
    assert parse_qs(urlparse(app.url).query, keep_blank_values=True)["q"] == [""], app.url


def test_on_a_phone_the_contact_search_spans_the_card_after_a_tab_switch_and_archiving(
    app, contact
):
    # A hidden "Zoeken…" next to the field took its room (2026-10-30).
    app.set_viewport_size({"width": 390, "height": 800})

    def field_fills_the_toolbar():
        return app.evaluate(
            """() => {
                const toolbar = document.querySelector('.toolbar');
                const style = getComputedStyle(toolbar);
                const room = toolbar.clientWidth
                    - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
                const field = document.querySelector('.toolbar .input-affix');
                return Math.abs(field.getBoundingClientRect().width - room) <= 1;
            }"""
        )

    app.goto(app.base + "/contacten/")
    assert field_fills_the_toolbar()
    app.get_by_role("button", name="Archiveren").click()
    expect(app.locator("#contacten-tabel")).to_contain_text("Al je klanten zijn gearchiveerd")
    assert field_fills_the_toolbar()
    app.locator(".tabs .tab", has_text="Gearchiveerd").click()
    expect(app).to_have_url(re.compile(r"archived=1"))
    assert field_fills_the_toolbar()
    app.get_by_role("button", name="Dearchiveren").click()
    expect(app.locator(".tabs .tab", has_text="Actief")).to_contain_text("1")
    assert field_fills_the_toolbar()


def test_keyboard_shortcut_n_opens_a_new_invoice(app):
    app.goto(app.base + "/facturen/")
    app.keyboard.press("n")
    expect(app).to_have_url(app.base + "/facturen/nieuw/")


def test_moneybird_import_dry_run_then_commit_without_choosing_files_again(app):
    app.goto(app.base + "/importeren/")
    app.set_input_files("input[name=files]", str(FIXTURES / "lindeboom_communicatie_2019.zip"))
    _send_import(app, "button.btn-lg[type=submit]")

    expect(app.locator(".mode-banner")).to_contain_text("Proefdraai")
    expect(app.locator(".file-item").first).to_contain_text("Klanten")
    assert Document.objects.count() == 0

    _send_import(app, "button[form=doorvoeren]")
    expect(app.locator("h1")).to_have_text("Je administratie is verhuisd")
    assert Document.objects.filter(kind="invoice").count() == 13


def test_the_dry_run_file_rows_stay_readable_with_many_tabs(app):
    # Met de hand gevonden (BUGS-BY-HAND.md): een export met veel tabbladen
    # kneep de naam tot "l.." en schoof de grootte over de lijst met tabbladen.
    app.goto(app.base + "/importeren/")
    zips = sorted(FIXTURES.glob("lindeboom_communicatie_*.zip"))
    app.set_input_files("input[name=files]", [str(z) for z in zips])
    _send_import(app, "button.btn-lg[type=submit]")
    expect(app.locator(".mode-banner")).to_contain_text("Proefdraai")

    for width in (390, 900, 1280):
        app.set_viewport_size({"width": width, "height": 900})
        problems = app.locator(".file-list").evaluate(
            """list => [...list.querySelectorAll('.file-item')].flatMap(item => {
                const name = item.querySelector('.f-name');
                const meta = item.querySelector('.f-meta');
                const arrow = item.querySelector('.f-arrow');
                const out = [];
                if (name.scrollWidth > name.clientWidth + 1)
                    out.push('naam afgekapt: ' + name.textContent);
                const lines = meta.getClientRects().length;
                if (lines > 1) out.push('grootte over ' + lines + ' regels: ' + meta.textContent);
                const a = meta.getBoundingClientRect(), b = arrow.getBoundingClientRect();
                const overlaps = a.left < b.right && b.left < a.right
                    && a.top < b.bottom && b.top < a.bottom;
                if (overlaps) out.push('grootte over tabbladen: ' + name.textContent);
                return out;
            })"""
        )
        assert problems == [], f"{width}px: {problems}"


def test_moneybird_import_counts_names_a_discount_and_keeps_the_export(app):
    # Besluit 2026-11-02, "Moneybird-import verliest nooit stil gegevens".
    from huismus.imports.models import ImportedRow

    app.goto(app.base + "/importeren/")
    app.set_input_files("input[name=files]", str(FIXTURES / "lindeboom_communicatie_2014.zip"))
    _send_import(app, "button.btn-lg[type=submit]")

    quotes = app.locator("details.report", has_text="Offertes")
    expect(quotes.locator(".stat-chip").first).to_have_text("14in de export")
    expect(quotes).to_have_attribute("open", "")
    expect(quotes.locator("h3", has_text="Korting")).to_be_visible()
    expect(quotes).to_contain_text("Offerte 2013-0011")

    _send_import(app, "button[form=doorvoeren]")
    expect(app.locator(".celebrate")).to_contain_text(
        "Je originele export staat bewaard in Huismus, ook in je back-ups."
    )
    assert ImportedRow.objects.filter(sheet="offertes_export").count() == 14


def test_moneybird_import_names_a_column_huismus_does_not_know(app, tmp_path):
    import zipfile

    import openpyxl

    source = FIXTURES / "lindeboom_communicatie_2021.zip"
    export = tmp_path / source.name
    with zipfile.ZipFile(source) as zin, zipfile.ZipFile(export, "w") as zout:
        for item in zin.infolist():
            content = zin.read(item)
            if item.filename.endswith("/verkoopfacturen_export.xlsx"):
                workbook = openpyxl.load_workbook(BytesIO(content))
                workbook.active.cell(
                    row=1, column=workbook.active.max_column + 1, value="kostenplaats"
                )
                buffer = BytesIO()
                workbook.save(buffer)
                content = buffer.getvalue()
            zout.writestr(item, content)

    app.goto(app.base + "/importeren/")
    app.set_input_files("input[name=files]", str(export))
    _send_import(app, "button.btn-lg[type=submit]")

    expect(app.locator("details.report", has_text="Let op")).to_contain_text(
        "In verkoopfacturen_export.xlsx staat een kolom die Huismus niet kent: kostenplaats. "
        "Huismus neemt hem niet over, maar bewaart hem wel."
    )


def test_mobile_tab_bar_and_more_menu(app):
    app.set_viewport_size({"width": 360, "height": 740})
    app.goto(app.base + "/")
    expect(app.locator(".sidebar")).to_be_hidden()
    app.click(".tabbar button[popovertarget=meer-menu]")
    app.locator("#meer-menu a", has_text="Klanten").click()
    expect(app).to_have_url(app.base + "/contacten/")
    width = app.evaluate("document.documentElement.scrollWidth")
    assert width <= 360


def test_rapporten_opens_the_year_overview_on_desktop_and_phone(app):
    app.goto(app.base + "/")
    app.locator(".sidebar a", has_text="Rapporten").click()
    expect(app).to_have_url(app.base + "/rapporten/jaaroverzicht/")
    expect(app.locator(".sidebar a[aria-current=page]")).to_have_text("Rapporten")

    app.set_viewport_size({"width": 360, "height": 740})
    app.goto(app.base + "/")
    app.click(".tabbar button[popovertarget=meer-menu]")
    app.locator("#meer-menu a", has_text="Rapporten").click()
    expect(app).to_have_url(app.base + "/rapporten/jaaroverzicht/")
    expect(app.locator(".tabbar button[popovertarget=meer-menu]")).to_have_attribute(
        "aria-current", "page"
    )


def test_on_a_phone_the_plus_offers_what_nieuw_does(app):
    # Asked by hand, 2026-11-04: the + only made an invoice; a new expense
    # hid under Meer.
    app.set_viewport_size({"width": 360, "height": 740})
    app.goto(app.base + "/facturen/")
    app.click(".tabbar .fab")
    menu = app.locator("#plus-menu")
    expect(menu.locator("a")).to_have_text(["Factuur", "Offerte", "Klant", "Uitgave"])
    menu.get_by_role("link", name="Uitgave").click()
    expect(app).to_have_url(app.base + "/uitgaven/nieuw/")
    app.click(".tabbar button[popovertarget=meer-menu]")
    expect(app.locator("#meer-menu")).not_to_contain_text("Nieuwe")


def test_on_a_phone_the_language_is_set_under_instellingen(app):
    app.set_viewport_size({"width": 360, "height": 740})
    app.goto(app.base + "/facturen/")
    app.click(".tabbar button[popovertarget=meer-menu]")
    app.locator("#meer-menu a", has_text="Instellingen").click()
    app.locator(".settings-list a", has_text="Weergave").click()
    expect(app).to_have_url(app.base + APPEARANCE)
    app.locator("#weergave label", has_text="English").click()
    app.locator("button[type=submit][form=weergave]").click()

    expect(app.locator("html")).to_have_attribute("lang", "en")
    expect(app.locator("h1")).to_have_text("Appearance")
    assert app.evaluate("document.documentElement.scrollWidth") <= 360


def test_on_a_phone_the_language_works_by_touch_and_survives_a_restart(app, browser, browser_name):
    # Found by hand, 2026-10-31: on a phone the language didn't stick. A phone
    # 390 px wide with touch, like an iPhone: tap English, tap Opslaan.
    # Firefox has no mobile mode in Playwright; touch it does have.
    phone_args = {
        "viewport": {"width": 390, "height": 844},
        "has_touch": True,
        "locale": "nl-NL",
        "service_workers": "block",
    }
    if browser_name != "firefox":
        phone_args["is_mobile"] = True
    phone = browser.new_context(**phone_args)
    phone.add_cookies(app.context.cookies())
    page = phone.new_page()
    page.goto(app.base + APPEARANCE)
    page.locator("#weergave label", has_text="English").tap()
    page.locator("button[type=submit][form=weergave]").tap()
    expect(page.locator("h1")).to_have_text("Appearance")

    # The phone closes the browser (or the app on the home screen) and
    # forgets every cookie without an expiry, which Playwright reports as
    # expires -1. Huismus sets none: such a cookie is a choice the phone
    # loses (BUGS-BY-HAND.md).
    cookies = phone.cookies()
    assert [cookie["name"] for cookie in cookies if cookie["expires"] <= 0] == []
    phone.close()
    phone = browser.new_context(**phone_args)
    phone.add_cookies(cookies)
    page = phone.new_page()
    page.goto(app.base + "/facturen/")
    expect(page.locator("h1")).to_have_text("Invoices")

    # And back to Dutch the same way.
    page.goto(app.base + APPEARANCE)
    page.locator("#weergave label", has_text="Nederlands").tap()
    page.locator("button[type=submit][form=weergave]").tap()
    expect(page.locator("h1")).to_have_text("Weergave")
    phone.close()


def test_django_admin_works_under_the_page_policy(app):
    # The admin has templates of its own; a script or style they need but
    # the Content-Security-Policy (core.middleware) blocks shows up as a
    # console error, which the `app` fixture fails on.
    from django.contrib.auth import get_user_model

    get_user_model().objects.filter(username="freelancer").update(is_staff=True, is_superuser=True)
    # Django's own jQuery listens for "unload", which Chromium refuses by
    # default since about version 158 (its unload deprecation); the admin
    # works without it. Not a policy of Huismus, so not a reason to fail.
    app.tolerate.append("unload is not allowed")
    app.goto(app.base + "/admin/auth/user/")
    expect(app.locator("#result_list")).to_contain_text("freelancer")


def test_htmx_never_evaluates_code_from_a_page(app):
    # hx-on, js: values and <script> in swapped-in HTML would all run code
    # taken from a page; Huismus uses none of them (base.html).
    app.goto(app.base + "/facturen/")
    app.wait_for_function("window.htmx !== undefined")
    config = app.evaluate("({eval: htmx.config.allowEval, scripts: htmx.config.allowScriptTags})")
    assert config == {"eval": False, "scripts": False}


def test_moneybird_dry_run_can_be_cancelled(app):
    app.goto(app.base + "/importeren/")
    app.set_input_files("input[name=files]", str(FIXTURES / "lindeboom_communicatie_2019.zip"))
    _send_import(app, "button.btn-lg[type=submit]")
    expect(app.locator(".mode-banner")).to_contain_text("Proefdraai")

    app.click("form[action$='annuleren/'] button")

    expect(app).to_have_url(app.base + "/importeren/")
    expect(app.locator("body")).to_contain_text("Import geannuleerd")
    assert Document.objects.count() == 0


def test_the_submit_button_shows_a_spinner_while_the_request_runs(app):
    # A dry run of years of exports on a Pi takes a while, and without a
    # spinner the page looked like nothing was happening. The browser sends
    # the form itself (app.js), and while it waits for the next page
    # Playwright can't look at the old one, so a listener that runs after
    # app.js's reports the button's state at the moment the form is sent.
    app.goto(app.base + "/importeren/")
    reports = []
    app.on("console", lambda message: reports.append(message.text))
    app.evaluate(
        """document.addEventListener("submit", (event) => {
            const button = event.submitter;
            const spinner = getComputedStyle(button.querySelector(".spinner")).display;
            console.log(`${button.classList.contains("is-loading")} ${spinner}`);
        }, true)"""
    )
    app.set_input_files("input[name=files]", str(FIXTURES / "lindeboom_communicatie_2019.zip"))
    _send_import(app, "button.btn-lg[type=submit]")

    expect(app.locator(".mode-banner")).to_contain_text("Proefdraai")
    loading, spinner = reports[0].split()
    assert loading == "true"
    assert spinner != "none"


def test_the_dry_run_proposes_settings_from_the_export_and_saves_what_you_confirm(app):
    from huismus.business.models import Settings

    app.goto(app.base + "/importeren/")
    app.set_input_files("input[name=files]", str(FIXTURES / "lindeboom_communicatie_2019.zip"))
    _send_import(app, "button.btn-lg[type=submit]")

    number_format = app.locator("input[name='settings-invoice_number_format']")
    expect(number_format).to_have_value("{customer}{seq:04d}")
    app.fill("input[name='settings-phone']", "020 123 4567")
    _send_import(app, "button[form=doorvoeren]")

    expect(app.locator("h1")).to_have_text("Je administratie is verhuisd")
    settings = Settings.load()
    assert settings.invoice_number_format == "{customer}{seq:04d}"
    assert settings.phone == "020 123 4567"


@pytest.mark.parametrize("path", ["/facturen/nieuw/", "/offertes/nieuw/"])
def test_new_contact_from_the_editor_returns_with_the_contact_chosen(app, contact, path):
    app.goto(f"{app.base}{path}")
    app.get_by_role("link", name="+ Nieuwe klant").click()
    app.wait_for_url(re.compile("/contacten/nieuw/"))
    app.locator("input[name=company_name]").fill("Studio Noordwind")
    app.get_by_role("button", name=re.compile("Opslaan en terug")).click()
    app.wait_for_url(re.compile(re.escape(path)))
    expect(app.locator("#id_contact option:checked")).to_have_text("Studio Noordwind")


def test_more_fields_of_a_customer_unfold_and_never_hide_a_refused_one(app):
    app.goto(f"{app.base}/contacten/nieuw/")
    app.fill("[name=company_name]", "Studio Noordwind")
    terms = app.locator("[name=payment_terms_days]")
    expect(terms).to_be_hidden()
    more = app.locator("#meer-gegevens > summary")
    more.click()
    terms.fill("-1")
    more.click()
    expect(terms).to_be_hidden()

    # The browser refuses -1: the fold opens, so you see which field it is.
    app.get_by_role("button", name="Opslaan").click()
    expect(terms).to_be_visible()
    expect(terms).to_be_focused()

    terms.fill("14")
    app.get_by_role("button", name="Opslaan").click()
    app.wait_for_url(re.compile(r"/contacten/\d+/$"))
    expect(app.locator("[name=payment_terms_days]")).to_be_visible()


def test_a_link_in_the_editor_does_not_carry_the_form_along(app):
    # A boosted link inside a form made htmx send every field of the
    # invoice, CSRF token included, in the address of the next page:
    # "Tekst aanpassen" under the KOR text opened /instellingen/kor/?csrf…
    settings = Settings.load()
    settings.kor_enabled = True
    settings.save()
    app.goto(f"{app.base}/facturen/nieuw/")
    app.get_by_role("link", name="Tekst aanpassen").click()
    app.wait_for_url(re.compile("/instellingen/kor/"))
    assert app.url == f"{app.base}/instellingen/kor/"
    expect(app.locator("h1")).to_have_text("Btw")


def test_only_the_sidebar_morphs_between_pages(app):
    # A view-transition-name on content that differs in size from page to
    # page makes the browser stretch the old page into the new one: it looked
    # like zooming out and in at every menu click.
    for path in ["/", "/facturen/", "/offertes/"]:
        app.goto(app.base + path)
        names = app.evaluate(
            """() => [...document.querySelectorAll("*")]
                .map(el => getComputedStyle(el).viewTransitionName)
                .filter(name => name && name !== "none" && name !== "root")"""
        )
        assert names == ["sidebar"], f"{path}: {names}"


def _kor_on():
    # The KOR card of Instellingen → Btw shows only while the KOR is chosen.
    settings = Settings.load()
    settings.kor_enabled = True
    settings.kor_text = "Vrijgesteld van btw (KOR)."
    settings.save()


@pytest.mark.parametrize("width", [390, 1440])
def test_a_settings_topic_opens_from_the_overview_and_saves_on_its_own_page(app, width):
    app.set_viewport_size({"width": width, "height": 800})
    app.goto(app.base + "/instellingen/")
    card = app.get_by_role("link", name="Btw", exact=True)
    expect(card).to_contain_text("Btw op je facturen")

    card.click()
    expect(app.locator("h1")).to_have_text("Btw")
    app.get_by_label("Nee, ik gebruik de KOR").check()
    app.get_by_role("button", name="Opslaan", exact=True).click()

    expect(app.get_by_text("Facturen die je al uitgaf, blijven zoals ze zijn.")).to_be_visible()
    expect(app).to_have_url(f"{app.base}/instellingen/kor/")
    # On a phone the three-line message covers the way back for a moment.
    app.goto(app.base + "/instellingen/")
    expect(app.get_by_role("link", name="Btw", exact=True)).to_contain_text("KOR · grens")
    assert Settings.load().kor_enabled


def test_the_kor_limit_field_shows_and_takes_a_dutch_amount(app):
    # huismus-intern/besluiten.md 2026-10-29: "20.000,00", not "20000.00", in every
    # browser engine (a number input could not show it at all).
    _kor_on()
    app.goto(app.base + "/instellingen/kor/")
    limit = app.locator("#id_kor_limit_cents")
    expect(limit).to_have_value("20.000,00")

    limit.fill("25.000,50")
    app.get_by_role("button", name="Opslaan", exact=True).click()

    expect(app.get_by_text("Instellingen opgeslagen.")).to_be_visible()
    expect(app.locator("#id_kor_limit_cents")).to_have_value("25.000,50")
    assert Settings.load().kor_limit_cents == 2_500_050


def test_an_unclear_amount_gets_an_example(app):
    _kor_on()
    app.goto(app.base + "/instellingen/kor/")
    app.locator("#id_kor_limit_cents").fill("1,2,3")
    app.get_by_role("button", name="Opslaan", exact=True).click()

    expect(app.locator("main")).to_contain_text("Vul een bedrag in, zoals 1.250,00.")
    expect(app.locator("#id_kor_limit_cents")).to_have_value("1,2,3")
    assert Settings.load().kor_limit_cents == 2_000_000


def test_a_long_line_description_is_fully_readable(app, contact):
    long_text = (
        "Webdesign en ontwikkeling van de nieuwe website, inclusief ontwerp, bouw en overdracht. "
        * 3
    )
    app.goto(app.base + "/facturen/nieuw/")
    description = app.locator("textarea.line-desc").first
    short_height = description.evaluate("el => el.clientHeight")

    description.fill(long_text)

    # Grown to its text: nothing is cut off, so nothing needs scrolling.
    expect(description).to_have_value(long_text)
    assert description.evaluate("el => el.clientHeight") > short_height * 2
    assert description.evaluate("el => el.scrollHeight <= el.clientHeight + 1")
    for width in (1280, 390):  # the layout switches to stacked fields on a narrow paper
        app.set_viewport_size({"width": width, "height": 900})
        assert description.evaluate("el => el.scrollHeight <= el.clientHeight + 1")


LINE_FIELDS = ("description", "quantity", "unit", "unit_price_cents", "tax_rate_bp")


def test_a_line_is_one_row_of_visible_fields(app, contact):
    """BUGS-BY-HAND.md, "Factuurregel": the figures sat a row below the description,
    and empty fields had no border, so you couldn't see where to click."""
    app.set_viewport_size({"width": 1280, "height": 900})
    app.goto(app.base + "/facturen/nieuw/")
    fields = [app.locator(f"[name=lines-0-{name}]") for name in LINE_FIELDS]

    tops = [round(field.bounding_box()["y"]) for field in fields]
    assert len(set(tops)) == 1, dict(zip(LINE_FIELDS, tops, strict=True))

    for width in (1280, 390):
        app.set_viewport_size({"width": width, "height": 900})
        for name, field in zip(LINE_FIELDS, fields, strict=True):
            # Empty and not hovered: the border alone must show it's a field.
            border = field.evaluate("el => getComputedStyle(el).borderTopColor")
            assert border not in ("transparent", "rgba(0, 0, 0, 0)"), (width, name)


def test_a_draft_invoice_can_be_deleted_from_the_editor(app, contact):
    draft = Document.objects.create(kind="invoice", status="draft", contact=contact)
    app.goto(f"{app.base}/facturen/{draft.pk}/")

    app.get_by_role("button", name="Verwijderen").first.click()
    expect(app.locator("#verwijderen")).to_be_visible()
    app.locator("#verwijderen").get_by_role("button", name="Verwijderen").click()

    expect(app).to_have_url(app.base + "/facturen/")
    assert not Document.objects.filter(pk=draft.pk).exists()


def test_the_preview_pdf_opens_in_a_new_tab_and_saves_nothing(app, contact):
    app.goto(app.base + "/facturen/nieuw/")
    picker = app.locator("input[role=combobox]")
    picker.fill("korrel")
    picker.press("Enter")
    expect(app.locator("#aan-adres")).to_contain_text("Utrecht")
    app.locator("textarea[name$=-description]").first.fill("Voorbeeldwerk")
    app.locator("input[name$=-unit_price_cents]").first.fill("125.00")

    # Headless browsers have no PDF viewer, so the tab itself stays blank:
    # check that a new tab was opened and what the server answered.
    with (
        app.context.expect_page(),
        app.context.expect_event("response", lambda r: "voorbeeld-pdf" in r.url) as answer,
    ):
        app.get_by_role("button", name="Voorbeeld-pdf").click()

    assert answer.value.status == 200
    assert answer.value.headers["content-type"] == "application/pdf"
    assert app.url == app.base + "/facturen/nieuw/"  # not loaded into the editor's own tab
    # The editor is still there with what was typed, and nothing was stored.
    expect(app.locator("textarea[name$=-description]").first).to_have_value("Voorbeeldwerk")
    assert Document.objects.count() == 0


def test_in_the_installed_app_the_preview_pdf_opens_over_the_editor(app, contact):
    # Playwright can't install the app: matchMedia says it is installed.
    from huismus.documents.models import DocumentLine

    draft = Document.objects.create(kind="invoice", status="draft", contact=contact)
    DocumentLine.objects.create(document=draft, description="Uren", unit_price_cents=10000)
    app.add_init_script(
        """const own = window.matchMedia.bind(window);
        window.matchMedia = (query) => query === "(display-mode: standalone)"
            ? { matches: true, media: query, addEventListener() {}, removeEventListener() {} }
            : own(query);"""
    )
    app.set_viewport_size({"width": 390, "height": 800})
    app.goto(f"{app.base}/facturen/{draft.pk}/")
    description = app.locator("textarea[name$=-description]").first
    description.fill("Voorbeeldwerk")
    dialog = app.locator("#voorbeeld-pdf")
    # Leaving the field sends the live totals once more (its change event).
    with app.expect_response(lambda r: r.url.endswith("/voorbeeld/")):
        description.blur()
    posts = []
    app.on("request", lambda r: posts.append(r.url) if r.method == "POST" else None)

    for close in ("button", "Escape", "backdrop"):
        app.locator(".actionbar-more-toggle").click()
        with app.expect_response(lambda r: "voorbeeld-pdf" in r.url) as answer:
            app.get_by_role("button", name="Voorbeeld-pdf").click()
        assert answer.value.headers["content-type"] == "application/pdf"
        expect(dialog).to_be_visible()
        frame = dialog.locator("iframe.pdf-frame")
        expect(frame).to_be_visible()
        assert frame.bounding_box()["width"] <= 390
        expect(dialog.get_by_role("button", name="Sluiten")).to_be_in_viewport()
        if close == "button":
            dialog.get_by_role("button", name="Sluiten").click()
        elif close == "Escape":
            app.keyboard.press("Escape")
        else:
            app.mouse.click(2, 2)  # beside the dialog
        expect(dialog).to_be_hidden()
        # Focus back on "Meer", whose menu held the button.
        expect(app.locator(".actionbar-more-toggle")).to_be_focused()
        # Still the editor, with what was typed.
        assert app.url == f"{app.base}/facturen/{draft.pk}/"
        expect(description).to_have_value("Voorbeeldwerk")
        expect(frame).to_have_count(0)

    # Only the preview was posted: no save, no live totals.
    assert posts and all("voorbeeld-pdf" in url for url in posts)
    # Nothing was saved: opened again, the old line is back. (Not reload():
    # Firefox then puts back what was typed in the form itself.)
    app.goto(f"{app.base}/facturen/{draft.pk}/")
    expect(app.locator("textarea[name$=-description]").first).to_have_value("Uren")
    assert DocumentLine.objects.get(document=draft).description == "Uren"


def test_an_issued_invoice_can_be_reopened_after_a_warning(app, contact):
    from huismus.documents.issuing import issue
    from huismus.documents.models import DocumentLine

    draft = Document.objects.create(kind="invoice", status="draft", contact=contact)
    DocumentLine.objects.create(
        document=draft, description="Uren", quantity="1", unit_price_cents=10000
    )
    invoice = issue(draft)
    app.goto(f"{app.base}/facturen/{invoice.pk}/")

    app.get_by_role("button", name="Toch bewerken…").click()
    dialog = app.locator("#heropenen")
    expect(dialog).to_be_visible()
    expect(dialog).to_contain_text("creditnota")
    dialog.get_by_role("button", name="Toch bewerken").click()

    expect(app.locator("#factuur")).to_be_visible()
    expect(app.locator(".flash-warning").first).to_contain_text(invoice.number)
    assert Document.objects.get(pk=invoice.pk).status == "draft"


@pytest.mark.parametrize("width", [1440, 390])
def test_the_last_invoice_can_be_deleted_after_a_warning(app, contact, width):
    from huismus.documents.issuing import issue
    from huismus.documents.models import DocumentLine

    first, last = (
        Document.objects.create(kind="invoice", status="draft", contact=contact) for _ in range(2)
    )
    for draft in (first, last):
        DocumentLine.objects.create(
            document=draft, description="Uren", quantity="1", unit_price_cents=10000
        )
        issue(draft)
    app.set_viewport_size({"width": width, "height": 800})
    app.goto(f"{app.base}/facturen/{first.pk}/")
    expect(app.get_by_role("button", name="Toch bewerken…")).to_be_visible()
    expect(app.get_by_role("button", name="Verwijderen…")).to_have_count(0)

    app.goto(f"{app.base}/facturen/{last.pk}/")
    app.get_by_role("button", name="Verwijderen…").click()
    dialog = app.locator("#verwijderen")
    expect(dialog).to_contain_text(last.number)
    dialog.get_by_role("button", name="Annuleren").click()
    expect(dialog).to_be_hidden()
    app.get_by_role("button", name="Verwijderen…").click()
    dialog.get_by_role("button", name="Verwijderen").click()

    expect(app.locator(".flash-success").first).to_contain_text(
        f"Nummer {last.number} is weer vrij"
    )
    assert list(Document.objects.values_list("pk", flat=True)) == [first.pk]


@pytest.mark.parametrize("width", [1440, 390])
def test_annuleren_after_toch_bewerken_puts_the_invoice_back(app, contact, width):
    # Saved changes too: "Annuleren" means never mind, all of it.
    from huismus.documents.issuing import issue
    from huismus.documents.models import DocumentLine

    draft = Document.objects.create(kind="invoice", status="draft", contact=contact)
    DocumentLine.objects.create(
        document=draft, description="Uren", quantity="1", unit_price_cents=10000
    )
    invoice = issue(draft)
    app.set_viewport_size({"width": width, "height": 800})
    app.goto(f"{app.base}/facturen/{invoice.pk}/")
    app.get_by_role("button", name="Toch bewerken…").click()
    app.locator("#heropenen").get_by_role("button", name="Toch bewerken").click()
    app.locator("textarea[name$=-description]").first.fill("Uren (aangepast)")
    app.get_by_role("button", name="Concept opslaan").click()
    expect(app.locator(".flash-success").first).to_contain_text("Concept opgeslagen")

    bar = app.locator(".actionbar")
    if width < 760:
        bar.get_by_role("button", name="Meer").click()
    bar.get_by_role("button", name="Annuleren").click()

    expect(app.locator(".flash-success").first).to_contain_text("weer zoals je hem uitgaf")
    expect(app.locator(".doc-table")).to_contain_text("Uren")
    expect(app.locator(".doc-table")).not_to_contain_text("aangepast")
    assert Document.objects.get(pk=invoice.pk).status == "issued"


# Playwright's offline emulation with a service worker is only dependable in
# Chromium.
@pytest.mark.only_browser("chromium")
@pytest.mark.browser_context_args(service_workers="allow")
def test_the_installed_app_shows_its_offline_page_without_a_connection(app):
    # The worker caches the offline page while installing, before it takes
    # control of this page.
    # Not wait_for_function: while it polls, Playwright evaluates its
    # predicate as a string, which the CSP (script-src 'self') refuses.
    # Never without a limit: a controllerchange missed under load hung the
    # whole test run. After 10 s a reload hands the page to the worker that
    # is active by then.
    controlled = app.evaluate(
        """() => navigator.serviceWorker.ready.then(() =>
            navigator.serviceWorker.controller ? true : new Promise((resolve) => {
                navigator.serviceWorker.addEventListener("controllerchange", () => resolve(true));
                setTimeout(() => resolve(false), 10000);
            }))"""
    )
    if not controlled:
        app.reload()
        assert app.evaluate("() => Boolean(navigator.serviceWorker.controller)")

    # Offline on purpose: Chromium logs the failed request as a console error
    # (the version in Claude Code's cloud containers does, at least).
    app.tolerate.append("ERR_INTERNET_DISCONNECTED")
    app.context.set_offline(True)
    app.goto(app.base + "/facturen/")
    expect(app.get_by_role("heading", name="Huismus is niet bereikbaar")).to_be_visible()

    app.context.set_offline(False)
    app.get_by_role("link", name="Opnieuw proberen").click()
    expect(app).to_have_url(app.base + "/")
    expect(app.locator(".sidebar")).to_be_visible()


def test_an_imported_invoice_s_pdf_page_switches_and_leads_back(app):
    # The original from Moneybird is a file from data/, not a generated
    # PDF. The PDF page opens on it, switches to the regenerated one, and
    # downloads either named after the number. 390 px: on a phone.
    from huismus.core.models import Attachment

    app.goto(app.base + "/importeren/")
    app.set_input_files("input[name=files]", str(FIXTURES / "lindeboom_communicatie_2019.zip"))
    _send_import(app, "button.btn-lg[type=submit]")
    _send_import(app, "button[form=doorvoeren]")
    expect(app.locator("h1")).to_have_text("Je administratie is verhuisd")

    invoice = Attachment.objects.filter(kind="original_pdf").first().document
    app.set_viewport_size({"width": 390, "height": 800})
    app.goto(app.base + f"/facturen/{invoice.pk}/")
    app.locator(".page-head a.btn", has_text="PDF").click()
    original = app.get_by_role("link", name="Origineel uit Moneybird")
    expect(original).to_have_attribute("aria-current", "page")
    expect(app.locator("iframe.pdf-frame")).to_have_attribute(
        "src", f"/facturen/{invoice.pk}/origineel/ingebed/"
    )
    with app.expect_download() as download:
        app.get_by_role("link", name="Downloaden").click()
    assert download.value.suggested_filename == f"{invoice.number}.pdf"

    app.get_by_role("link", name="Opnieuw gegenereerd").click()
    expect(app.locator("iframe.pdf-frame")).to_have_attribute(
        "src", f"/facturen/{invoice.pk}/pdf/ingebed/"
    )
    with app.expect_download() as download:
        app.get_by_role("link", name="Downloaden").click()
    assert download.value.suggested_filename == f"{invoice.number}.pdf"

    app.get_by_role("link", name=f"Factuur {invoice.number}").click()
    expect(app).to_have_url(app.base + f"/facturen/{invoice.pk}/")


def _issued_invoice(contact):
    from huismus.documents.issuing import issue
    from huismus.documents.models import DocumentLine

    invoice = Document.objects.create(kind="invoice", status="draft", contact=contact)
    DocumentLine.objects.create(document=invoice, description="Brood", unit_price_cents=1250)
    return issue(invoice)


def test_on_a_phone_the_pdf_has_a_way_back_to_the_invoice(app, contact):
    # In the app on an iPhone's home screen there is no back button of the
    # browser: a bare PDF filled the screen and there was no way back (found
    # by hand, twice). Now the PDF sits on a page of Huismus.
    invoice = _issued_invoice(contact)
    app.set_viewport_size({"width": 390, "height": 800})
    app.goto(app.base + f"/facturen/{invoice.pk}/")

    app.locator(".page-head a.btn", has_text="PDF").click()

    expect(app).to_have_url(app.base + f"/facturen/{invoice.pk}/pdf/bekijken/")
    frame = app.locator("iframe.pdf-frame")
    expect(frame).to_be_visible()
    assert frame.bounding_box()["width"] <= 390
    back = app.get_by_role("link", name=f"Factuur {invoice.number}")
    expect(back).to_be_in_viewport()
    expect(app.get_by_role("link", name="Downloaden")).to_be_in_viewport()
    back.click()
    expect(app).to_have_url(app.base + f"/facturen/{invoice.pk}/")
    expect(app.locator("h1")).to_contain_text(invoice.number)


def test_in_the_installed_app_the_pdf_page_shares_instead_of_downloading(app, contact):
    # Playwright can't install the app nor open a share sheet: matchMedia
    # says it is installed, and navigator.share records what it was given.
    invoice = _issued_invoice(contact)
    app.add_init_script(
        """const own = window.matchMedia.bind(window);
        window.matchMedia = (query) => query === "(display-mode: standalone)"
            ? { matches: true, media: query, addEventListener() {}, removeEventListener() {} }
            : own(query);
        navigator.canShare = (data) => Boolean(data.files?.length);
        navigator.share = async (data) => { window.shared = data.files.map((f) => f.name); };"""
    )
    app.set_viewport_size({"width": 390, "height": 800})
    app.goto(app.base + f"/facturen/{invoice.pk}/pdf/bekijken/")

    share = app.get_by_role("button", name="Delen")
    expect(share).to_be_visible()
    expect(app.get_by_role("link", name="Downloaden")).to_be_hidden()
    share.click()
    app.wait_for_function("window.shared")
    assert app.evaluate("window.shared") == [f"{invoice.number}.pdf"]


def test_without_sharing_the_pdf_page_keeps_download(app, contact):
    invoice = _issued_invoice(contact)
    app.add_init_script("delete Navigator.prototype.canShare; delete navigator.canShare;")
    app.goto(app.base + f"/facturen/{invoice.pk}/pdf/bekijken/")

    expect(app.get_by_role("link", name="Downloaden")).to_be_visible()
    expect(app.get_by_role("button", name="Delen")).to_be_hidden()


def test_an_issued_invoice_can_be_copied_into_a_new_draft(app, contact):
    from huismus.documents.issuing import issue
    from huismus.documents.models import DocumentLine

    invoice = Document.objects.create(kind="invoice", status="draft", contact=contact)
    DocumentLine.objects.create(document=invoice, description="Brood", unit_price_cents=1250)
    issue(invoice)
    app.goto(f"{app.base}/facturen/{invoice.pk}/")

    app.locator(".page-head").get_by_role("button", name="Kopiëren").click()

    expect(app.locator("h1")).to_have_text("Factuur voor Bakkerij De Korrel")
    copy = Document.objects.exclude(pk=invoice.pk).get()
    expect(app).to_have_url(f"{app.base}/facturen/{copy.pk}/")
    expect(app.locator("textarea[name$=-description]").first).to_have_value("Brood")
    expect(app.locator("#aan-adres")).to_contain_text("Utrecht")


def test_a_sent_quote_can_be_copied_into_a_new_draft(app, contact):
    from huismus.documents.models import DocumentLine
    from huismus.documents.quoting import send_quote

    quote = Document.objects.create(kind="quote", status="draft", contact=contact)
    DocumentLine.objects.create(document=quote, description="Taarten", unit_price_cents=3000)
    send_quote(quote)
    app.goto(f"{app.base}/offertes/{quote.pk}/")

    app.get_by_role("button", name="Kopiëren").click()

    expect(app.locator("h1")).to_have_text("Offerte voor Bakkerij De Korrel")
    copy = Document.objects.exclude(pk=quote.pk).get()
    expect(app).to_have_url(f"{app.base}/offertes/{copy.pk}/")
    expect(app.locator("textarea[name$=-description]").first).to_have_value("Taarten")


def test_on_a_phone_the_editor_s_extra_actions_sit_behind_meer(app, contact):
    draft = Document.objects.create(kind="invoice", status="draft", contact=contact)
    app.set_viewport_size({"width": 390, "height": 800})
    app.goto(f"{app.base}/facturen/{draft.pk}/")
    bar = app.locator(".actionbar")
    expect(bar.get_by_role("button", name="Verwijderen")).to_be_hidden()

    bar.get_by_role("button", name="Meer").click()
    bar.get_by_role("button", name="Verwijderen").click()

    # The dialog opens over the menu, and the menu is gone.
    expect(app.locator("#verwijderen")).to_be_visible()
    expect(app.locator("#actiebalk-meer")).to_be_hidden()


def _mail_set_up(settings):
    from huismus.business import smtp
    from huismus.business.models import Settings

    smtp.set_password("e2e-niet-echt")
    business = Settings.load()
    business.smtp_provider = "gmail"
    business.smtp_host = "smtp.gmail.com"
    business.smtp_port = 587
    business.smtp_username = "voorbeeld@example.invalid"
    business.save()


def test_an_issued_invoice_is_mailed_from_its_page_and_lands_on_the_timeline(
    app, contact, settings
):
    # The live server runs in this process with the locmem backend
    # (huismus/config/settings_test.py): mail.outbox, never a real server.
    from django.core import mail

    from huismus.documents.issuing import issue
    from huismus.documents.models import DocumentLine

    _mail_set_up(settings)
    contact.email = "bakker@example.invalid"
    contact.save()
    invoice = Document.objects.create(kind="invoice", status="draft", contact=contact)
    DocumentLine.objects.create(document=invoice, description="Brood", unit_price_cents=1250)
    issue(invoice)
    app.goto(f"{app.base}/facturen/{invoice.pk}/")

    app.locator(".page-head").get_by_role("link", name="Mailen").click()

    expect(app.locator("h1")).to_have_text(f"Factuur {invoice.number} mailen")
    expect(app.get_by_label("Aan")).to_have_value("bakker@example.invalid")
    expect(app.get_by_label("Onderwerp")).to_have_value(
        f"Factuur {invoice.number} van Voorbeeld BV"
    )
    app.get_by_label("Stuur mij een kopie (BCC)").check()
    app.locator(".actionbar").get_by_role("button", name="Versturen").click()

    expect(app).to_have_url(f"{app.base}/facturen/{invoice.pk}/")
    expect(app.locator(".timeline")).to_contain_text("Gemaild naar bakker@example.invalid")
    [message] = mail.outbox
    assert message.to == ["bakker@example.invalid"]
    assert message.bcc == ["info@example.invalid"]
    assert message.attachments[0][0] == f"{invoice.number}.pdf"


def test_an_overdue_invoice_gets_a_reminder_from_its_page(app, contact, settings):
    # #114: the reminder is the main action of an overdue invoice, goes out
    # with the invoice PDF, and the page then says when it went.
    import datetime

    from django.core import mail

    from huismus.documents.issuing import issue
    from huismus.documents.models import DocumentLine

    _mail_set_up(settings)
    contact.email = "bakker@example.invalid"
    contact.save()
    invoice = Document.objects.create(
        kind="invoice",
        status="draft",
        contact=contact,
        issue_date=datetime.date.today() - datetime.timedelta(days=42),
        due_date=datetime.date.today() - datetime.timedelta(days=12),
    )
    DocumentLine.objects.create(document=invoice, description="Brood", unit_price_cents=1250)
    issue(invoice)
    app.goto(f"{app.base}/facturen/{invoice.pk}/")
    expect(app.get_by_text("12 dagen te laat")).to_be_visible()

    app.locator(".page-head").get_by_role("link", name="Herinnering sturen").click()

    expect(app.locator("h1")).to_have_text(f"Herinnering voor factuur {invoice.number}")
    expect(app.get_by_label("Onderwerp")).to_have_value(
        f"Herinnering: factuur {invoice.number} van Voorbeeld BV"
    )
    app.locator(".actionbar").get_by_role("button", name="Versturen").click()

    expect(app).to_have_url(f"{app.base}/facturen/{invoice.pk}/")
    expect(app.get_by_text("Herinnering gestuurd naar bakker@example.invalid.")).to_be_visible()
    expect(app.locator(".timeline")).to_contain_text(
        "Herinnering gestuurd naar bakker@example.invalid"
    )
    expect(app.get_by_text("1 herinnering gestuurd op")).to_be_visible()
    [message] = mail.outbox
    assert message.attachments[0][0] == f"{invoice.number}.pdf"


def test_on_a_phone_a_sent_quote_is_mailed_from_behind_meer(app, contact, settings):
    from django.core import mail

    from huismus.documents.models import DocumentLine
    from huismus.documents.quoting import send_quote

    _mail_set_up(settings)
    contact.email = "bakker@example.invalid"
    contact.save()
    quote = Document.objects.create(kind="quote", status="draft", contact=contact)
    DocumentLine.objects.create(document=quote, description="Taarten", unit_price_cents=3000)
    send_quote(quote)
    app.set_viewport_size({"width": 390, "height": 800})
    app.goto(f"{app.base}/offertes/{quote.pk}/")

    bar = app.locator(".actionbar")
    bar.get_by_role("button", name="Meer").click()
    bar.get_by_role("link", name="Mailen").click()
    app.locator(".actionbar").get_by_role("button", name="Versturen").click()

    expect(app).to_have_url(f"{app.base}/offertes/{quote.pk}/")
    expect(app.locator(".timeline")).to_contain_text("Gemaild naar bakker@example.invalid")
    assert len(mail.outbox) == 1
    assert app.evaluate("document.documentElement.scrollWidth") <= 390


def test_without_a_password_the_mail_page_says_where_to_set_it_up(app, contact):
    from huismus.documents.issuing import issue
    from huismus.documents.models import DocumentLine

    invoice = Document.objects.create(kind="invoice", status="draft", contact=contact)
    DocumentLine.objects.create(document=invoice, description="Brood", unit_price_cents=1250)
    issue(invoice)
    app.goto(f"{app.base}/facturen/{invoice.pk}/mailen/")

    expect(app.get_by_text("Mailen is nog niet ingesteld.")).to_be_visible()
    expect(app.locator(".actionbar").get_by_role("button", name="Versturen")).to_be_disabled()
    app.get_by_role("link", name="Instellingen").last.click()
    expect(app).to_have_url(re.compile(r"/instellingen/mailen/$"))


def test_without_only_the_password_the_mail_page_says_the_password_is_missing(
    app, contact, settings
):
    # A backup restored on another computer (#250): the settings are there,
    # the password is not.
    from huismus.business import smtp
    from huismus.documents.issuing import issue
    from huismus.documents.models import DocumentLine

    _mail_set_up(settings)
    smtp.set_password("")
    invoice = Document.objects.create(kind="invoice", status="draft", contact=contact)
    DocumentLine.objects.create(document=invoice, description="Brood", unit_price_cents=1250)
    issue(invoice)
    app.goto(f"{app.base}/facturen/{invoice.pk}/mailen/")

    expect(app.get_by_text("Je mailwachtwoord ontbreekt.")).to_be_visible()
    expect(app.get_by_text("Mailen is nog niet ingesteld.")).to_have_count(0)
    expect(app.locator(".actionbar").get_by_role("button", name="Versturen")).to_be_disabled()
    app.get_by_role("link", name="Instellingen → Mailen").click()
    expect(app).to_have_url(re.compile(r"/instellingen/mailen/$"))


def test_mailing_is_set_up_in_the_settings_screen_password_included(app):
    from huismus.business import smtp

    app.goto(f"{app.base}/instellingen/mailen/")
    # While mailing is off, only "Mailen via" shows (without JS: everything).
    expect(app.get_by_label("Gebruikersnaam")).to_be_hidden()
    expect(app.get_by_text("Geen wachtwoord ingesteld.")).to_be_hidden()

    app.get_by_label("Mailen via").select_option(label="Gmail")
    expect(app.get_by_text("Geen wachtwoord ingesteld.")).to_be_visible()
    app.get_by_label("Gebruikersnaam").fill("voorbeeld@example.invalid")
    app.get_by_label("Wachtwoord", exact=True).fill("abcd efgh ijkl mnop")
    app.get_by_role("button", name="Opslaan", exact=True).click()

    expect(app.get_by_text("Instellingen opgeslagen.")).to_be_visible()
    expect(app.get_by_text("Wachtwoord ingesteld", exact=True)).to_be_visible()
    expect(app.get_by_label("Wachtwoord", exact=True)).to_have_value("")
    expect(app.get_by_role("button", name="Testmail sturen")).to_be_visible()
    assert smtp.password() == "abcdefghijklmnop"


def test_the_mail_fields_hide_again_when_mailing_is_switched_off(app, settings):
    _mail_set_up(settings)
    app.goto(f"{app.base}/instellingen/mailen/")
    expect(app.get_by_label("SMTP-server")).to_be_visible()
    expect(app.get_by_role("button", name="Testmail sturen")).to_be_visible()

    app.get_by_label("Mailen via").select_option(label="Niet ingesteld")

    expect(app.get_by_label("SMTP-server")).to_be_hidden()
    expect(app.get_by_label("Wachtwoord", exact=True)).to_be_hidden()
    expect(app.get_by_text("Wachtwoord ingesteld", exact=True)).to_be_hidden()
    expect(app.get_by_role("button", name="Testmail sturen")).to_be_hidden()

    app.get_by_label("Mailen via").select_option(label="Anders")
    expect(app.get_by_label("SMTP-server")).to_be_visible()


def test_a_mail_text_changed_in_the_settings_is_where_the_mail_starts(app, contact, settings):
    from huismus.documents.issuing import issue
    from huismus.documents.models import DocumentLine

    _mail_set_up(settings)
    app.goto(f"{app.base}/instellingen/mailen/")
    # Exactly "Factuur": the block Herinnering mentions invoices too.
    app.locator("details summary").filter(has=app.get_by_text("Factuur", exact=True)).click()
    subject = app.get_by_label("Onderwerp in het Nederlands").first
    expect(subject).to_have_value("Factuur {nummer} van {bedrijf}")
    subject.fill("Rekening {nummer}")
    app.get_by_role("button", name="Opslaan", exact=True).click()
    expect(app.get_by_text("Instellingen opgeslagen.")).to_be_visible()

    invoice = Document.objects.create(kind="invoice", status="draft", contact=contact)
    DocumentLine.objects.create(document=invoice, description="Brood", unit_price_cents=1250)
    issue(invoice)
    app.goto(f"{app.base}/facturen/{invoice.pk}/mailen/")

    expect(app.get_by_label("Onderwerp")).to_have_value(f"Rekening {invoice.number}")


def test_the_kor_limit_shows_in_the_issue_dialog_and_on_the_overview(app, contact):
    business = Settings.load()
    business.kor_enabled = True
    business.kor_text = "Vrijgesteld van btw (KOR)."
    business.kor_limit_cents = 100_000
    business.save()

    app.goto(app.base + "/facturen/nieuw/")
    picker = app.locator("input[role=combobox]")
    picker.fill("korrel")
    picker.press("Enter")
    line = app.locator("[data-formset-forms=lines] .line").first
    line.locator("textarea[name$=-description]").fill("Uren")
    line.locator("input[name$=-unit_price_cents]").fill("850")
    expect(app.locator("#totalen")).to_contain_text("850,00")

    # The dialog warns before the number is taken; it doesn't block.
    app.click("#uitgeven-knop")
    expect(app.locator("#uitgeven")).to_contain_text("85% van je KOR-grens van € 1.000,00")
    app.click("#uitgeven button[value=uitgeven]", timeout=30000)
    expect(app.locator(".pill-final").first).to_be_visible()

    app.goto(app.base + "/")
    banner = app.locator("#kor-melding")
    expect(banner).to_contain_text("85% van je KOR-grens")
    banner.click()
    expect(app).to_have_url(re.compile(r"/rapporten/jaaroverzicht/\?jaar=\d{4}$"))

    # The year overview shows the same share of the limit as a bar.
    card = app.locator("#kor-grens")
    expect(card).to_contain_text("85% van je KOR-grens")
    expect(card).to_contain_text("€ 850,00 van € 1.000,00")
    expect(card.locator(".progress.is-warn")).to_be_visible()
    expect(card).not_to_contain_text("Gemeten met je huidige KOR-grens")

    # An earlier year, measured with the limit set now.
    app.get_by_role("link", name="Vorig jaar").click()
    expect(app.locator("#kor-grens")).to_contain_text("0% van je KOR-grens")
    expect(app.locator("#kor-grens")).to_contain_text(
        "Gemeten met je huidige KOR-grens van € 1.000,00."
    )


def test_a_click_on_uitgeven_right_after_typing_opens_the_dialog(app, contact):
    # Leaving the price field sends the live totals; their answer comes back
    # while the mouse is still down on "Uitgeven…". If that answer replaced
    # the button, the click got lost and the dialog stayed shut (WebKit on CI).
    app.goto(app.base + "/facturen/nieuw/")
    picker = app.locator("input[role=combobox]")
    picker.fill("korrel")
    picker.press("Enter")
    line = app.locator("[data-formset-forms=lines] .line").first
    line.locator("textarea[name$=-description]").fill("Uren")
    line.locator("input[name$=-unit_price_cents]").fill("850")
    expect(app.locator("#totalen")).to_contain_text("850,00")
    expect(app.locator("#uitgeven-knop")).to_be_enabled()

    # Typing has sent its own live totals; let those land first.
    # A locator, not wait_for_function with a string: Playwright evaluates
    # that string with eval while it waits, which the CSP refuses, so the
    # test failed whenever the totals were still on their way.
    expect(app.locator(".htmx-request")).to_have_count(0)

    box = app.locator("#uitgeven-knop").bounding_box()
    app.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    app.evaluate(
        "() => { window.liveDone = new Promise((done) =>"
        " document.addEventListener('htmx:afterRequest', done, { once: true })) }"
    )
    app.mouse.down()
    # htmx ends a request (afterRequest) after its swaps are done.
    app.evaluate("window.liveDone")
    app.mouse.up()

    expect(app.locator("#uitgeven")).to_be_visible()


def test_starting_step_by_step_without_moneybird(app, live_server):
    # A fresh installation: nothing filled in yet.
    Settings.objects.all().delete()
    app.goto(app.base + "/")
    app.get_by_role("link", name="Stap voor stap beginnen").click()

    expect(app.locator("h1")).to_have_text("Bedrijf")
    app.fill("#id_business_name", "Atelier Zonnig")
    app.fill("#id_address_line1", "Lindelaan 4")
    app.fill("#id_postal_code", "3512 AB")
    app.fill("#id_city", "Utrecht")
    app.fill("#id_kvk_number", "87654321")
    app.fill("#id_iban", "NL91ABNA0417164300")
    app.fill("#id_email", "hallo@example.invalid")
    app.get_by_role("button", name="Opslaan en verder").click()

    expect(app.locator("h1")).to_have_text("Je werk")
    question = app.get_by_role("group", name="Heb je klanten waarbij de btw verlegd wordt?")
    expect(question).to_be_visible()
    # Under the KOR the question about btw verlegd goes away (app.js).
    app.get_by_label("Nee, ik gebruik de KOR").check()
    expect(question).to_be_hidden()
    app.get_by_label("Ja", exact=True).check()
    expect(question).to_be_visible()
    app.get_by_label("Nee, ik gebruik de KOR").check()
    app.get_by_label("English").check()
    app.get_by_role("button", name="Opslaan en verder").click()

    expect(app.locator("h1")).to_have_text("Kleineondernemersregeling (KOR)")
    expect(app.locator(".steps")).to_contain_text("Je werk")
    app.fill("#id_kor_text", "Vrijgesteld van btw (KOR).")
    app.get_by_role("button", name="Opslaan en verder").click()

    expect(app.locator("h1")).to_have_text("Facturen")
    expect(app.locator("main")).to_contain_text("Volgende als je vandaag uitgeeft")
    # Back keeps what was saved.
    app.get_by_role("link", name="Terug").click()
    expect(app.locator("#id_kor_text")).to_have_value("Vrijgesteld van btw (KOR).")
    app.get_by_role("button", name="Opslaan en verder").click()
    expect(app.locator("h1")).to_have_text("Facturen")
    app.get_by_role("button", name="Opslaan en verder").click()

    expect(app.locator("h1")).to_have_text("Logo")
    app.get_by_role("link", name="Overslaan").click()

    expect(app.locator("h1")).to_have_text("Je kunt factureren")
    app.get_by_role("link", name="Eerste klant toevoegen").click()
    expect(app).to_have_url(re.compile(r"/contacten/nieuw/$"))
    settings = Settings.load()
    assert (settings.business_name, settings.kor_enabled) == ("Atelier Zonnig", True)
    assert settings.default_language == "en"


def test_your_work_with_vat_and_reverse_charge_and_not_knowing_yet(app):
    # Issue #259: a "ja" for btw verlegd brings its step, empty; "Weet ik
    # nog niet" leaves the KOR off and the done page says where it goes.
    app.goto(app.base + "/welkom/werk/")
    app.get_by_label("Ja, in een ander EU-land").check()
    app.get_by_role("button", name="Opslaan en verder").click()

    expect(app.locator("h1")).to_have_text("Btw verlegd")
    expect(app.locator(".steps")).not_to_contain_text("KOR")
    expect(app.locator("#id_reverse_charge_text")).to_have_value("")
    app.fill("#id_reverse_charge_text", "Btw verlegd.")
    app.get_by_role("button", name="Opslaan en verder").click()
    expect(app.locator("h1")).to_have_text("Facturen")
    app.get_by_role("link", name="Terug").click()
    app.get_by_role("link", name="Terug").click()
    expect(app.get_by_label("Ja, in een ander EU-land")).to_be_checked()

    app.get_by_label("Weet ik nog niet").check()
    app.get_by_label("Nee", exact=True).check()
    app.get_by_role("button", name="Opslaan en verder").click()
    expect(app.locator("h1")).to_have_text("Facturen")
    app.get_by_role("button", name="Opslaan en verder").click()
    app.get_by_role("link", name="Overslaan").click()

    expect(app.locator("#kor-later")).to_contain_text("Gebruik je toch de KOR?")
    app.locator("#kor-later").get_by_role("link").click()
    expect(app.locator("h1")).to_have_text("Btw")
    settings = Settings.load()
    assert (settings.kor_enabled, settings.reverse_charge_text) == (False, "Btw verlegd.")


def test_your_work_without_javascript_asks_every_question(
    browser, browser_context_args, live_server, app
):
    # Without JS the question about btw verlegd is always there, and choosing
    # the KOR ignores it (a plain POST). The same context args as every test:
    # without locale Firefox and WebKit ask for English (Chromium for Dutch).
    context = browser.new_context(
        **browser_context_args,
        java_script_enabled=False,
        storage_state=app.context.storage_state(),
    )
    page = context.new_page()
    page.goto(app.base + "/welkom/werk/")
    page.get_by_label("Nee, ik gebruik de KOR").check()
    expect(
        page.get_by_role("group", name="Heb je klanten waarbij de btw verlegd wordt?")
    ).to_be_visible()
    page.get_by_label("Ja, buiten de EU").check()
    page.get_by_role("button", name="Opslaan en verder").click()
    expect(page.locator("h1")).to_have_text("Kleineondernemersregeling (KOR)")
    context.close()


def test_connecting_an_ai_assistant_and_copying_the_key(app, browser_name):
    # SPEC.md M16: Koppelen makes the key; Kopiëren puts it on the clipboard;
    # the first request with it makes the card say "Gekoppeld".
    from huismus.assistants import key

    app.goto(f"{app.base}/instellingen/")
    app.get_by_role("link", name="AI-assistenten").click()
    expect(app.locator("#adres-en-sleutel .pill")).to_have_text("Niet gekoppeld")
    app.get_by_role("button", name="Koppelen").click()

    expect(app.locator("#adres-en-sleutel .pill")).to_have_text("Wacht op verbinding")
    secret = key.current()
    # Hidden until "Toon" (besluit 2026-11-02); Kopiëren works without it.
    field = app.get_by_label("Sleutel", exact=True)
    expect(field).to_have_value(secret)
    expect(field).to_have_attribute("type", "password")
    app.get_by_role("button", name="Toon").click()
    expect(field).to_have_attribute("type", "text")
    app.get_by_role("button", name="Verberg").click()
    expect(field).to_have_attribute("type", "password")
    expect(app.get_by_label("Adres", exact=True)).to_have_value(f"{app.base}/mcp")
    if browser_name == "chromium":
        app.context.grant_permissions(["clipboard-read", "clipboard-write"])
        app.locator("[data-copy=sleutel]").click()
        expect(app.locator("[data-copy=sleutel]")).to_have_text("Gekopieerd")
        assert app.evaluate("navigator.clipboard.readText()") == secret

    answer = app.request.post(
        f"{app.base}/mcp",
        data={"jsonrpc": "2.0", "id": 1, "method": "ping"},
        headers={"Authorization": f"Bearer {secret}"},
    )
    assert answer.json() == {"jsonrpc": "2.0", "id": 1, "result": {}}
    # Without a reload: the pill asks again while it waits (the owner
    # connected Claude and the page went on saying "Wacht op verbinding").
    expect(app.locator("#adres-en-sleutel .pill")).to_have_text("Gekoppeld", timeout=10_000)

    # A new key asks first, then locks the old one out.
    app.get_by_role("button", name="Nieuwe sleutel").click()
    app.get_by_role("dialog").get_by_role("button", name="Nieuwe sleutel").click()
    expect(app.get_by_text("Nieuwe sleutel gemaakt. De oude werkt niet meer.")).to_be_visible()
    assert key.current() not in ("", secret)
    expect(app.locator("#adres-en-sleutel .pill")).to_have_text("Wacht op verbinding")

    app.get_by_role("button", name="Ontkoppelen").click()
    app.get_by_role("dialog").get_by_role("button", name="Ontkoppelen").click()
    expect(app.locator("#adres-en-sleutel .pill")).to_have_text("Niet gekoppeld")
    assert key.current() == ""


def test_on_a_phone_the_whole_name_of_a_category_shows_while_you_edit_it(app):
    """Annuleren and Opslaan took the room next to the name, which showed
    "Telefoon (" of "Telefoon en internet" at 360 px (issue #416)."""
    from huismus.expenses.models import ExpenseCategory

    category = ExpenseCategory.objects.create(name="Telefoon en internet", sort_order=3)
    app.set_viewport_size({"width": 360, "height": 800})
    app.goto(app.base + f"/uitgaven/categorieen/?bewerk={category.pk}")
    name = app.locator(f"#cat-{category.pk}-name")
    assert name.evaluate("el => el.scrollWidth <= el.clientWidth")
    save = app.get_by_role("button", name="Opslaan")
    expect(save).to_be_visible()
    assert save.bounding_box()["y"] > name.bounding_box()["y"] + name.bounding_box()["height"]


def test_the_rgs_code_under_soort_kosten_follows_the_choice(app):
    """The list shows descriptions only; the code sits small under it and
    follows the choice, back to the suggestion's (the owner, 2026-12-01)."""
    from huismus.expenses.models import ExpenseCategory

    category = ExpenseCategory.objects.create(name="Telefoon", sort_order=3)
    app.goto(app.base + f"/uitgaven/categorieen/?bewerk={category.pk}")
    kind = app.get_by_label("Soort kosten")
    code = app.locator(f"#cat-{category.pk}-rgs-code")
    expect(code).to_have_text("RGS-code: WBedKanTef")
    kind.select_option("WBedAdlBan")
    expect(code).to_have_text("RGS-code: WBedAdlBan")
    kind.select_option("")
    expect(code).to_have_text("RGS-code: WBedKanTef")


def test_an_expense_gets_a_second_line_in_another_category(app):
    """Regel toevoegen adds a line on the spot, each line has its own
    category, and the expense's total is the sum (huismus-intern/besluiten.md,
    2026-11-02)."""
    from huismus.expenses.models import ExpenseCategory

    ExpenseCategory.objects.create(name="Software", sort_order=0)
    ExpenseCategory.objects.create(name="Reiskosten", sort_order=1)
    app.goto(app.base + "/uitgaven/nieuw/")
    app.get_by_label("Datum", exact=True).fill("2026-03-01")
    app.get_by_label("Leverancier").fill("Hosting BV")
    app.locator("[name=lines-0-amount_cents]").fill("12,10")
    app.locator("[name=lines-0-vat_info_cents]").fill("2,10")
    app.locator("[name=lines-0-vat_rate]").select_option("21")
    # The category is a field to type in (app.js, the combobox).
    categories = app.get_by_role("combobox", name="Categorie")
    categories.first.fill("soft")
    app.get_by_role("option", name="Software").click()

    app.get_by_role("button", name="Regel toevoegen").click()
    app.locator("[name=lines-1-description]").fill("Trein naar klant")
    app.locator("[name=lines-1-amount_cents]").fill("8,00")
    app.locator("[name=lines-1-vat_info_cents]").fill("0")
    app.locator("[name=lines-1-vat_rate]").select_option("0")
    # It starts with the category of the line above it.
    expect(categories.nth(1)).to_have_value("Software")
    categories.nth(1).fill("reis")
    app.get_by_role("option", name="Reiskosten").click()
    app.get_by_role("button", name="Opslaan").click()

    expect(app.get_by_text("Uitgave opgeslagen.")).to_be_visible()
    expect(app.get_by_text("€ 20,10")).to_be_visible()
    expense = Expense.objects.get()
    assert expense.amount_cents == 2010
    assert sorted(line.category.name for line in expense.lines.all()) == ["Reiskosten", "Software"]


def test_every_category_can_be_chosen_from_the_list(app):
    """The list stopped at eight options without saying so (reported by a
    user, 2027-01-01). Now all are in it, and it scrolls."""
    from huismus.expenses.models import ExpenseCategory

    names = [f"Soort {n:02}" for n in range(1, 13)]
    for order, name in enumerate(names):
        ExpenseCategory.objects.create(name=name, sort_order=order)
    app.goto(app.base + "/uitgaven/nieuw/")
    field = app.get_by_role("combobox", name="Categorie")
    field.click()
    options = app.locator(".combo-list").get_by_role("option")
    expect(options).to_have_text(names)
    last = options.last
    expect(last).not_to_be_in_viewport(ratio=0.9)

    # The arrow keys bring the chosen one into view, both ways round.
    field.press("ArrowUp")
    expect(last).to_have_attribute("aria-selected", "true")
    expect(last).to_be_in_viewport(ratio=0.9)
    field.press("ArrowDown")
    expect(options.first).to_be_in_viewport(ratio=0.9)

    # A new one stays in view under a long list of matches.
    field.fill("soort")
    expect(app.get_by_role("option", name="Nieuwe categorie: soort")).to_be_in_viewport(ratio=0.9)

    # With the mouse: scroll and click.
    field.fill("")
    options.first.hover()
    app.mouse.wheel(0, 1000)
    expect(last).to_be_in_viewport(ratio=0.9)
    last.click()
    expect(field).to_have_value("Soort 12")


@pytest.mark.parametrize("picker", ["Klant", "Artikel toevoegen"])
def test_every_customer_and_article_is_in_its_list(app, history, picker):
    """The same list on an invoice: as many options as the <select> has."""
    app.goto(app.base + "/facturen/nieuw/")
    select = app.locator("select[data-combobox]").nth(0 if picker == "Klant" else 1)
    count = select.evaluate("el => [...el.options].filter((o) => o.value).length")
    assert count > 8
    combo = select.locator("xpath=following-sibling::div[contains(@class, 'combo')]")
    combo.get_by_role("combobox").click()
    expect(combo.get_by_role("option")).to_have_count(count)


def test_a_new_expense_gets_its_receipt_in_one_go(app, tmp_path):
    """The receipt is chosen in the form for a new expense, not only after
    saving it: the page shows the file's name, and Opslaan saves both."""

    buffer = BytesIO()
    Image.new("RGB", (4, 4), color="red").save(buffer, format="PNG")
    receipt = tmp_path / "bon-hosting.png"
    receipt.write_bytes(buffer.getvalue())

    app.goto(app.base + "/uitgaven/nieuw/")
    app.get_by_label("Datum", exact=True).fill("2026-03-01")
    app.get_by_label("Leverancier").fill("Hosting BV")
    app.locator("[name=lines-0-amount_cents]").fill("12,10")
    app.locator("[name=lines-0-vat_info_cents]").fill("2,10")
    app.locator("[name=lines-0-vat_rate]").select_option("21")
    app.set_input_files("input[name=receipt-file]", str(receipt))
    expect(app.get_by_text("bon-hosting.png")).to_be_visible()
    app.get_by_role("button", name="Opslaan").click()

    expect(app.get_by_text("Uitgave opgeslagen.")).to_be_visible()
    expect(app.locator(".receipt .r-name")).to_have_text("bon-hosting.png")
    assert Expense.objects.get().attachments.count() == 1


def test_on_a_phone_the_editor_bar_keeps_the_total_in_sight(app, contact):
    """#186: on a phone the total stays in the bar at the bottom, above the
    tab bar, and follows what you type (the server's figure, like #totalen)."""
    app.set_viewport_size({"width": 360, "height": 740})
    app.goto(app.base + "/facturen/nieuw/")
    picker = app.locator("input[role=combobox]")
    picker.fill("korrel")
    picker.press("Enter")
    line = app.locator("[data-formset-forms=lines] .line").first
    line.locator("textarea[name$=-description]").fill("Uren")
    line.locator("input[name$=-quantity]").fill("2,5")
    line.locator("input[name$=-unit_price_cents]").fill("85")

    bar_total = app.locator("#actiebalk-totaal")
    expect(bar_total).to_be_visible()
    expect(bar_total).to_contain_text("257,13")
    bar = app.locator(".actionbar").bounding_box()
    tabs = app.locator(".tabbar").bounding_box()
    assert bar["y"] + bar["height"] <= tabs["y"] + 1
    # A field low on the page that gets the focus (Tab, or the browser)
    # scrolls into sight above the bar, not under it.
    footer = app.locator("[name=footer_text]")
    footer.focus()
    box = footer.bounding_box()
    assert box["y"] + box["height"] <= app.locator(".actionbar").bounding_box()["y"] + 1
    # On a wide screen the totals beside the lines are enough.
    app.set_viewport_size({"width": 1280, "height": 800})
    expect(bar_total).to_be_hidden()


@pytest.mark.parametrize("anchoring", ["the browser's", "none"])
def test_on_a_phone_sorteren_opens_its_menu_under_the_button(app, anchoring):
    """#204: the menu hangs under its button with CSS anchor positioning.
    Where that is missing (the Mac app on macOS 15) it opened in the bottom
    left corner of the window, over the sidebar; app.js places it there.
    On Klanten the button is at the left: lined up on the right, the menu
    left the screen."""
    Contact.objects.create(company_name="Anker", city="Zwolle")
    Contact.objects.create(company_name="Zeilmaker", city="Almere")
    if anchoring == "none":
        # A browser without anchor positioning: it skips the @supports block
        # and says so to app.js.
        app.add_init_script(
            "const real = CSS.supports.bind(CSS);"
            "CSS.supports = (...a) => !String(a[0]).includes('position-area') && real(...a);"
        )

        def without_anchoring(route):
            response = route.fetch()
            css = response.text().replace("@supports (position-area:", "@supports (geen-anker:")
            route.fulfill(response=response, body=css)

        app.route("**/huismus*.css", without_anchoring)
    app.set_viewport_size({"width": 390, "height": 800})
    app.goto(app.base + "/contacten/")

    app.locator("#sorteer-knop").click()

    menu = app.locator("#sorteer-menu")
    expect(menu).to_be_visible()
    box, button = menu.bounding_box(), app.locator("#sorteer-knop").bounding_box()
    assert abs(box["y"] - (button["y"] + button["height"] + 6)) <= 2
    assert abs(box["x"] - button["x"]) <= 2
    assert box["x"] + box["width"] <= 390
    # With room on its left the menu lines up with the button's right edge.
    app.keyboard.press("Escape")
    app.set_viewport_size({"width": 700, "height": 800})
    app.locator("#sorteer-knop").click()
    expect(menu).to_be_visible()
    box, button = menu.bounding_box(), app.locator("#sorteer-knop").bounding_box()
    assert abs(box["y"] - (button["y"] + button["height"] + 6)) <= 2
    assert abs((box["x"] + box["width"]) - (button["x"] + button["width"])) <= 2
    assert box["x"] >= 0
    menu.get_by_role("link", name="Plaats").click()
    expect(app.locator(".table tbody tr").first).to_contain_text("Zeilmaker")
