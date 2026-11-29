# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""net_line_totals_cents(): each line without VAT, for the e-invoice
(#169), which states every line without VAT. With prices including VAT the
VAT is taken out per rate group (compute_totals()), so a line's share of it
is spread over the lines of its group; the lines of a group always add up
to the group without VAT, to the cent."""

from decimal import Decimal

from hypothesis import given
from hypothesis import strategies as st

from huismus.documents.totals import LineInput, compute_totals, net_line_totals_cents


def test_without_vat_in_the_prices_the_lines_are_the_line_totals():
    lines = [LineInput(Decimal("3"), 1000, 2100), LineInput(None, -500, 900)]
    assert net_line_totals_cents(lines) == [3000, -500]


def test_three_times_ten_euros_including_vat():
    # The group: 3000 including VAT, 521 VAT, 2479 without.
    assert net_line_totals_cents(
        [LineInput(Decimal("3"), 1000, 2100)], prices_include_vat=True
    ) == [2479]


def test_two_lines_of_one_group_add_up_to_the_group():
    lines = [LineInput(None, 1000, 2100), LineInput(None, 1000, 2100)]
    # 2000 × 21/121 = 347,1 → 347 VAT, 1653 without: 827 + 826.
    nets = net_line_totals_cents(lines, prices_include_vat=True)
    assert sum(nets) == 1653
    assert sorted(nets) == [826, 827]


def test_the_rest_cent_goes_to_the_largest_line():
    lines = [LineInput(None, 100, 2100), LineInput(None, 10000, 2100)]
    nets = net_line_totals_cents(lines, prices_include_vat=True)
    totals = compute_totals(lines, prices_include_vat=True)
    assert sum(nets) == totals.subtotal_cents
    # 100 × 100/121 = 82,6 → 83; the rest is on the line of € 100.
    assert nets[0] == 83


_lines = st.lists(
    st.builds(
        LineInput,
        st.one_of(
            st.none(),
            st.decimals(min_value=Decimal("-50"), max_value=Decimal("50"), places=2),
        ),
        st.integers(min_value=-1_000_000, max_value=1_000_000),
        st.sampled_from([0, 900, 2100]),
    ),
    min_size=1,
    max_size=12,
)


@given(_lines, st.booleans())
def test_the_lines_of_each_rate_add_up_to_the_rate_without_vat(lines, prices_include_vat):
    nets = net_line_totals_cents(lines, prices_include_vat=prices_include_vat)
    totals = compute_totals(lines, prices_include_vat=prices_include_vat)
    for rate_bp, subtotal in totals.subtotal_per_rate:
        assert (
            sum(net for line, net in zip(lines, nets, strict=True) if line.tax_rate_bp == rate_bp)
            == subtotal
        )


def test_of_two_equal_lines_the_first_gets_the_rest_cent():
    lines = [LineInput(None, 1000, 2100), LineInput(None, 1000, 2100)]
    assert net_line_totals_cents(lines, prices_include_vat=True) == [827, 826]
