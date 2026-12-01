# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""One transfer for several invoices (#255): how the amount is laid over
them. Each gets what is open on it, oldest first; the last one gets what
is left, less or more."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from huismus.bank.matching import OpenInvoice
from huismus.bank.splitting import split


def _invoice(pk, open_cents):
    return OpenInvoice(
        pk=pk, number=f"2026-{pk:03}", outstanding_cents=open_cents, names=(), ibans=()
    )


A, B, C = _invoice(1, 121000), _invoice(2, 60500), _invoice(3, 30000)


def test_exactly_what_is_open_pays_each_in_full():
    assert split(181500, [A, B]) == [(A, 121000), (B, 60500)]


def test_less_leaves_the_rest_open_on_the_last_that_gets_something():
    assert split(150000, [A, B, C]) == [(A, 121000), (B, 29000)]


def test_more_goes_onto_the_last():
    assert split(200000, [A, B]) == [(A, 121000), (B, 79000)]


def test_one_invoice_gets_the_whole_amount():
    assert split(5000, [B]) == [(B, 5000)]


def test_nothing_to_split_over_is_refused():
    with pytest.raises(ValueError):
        split(5000, [])


def test_a_line_going_out_is_refused():
    with pytest.raises(ValueError):
        split(-5000, [A])


@given(
    amount=st.integers(min_value=1, max_value=10**9),
    opens=st.lists(st.integers(min_value=1, max_value=10**8), min_size=1, max_size=8),
)
def test_the_parts_add_up_to_the_amount_to_the_cent(amount, opens):
    invoices = [_invoice(pk, cents) for pk, cents in enumerate(opens, start=1)]
    parts = split(amount, invoices)

    assert sum(cents for _, cents in parts) == amount
    assert all(cents > 0 for _, cents in parts)
    # In the order given, and every part but the last is what is open on it.
    assert [invoice for invoice, _ in parts] == invoices[: len(parts)]
    assert all(cents == invoice.outstanding_cents for invoice, cents in parts[:-1])
