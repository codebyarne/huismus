# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Every fifth release brings a code health pass (docs/desloppify.md); the job
`security` in release.yml stops the sixth through scripts/desloppify_ronde.py."""

import importlib.util
import tomllib
from pathlib import Path

from django.conf import settings

ROOT = Path(settings.BASE_DIR)

_spec = importlib.util.spec_from_file_location("ronde", ROOT / "scripts/desloppify_ronde.py")
ronde = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ronde)

RELEASED = [(0, 2, 0), (0, 2, 1), (0, 2, 2), (0, 2, 3), (0, 2, 4), (0, 2, 5)]


def test_five_releases_after_a_pass_go_out():
    for releasing in [(0, 2, 1), (0, 2, 2), (0, 2, 3), (0, 2, 4), (0, 2, 5)]:
        released = [v for v in RELEASED if v <= releasing]  # its own tag counts not
        assert ronde.releases_since((0, 2, 0), releasing, released) < ronde.EVERY


def test_the_sixth_waits_for_a_pass():
    assert ronde.releases_since((0, 2, 0), (0, 2, 6), RELEASED) == ronde.EVERY


def test_a_new_pass_starts_the_count_again():
    assert ronde.releases_since((0, 2, 5), (0, 2, 6), RELEASED) == 0


def test_versions_compare_as_numbers_not_text():
    assert ronde.parse("v0.2.10") > ronde.parse("0.2.9")


def test_the_last_pass_is_not_after_this_version():
    last_pass = tomllib.loads((ROOT / "docs/desloppify.toml").read_text())["na_release"]
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    assert ronde.parse(last_pass) <= ronde.parse(version)


def test_the_release_runs_the_check():
    workflow = (ROOT / ".github/workflows/release.yml").read_text()
    assert "scripts/desloppify_ronde.py" in workflow
