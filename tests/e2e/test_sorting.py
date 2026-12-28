# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Putting things in your own order: drag by the grip, or the arrows
(issues #427 and #428, core/sortable.js)."""

import re

import pytest
from playwright.sync_api import expect

from huismus.expenses.models import ExpenseCategory

NAMES = ["Software", "Hosting", "Reiskosten", "Kantoor"]


@pytest.fixture
def categories(app):
    return [ExpenseCategory.objects.create(name=n, sort_order=i) for i, n in enumerate(NAMES)]


def _shown(app):
    cells = app.locator("[data-sortable-item] td[data-cell=primary]")
    return [text.strip() for text in cells.all_inner_texts()]


def _open(app, path="/uitgaven/categorieen/"):
    """Open the page and wait for sortable.js: before it runs, an arrow is a
    plain POST that reloads the page, and a second key press is lost."""
    app.goto(app.base + path)
    expect(app.locator("[data-sortable]").first).to_have_class(re.compile(r"\bis-sortable\b"))


def _stored():
    return list(ExpenseCategory.objects.order_by("sort_order").values_list("name", flat=True))


def _drag(app, source, target):
    """Drag `source` by its grip to the top half of `target`, in small steps
    as a hand would (pointer events, as on a phone)."""
    grip = source.locator("[data-sortable-grip]").bounding_box()
    goal = target.bounding_box()
    x, y = grip["x"] + grip["width"] / 2, grip["y"] + grip["height"] / 2
    app.mouse.move(x, y)
    app.mouse.down()
    for step in range(1, 11):
        app.mouse.move(x, y + (goal["y"] + 4 - y) * step / 10)
    app.mouse.up()


@pytest.mark.parametrize("width", [1440, 390])
def test_dragging_a_category_stores_the_new_order(app, categories, width):
    app.set_viewport_size({"width": width, "height": 900})
    _open(app)
    rows = app.locator("[data-sortable-item]")

    # Not "networkidle": the page was idle before, so that waits for nothing.
    with app.expect_response("**/categorieen/volgorde/"):
        _drag(app, rows.nth(3), rows.nth(1))

    assert _shown(app) == ["Software", "Kantoor", "Hosting", "Reiskosten"]
    assert _stored() == ["Software", "Kantoor", "Hosting", "Reiskosten"]


def test_an_arrow_moves_it_and_keeps_the_focus_for_the_next_press(app, categories):
    """Also when the first save takes longer than the second press: they reach
    Huismus one after the other, so the last order is the one that stays."""
    _open(app)
    app.evaluate(
        """() => {
          const send = window.fetch;
          let started = 0;
          window.saved = 0;
          window.fetch = async (...given) => {
            started += 1;
            if (started === 1) await new Promise((go) => setTimeout(go, 500));
            const response = await send(...given);
            window.saved += 1;
            return response;
          };
        }"""
    )
    down = app.get_by_role("button", name="Software omlaag")

    down.focus()
    app.keyboard.press("Enter")
    app.keyboard.press("Enter")

    assert _shown(app) == ["Hosting", "Reiskosten", "Software", "Kantoor"]
    expect(app.get_by_role("button", name="Software omlaag")).to_be_focused()
    app.wait_for_function("() => window.saved === 2")
    assert _stored() == ["Hosting", "Reiskosten", "Software", "Kantoor"]
    expect(app.get_by_role("button", name="Hosting omhoog")).to_be_disabled()


def test_when_saving_fails_the_rows_go_back_with_a_message(app, categories):
    app.tolerate.append("409")  # the refused save, on purpose
    _open(app)
    # Another tab adds a category: this page's order no longer names them all.
    ExpenseCategory.objects.create(name="Telefoon", sort_order=9)

    app.get_by_role("button", name="Software omlaag").click()

    expect(app.get_by_role("alert")).to_contain_text("De volgorde is niet bewaard")
    assert _shown(app) == NAMES
    assert _stored() == [*NAMES, "Telefoon"]


def test_when_huismus_cant_be_reached_the_rows_go_back_too(app, categories):
    """The Mac or Windows app closed behind the window, or the network gone."""
    app.tolerate.append("ERR_FAILED")
    _open(app)
    app.route("**/categorieen/volgorde/", lambda route: route.abort())

    app.get_by_role("button", name="Software omlaag").click()

    expect(app.get_by_role("alert")).to_contain_text("De volgorde is niet bewaard")
    assert _shown(app) == NAMES
    assert _stored() == NAMES


def test_on_a_phone_the_arrows_are_big_enough_to_tap(app, categories):
    """WCAG 2.2 AA: a target of at least 24 by 24 px."""
    app.set_viewport_size({"width": 360, "height": 800})
    _open(app)
    for button in app.locator("[data-move]").all():
        box = button.bounding_box()
        assert box["width"] >= 24 and box["height"] >= 24
    grip = app.locator("[data-sortable-grip]").first
    assert grip.get_attribute("aria-hidden") == "true"
    assert grip.get_attribute("tabindex") is None


def test_without_js_the_arrows_still_work_and_there_is_no_grip(browser, app, categories):
    context = browser.new_context(
        java_script_enabled=False, locale="nl-NL", viewport={"width": 390, "height": 844}
    )
    page = context.new_page()
    context.add_cookies(app.context.cookies())
    page.goto(app.base + "/uitgaven/categorieen/")

    expect(page.locator("[data-sortable-grip]").first).to_be_hidden()
    page.get_by_role("button", name="Kantoor omhoog").click()

    expect(page).to_have_url(app.base + f"/uitgaven/categorieen/#categorie-{categories[3].pk}")
    assert _stored() == ["Software", "Hosting", "Kantoor", "Reiskosten"]
    context.close()


# --- The lines of a draft (#428) ---


def _draft_with_lines(kind="invoice"):
    from huismus.contacts.models import Contact
    from huismus.documents.models import Document, DocumentLine

    contact = Contact.objects.create(company_name="Studio Noordwind")
    draft = Document.objects.create(kind=kind, status="draft", contact=contact)
    for position, (text, cents) in enumerate(
        [("Ontwerp", 45000), ("Workshop", 19000), ("Reis", 1234)]
    ):
        DocumentLine.objects.create(
            document=draft,
            position=position,
            description=text,
            quantity=1,
            unit_price_cents=cents,
            tax_rate_bp=2100,
        )
    return draft


def _lines_shown(app):
    return app.locator("[data-formset-forms] > .line textarea").evaluate_all(
        "fields => fields.map(f => f.value).filter(Boolean)"
    )


def _lines_stored(draft):
    return list(draft.lines.order_by("position").values_list("description", flat=True))


@pytest.mark.parametrize("width", [1440, 390])
def test_dragging_a_line_keeps_the_totals_and_is_saved_with_the_draft(app, width):
    draft = _draft_with_lines()
    app.set_viewport_size({"width": width, "height": 900})
    app.goto(app.base + f"/facturen/{draft.pk}/")
    total = app.locator("#totalen").inner_text()
    lines = app.locator("[data-formset-forms] > .line")
    # All three on screen, as a hand needs them: at 390 wide, scrolling the
    # last one in left the first just above the screen, and Firefox sends
    # no pointer moves out there.
    lines.nth(1).evaluate("line => line.scrollIntoView({block: 'center'})")

    _drag(app, lines.nth(2), lines.nth(0))

    assert _lines_shown(app) == ["Reis", "Ontwerp", "Workshop"]
    assert _lines_stored(draft) == ["Ontwerp", "Workshop", "Reis"]  # not yet saved
    app.get_by_role("button", name="Concept opslaan").filter(visible=True).first.click()
    expect(app.get_by_text("Concept opgeslagen.")).to_be_visible()
    assert _lines_stored(draft) == ["Reis", "Ontwerp", "Workshop"]
    assert app.locator("#totalen").inner_text() == total


def test_the_arrows_of_a_quote_line_move_it_and_keep_the_focus(app):
    draft = _draft_with_lines(kind="quote")
    app.goto(app.base + f"/offertes/{draft.pk}/")
    down = app.locator("[data-formset-forms] > .line").first.get_by_role(
        "button", name="Regel omlaag"
    )

    down.focus()
    app.keyboard.press("Enter")

    assert _lines_shown(app) == ["Workshop", "Ontwerp", "Reis"]
    expect(
        app.locator("[data-formset-forms] > .line")
        .nth(1)
        .get_by_role("button", name="Regel omlaag")
    ).to_be_focused()
    app.get_by_role("button", name="Opslaan", exact=True).filter(visible=True).first.click()
    expect(app.get_by_text("Offerte opgeslagen.")).to_be_visible()
    assert _lines_stored(draft) == ["Workshop", "Ontwerp", "Reis"]


def test_without_js_an_arrow_shows_the_line_moved_and_saving_keeps_it(
    browser, browser_context_args, app
):
    draft = _draft_with_lines()
    context = browser.new_context(
        **browser_context_args,
        java_script_enabled=False,
        storage_state=app.context.storage_state(),
    )
    page = context.new_page()
    page.goto(app.base + f"/facturen/{draft.pk}/")

    expect(page.locator("[data-sortable-grip]").first).to_be_hidden()
    page.locator("[data-formset-forms] > .line").nth(1).get_by_role(
        "button", name="Regel omhoog"
    ).click()
    # The editor again, unsaved, with Workshop on top.
    expect(page.locator("[data-formset-forms] > .line textarea").first).to_have_value("Workshop")
    assert _lines_stored(draft) == ["Ontwerp", "Workshop", "Reis"]
    # With the keyboard: right after a page change Chromium's view transition
    # can keep a mouse click from reaching the bar for a while.
    page.get_by_role("button", name="Concept opslaan").filter(visible=True).first.press("Enter")
    expect(page.get_by_text("Concept opgeslagen.")).to_be_visible()

    assert _lines_stored(draft) == ["Workshop", "Ontwerp", "Reis"]
    context.close()
