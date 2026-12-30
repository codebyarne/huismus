# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Verwijderen works the same everywhere (SPEC.md M57; owner, 2026-12-30:
the letterhead had a tick box where the logo had a trash icon). What goes
with Opslaan is core/_remove.html; what goes right away asks first, in one
kind of dialog. These tests read the templates, so a new one that does it
its own way turns them red."""

import re
from pathlib import Path

TEMPLATES = Path(__file__).resolve().parents[2] / "huismus" / "templates"
SHARED = "core/_remove.html"
INCLUDE = '{% include "core/_remove.html" with '


def _templates():
    for path in sorted(TEMPLATES.rglob("*.html")):
        text = re.sub(r"{% comment %}.*?{% endcomment %}", "", path.read_text("utf-8"), flags=re.S)
        yield path.relative_to(TEMPLATES).as_posix(), text


def test_a_delete_tick_box_is_only_in_the_shared_part():
    own_way = []
    for name, text in _templates():
        rest = "\n".join(line.split(INCLUDE)[0] for line in text.splitlines())
        # Handed to business/_kept_pdf.html and business/_file_row.html, which use the part.
        rest = re.sub(r' clear(_name|_ticked)?=("[\w-]+"|[\w.]+)', "", rest)
        if name != SHARED and re.search(r"\.DELETE\b|form\.\w+_clear\b|-clear\b", rest):
            own_way.append(name)
    assert not own_way, f"use {SHARED} for these: {own_way}"


def test_what_the_shared_part_deletes_is_dimmed():
    users = [(name, text) for name, text in _templates() if INCLUDE in text]
    assert len(users) >= 5
    for name, text in users:
        assert "removable" in text, f"{name}: no element with the class removable"


def test_every_dialog_that_deletes_looks_the_same():
    found = 0
    for name, text in _templates():
        for dialog in re.findall(r"<dialog\b.*?</dialog>", text, flags=re.S):
            if '<use href="#trash">' not in dialog:
                continue
            found += 1
            foot = dialog.split('class="dialog-foot"')[1]
            assert re.search(
                r'class="dialog-icon is-danger"[^>]*><svg[^>]*><use href="#trash">', dialog
            ), name
            assert '{% translate "Annuleren" %}' in foot, name
            assert re.search(r'class="btn btn-danger">{% translate "Verwijderen" %}<', foot), name
    assert found >= 9


def test_every_button_that_opens_such_a_dialog_is_red():
    for name, text in _templates():
        for button in re.findall(
            r"<button\b[^>]*show-modal[^>]*>\s*<svg[^>]*><use href=\"#trash\">", text
        ):
            if "niet-verwijderen" not in button:  # says why it can't be deleted
                assert "btn-danger-quiet" in button, f"{name}: {button}"
