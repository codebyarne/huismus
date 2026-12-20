# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Patterns that make a browser test pass or fail by luck. No browser needed."""

import ast
import re
from pathlib import Path

E2E = Path(__file__).parent

# expect(page).to_have_url(re.compile(r"/$")) after a click also matches
# the page the click came from (/login/?next=/, /nepdata/leegmaken/), so
# it passes before the next page is there. The test then goes on while
# the form is still on its way: in WebKit on CI the login was lost
# halfway (test_set_a_password_then_turn_it_off). Compare the whole
# address instead: expect(page).to_have_url(page.base + "/").
LOOSE_URL = re.compile(r"""to_have_url\(\s*re\.compile\(\s*r?["']/\$["']""")


def test_no_browser_test_waits_for_an_address_ending_in_a_slash():
    # The whole file, not line by line: ruff format may spread the call
    # over several lines, and \s* in LOOSE_URL covers the line breaks.
    loose = [
        f"{path.name}:{text.count('\n', 0, match.start()) + 1}"
        for path in sorted(E2E.glob("*.py"))
        if path.name != Path(__file__).name
        for text in [path.read_text()]
        for match in LOOSE_URL.finditer(text)
    ]
    assert loose == []


def test_the_check_also_sees_a_call_over_several_lines():
    assert LOOSE_URL.search('expect(app).to_have_url(\n    re.compile(r"/$")\n)')


# A form whose answer is a download (the export's ZIP) is a navigation for
# the browser, and every Playwright query (expect, evaluate) waits until it
# is over. An expect() inside `with page.expect_download():` therefore only
# sees the page after the file arrived, never while it waits: the spinner
# test passed only in the half second before app.js cleared the class, and
# Firefox on CI missed it (BUGS-BY-HAND.md, 2026-11-03). Look at a waiting
# state from inside the page instead (test_export.py).
def _expects_while_downloading(source: str) -> list[int]:
    found = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.With):
            continue
        waits_for_download = any(
            isinstance(item.context_expr, ast.Call)
            and isinstance(item.context_expr.func, ast.Attribute)
            and item.context_expr.func.attr == "expect_download"
            for item in node.items
        )
        if not waits_for_download:
            continue
        for statement in node.body:
            for call in ast.walk(statement):
                if (
                    isinstance(call, ast.Call)
                    and isinstance(call.func, ast.Name)
                    and call.func.id == "expect"
                ):
                    found.append(call.lineno)
    return found


def test_no_browser_test_looks_at_the_page_while_a_download_is_on_its_way():
    looking = [
        f"{path.name}:{line}"
        for path in sorted(E2E.glob("*.py"))
        if path.name != Path(__file__).name
        for line in _expects_while_downloading(path.read_text())
    ]
    assert looking == []


def test_the_download_check_sees_an_expect_inside_the_block():
    source = (
        "with app.expect_download():\n"
        "    button.click()\n"
        "    expect(button).to_have_class('is-loading')\n"
    )
    assert _expects_while_downloading(source) == [3]
    assert _expects_while_downloading("with app.expect_download():\n    button.click()\n") == []


# A click that sends a form is answered by the server later. A test that
# reads the database on the very next line reads it before the save, and
# passes only while the browser is fast: WebKit on CI wasn't, and
# test_private_paid and test_begun_own failed with DoesNotExist (#519).
# Wait for what the page says first ("Uitgave opgeslagen."), then read.
# The same for page.goto right after a click: the new page can break off
# the request the click sent. And for an assert on page.url right after a click: use
# expect(page).to_have_url, which waits (test_sorting, #519).
def _database_read_right_after_a_click(source: str) -> list[int]:
    def calls(node, name):
        return any(
            isinstance(call, ast.Call)
            and isinstance(call.func, ast.Attribute)
            and call.func.attr == name
            for call in ast.walk(node)
        )

    def reads_database(node):
        return any(
            isinstance(attribute, ast.Attribute) and attribute.attr == "objects"
            for attribute in ast.walk(node)
        )

    def asserts_on_the_address(node):
        # assert page.url.endswith(...): read once, before the page moved;
        # expect(page).to_have_url(...) waits instead.
        return isinstance(node, ast.Assert) and any(
            isinstance(attribute, ast.Attribute) and attribute.attr == "url"
            for attribute in ast.walk(node)
        )

    def leaves_the_page(node):
        # page.goto right after a click: the new page can break off the
        # request the click sent (test_hours, WebKit on CI, 2026-12-18).
        return isinstance(node, ast.Expr) and calls(node, "goto")

    found = []
    for node in ast.walk(ast.parse(source)):
        for field in ("body", "orelse", "finalbody"):
            statements = getattr(node, field, None)
            if not isinstance(statements, list):
                continue
            for click, after in zip(statements, statements[1:], strict=False):
                if (
                    isinstance(click, ast.Expr)
                    and calls(click, "click")
                    and not isinstance(after, (ast.FunctionDef, ast.ClassDef))
                    and (
                        reads_database(after)
                        or asserts_on_the_address(after)
                        or leaves_the_page(after)
                    )
                ):
                    found.append(after.lineno)
    return found


def test_no_browser_test_reads_the_database_right_after_a_click():
    found = [
        f"{path.name}:{line}"
        for path in sorted(E2E.glob("*.py"))
        if path.name != Path(__file__).name
        for line in _database_read_right_after_a_click(path.read_text())
    ]
    assert found == []


def test_the_check_sees_a_database_read_right_after_a_click():
    source = "def test_x(app):\n    app.get_by_role('button').click()\n    Expense.objects.get()\n"
    assert _database_read_right_after_a_click(source) == [3]
    waited = source.replace(
        "    Expense", "    expect(app.get_by_text('Opgeslagen.')).to_be_visible()\n    Expense"
    )
    assert _database_read_right_after_a_click(waited) == []


def test_the_check_sees_leaving_the_page_right_after_a_click():
    source = "def test_x(page):\n    page.get_by_role('button').click()\n    page.goto('/')\n"
    assert _database_read_right_after_a_click(source) == [3]
    waited = source.replace(
        "    page.goto",
        "    expect(page.get_by_text('Verwijderd.')).to_be_visible()\n    page.goto",
    )
    assert _database_read_right_after_a_click(waited) == []


def test_the_check_sees_an_address_read_right_after_a_click():
    source = (
        "def test_x(page):\n"
        "    page.get_by_role('button').click()\n"
        "    assert page.url.endswith('#x')\n"
    )
    assert _database_read_right_after_a_click(source) == [3]


def test_every_new_browser_context_says_its_language():
    """A context made by hand doesn't get browser_context_args (conftest):
    without a locale the app follows the machine's language, and a test
    that reads "Sluiten" finds "Close" on a machine in English
    (test_the_notice_closes_without_javascript, 2026-12-20). Give it
    locale="nl-NL", or **browser_context_args, or a dict that has one."""
    missing = []
    for path in sorted(E2E.glob("*.py")):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if not (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "new_context"
            ):
                continue
            names = {keyword.arg for keyword in node.keywords}
            if "locale" in names or None in names:  # None: **something
                continue
            missing.append(f"{path.name}:{node.lineno}")
    assert missing == []
