"""Putting things in your own order: drag by the grip, or the arrows
(issues #427 and #428, core/sortable.js)."""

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
    app.goto(app.base + "/uitgaven/categorieen/")
    rows = app.locator("[data-sortable-item]")

    _drag(app, rows.nth(3), rows.nth(1))

    assert _shown(app) == ["Software", "Kantoor", "Hosting", "Reiskosten"]
    app.wait_for_load_state("networkidle")
    assert _stored() == ["Software", "Kantoor", "Hosting", "Reiskosten"]


def test_an_arrow_moves_it_and_keeps_the_focus_for_the_next_press(app, categories):
    app.goto(app.base + "/uitgaven/categorieen/")
    down = app.get_by_role("button", name="Software omlaag")

    down.focus()
    app.keyboard.press("Enter")
    app.keyboard.press("Enter")

    assert _shown(app) == ["Hosting", "Reiskosten", "Software", "Kantoor"]
    expect(app.get_by_role("button", name="Software omlaag")).to_be_focused()
    app.wait_for_load_state("networkidle")
    assert _stored() == ["Hosting", "Reiskosten", "Software", "Kantoor"]
    expect(app.get_by_role("button", name="Hosting omhoog")).to_be_disabled()


def test_when_saving_fails_the_rows_go_back_with_a_message(app, categories):
    app.tolerate.append("409")  # the refused save, on purpose
    app.goto(app.base + "/uitgaven/categorieen/")
    # Another tab adds a category: this page's order no longer names them all.
    ExpenseCategory.objects.create(name="Telefoon", sort_order=9)

    app.get_by_role("button", name="Software omlaag").click()

    expect(app.get_by_role("alert")).to_contain_text("De volgorde is niet bewaard")
    assert _shown(app) == NAMES
    assert _stored() == [*NAMES, "Telefoon"]


def test_when_huismus_cant_be_reached_the_rows_go_back_too(app, categories):
    """The Mac or Windows app closed behind the window, or the network gone."""
    app.tolerate.append("ERR_FAILED")
    app.goto(app.base + "/uitgaven/categorieen/")
    app.route("**/categorieen/volgorde/", lambda route: route.abort())

    app.get_by_role("button", name="Software omlaag").click()

    expect(app.get_by_role("alert")).to_contain_text("De volgorde is niet bewaard")
    assert _shown(app) == NAMES
    assert _stored() == NAMES


def test_on_a_phone_the_arrows_are_big_enough_to_tap(app, categories):
    """WCAG 2.2 AA: a target of at least 24 by 24 px."""
    app.set_viewport_size({"width": 360, "height": 800})
    app.goto(app.base + "/uitgaven/categorieen/")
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

    assert page.url.endswith(f"#categorie-{categories[3].pk}")
    assert _stored() == ["Software", "Hosting", "Kantoor", "Reiskosten"]
    context.close()
