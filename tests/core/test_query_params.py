# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Numbers from an address or a form (huismus/core/query_params.py)."""

from django.http import QueryDict

from huismus.core.query_params import int_param, shown_rows


def test_a_missing_or_garbled_number_gets_the_default():
    params = QueryDict("jaar=2025&klant=abc&leeg=")
    assert int_param(params, "jaar") == 2025
    assert int_param(params, "klant") is None
    assert int_param(params, "leeg", 7) == 7
    assert int_param(params, "nergens", 7) == 7


def test_meer_laden_never_shows_fewer_than_the_first_step():
    assert shown_rows(QueryDict(""), 50) == 50
    assert shown_rows(QueryDict("toon=100"), 50) == 100
    assert shown_rows(QueryDict("toon=3"), 50) == 50
    assert shown_rows(QueryDict("toon=-5"), 50) == 50
    assert shown_rows(QueryDict("toon=veel"), 50) == 50
