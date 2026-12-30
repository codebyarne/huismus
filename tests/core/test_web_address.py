# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A web address as people type it: without https:// (core.forms.WebAddressInput)."""

import pytest

from huismus.core.forms import WebAddressInput


@pytest.mark.parametrize(
    ("typed", "address"),
    [
        ("voorbeeld.example", "https://voorbeeld.example"),
        ("www.voorbeeld.example", "https://www.voorbeeld.example"),
        ("  voorbeeld.example/over-mij?taal=nl ", "https://voorbeeld.example/over-mij?taal=nl"),
        ("//voorbeeld.example", "https://voorbeeld.example"),
        ("voorbeeld.example:8443/x", "https://voorbeeld.example:8443/x"),
        # What has a scheme stays what the user typed.
        ("https://voorbeeld.example", "https://voorbeeld.example"),
        ("http://voorbeeld.example", "http://voorbeeld.example"),
        ("javascript:alert(1)", "javascript:alert(1)"),
        ("mailto:info@voorbeeld.example", "mailto:info@voorbeeld.example"),
        # No address at all: for the field's own check.
        ("info@voorbeeld.example", "info@voorbeeld.example"),
        ("voorbeeld", "voorbeeld"),
        ("mijn site.example", "mijn site.example"),
        ("", ""),
    ],
)
def test_an_address_without_https_gets_it(typed, address):
    assert WebAddressInput().value_from_datadict({"site": typed}, {}, "site") == address


def test_a_field_that_is_not_there_stays_away():
    assert WebAddressInput().value_from_datadict({}, {}, "site") is None


def test_the_browser_does_not_check_the_address_itself():
    # type="url" refuses an address without https:// before Huismus sees it.
    html = WebAddressInput().render("site", "")
    assert 'type="text"' in html and 'inputmode="url"' in html
