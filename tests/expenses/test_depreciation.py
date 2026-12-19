# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Linear depreciation per month (#124, docs/belastingregels.md section 9)."""

from datetime import date

from hypothesis import given
from hypothesis import strategies as st

from huismus.expenses.depreciation import Plan, max_percent_exceeded


def test_the_example_of_the_source_three_months_of_a_year():
    # "(€ 30.000 - € 5.000) : 10 = € 2.500 per jaar", "3/12 x € 2.500 = € 625."
    plan = Plan(
        cost_cents=3_000_000, residual_cents=500_000, life_years=10, start=date(2026, 10, 1)
    )
    assert plan.in_year(2026) == 62_500
    assert plan.in_year(2027) == 250_000


def test_a_start_in_the_middle_of_a_month_counts_that_month():
    plan = Plan(cost_cents=120_000, residual_cents=0, life_years=5, start=date(2026, 3, 31))
    assert plan.in_year(2026) == 20_000  # March to December: 10 months of € 20


def test_the_months_add_up_to_cost_minus_residual():
    plan = Plan(cost_cents=100_000, residual_cents=0, life_years=3, start=date(2026, 5, 1))
    assert sum(plan.in_year(y) for y in range(2025, 2031)) == 100_000
    assert plan.monthly()[-1][0] == date(2029, 4, 1)


def test_book_value_at_the_end_of_a_year():
    plan = Plan(cost_cents=120_000, residual_cents=20_000, life_years=5, start=date(2026, 1, 1))
    assert plan.book_value_end(2025) == 120_000
    assert plan.book_value_end(2026) == 100_000
    assert plan.book_value_end(2030) == 20_000
    assert plan.book_value_end(2040) == 20_000


@given(
    cost=st.integers(min_value=1, max_value=10**10),
    rest_share=st.integers(min_value=0, max_value=100),
    years=st.integers(min_value=1, max_value=50),
    month=st.integers(min_value=1, max_value=12),
)
def test_every_plan_ends_exactly_at_the_residual(cost, rest_share, years, month):
    residual = cost * rest_share // 100
    plan = Plan(cost, residual, years, date(2026, month, 15))
    months = plan.monthly()
    assert len(months) == years * 12
    assert sum(cents for _, cents in months) == cost - residual
    assert all(cents >= 0 for _, cents in months)
    assert max(c for _, c in months) - min(c for _, c in months) <= 1


def test_at_most_20_percent_of_the_cost_per_year_and_10_for_goodwill():
    assert not max_percent_exceeded(100_000, 0, 5, goodwill=False)
    assert max_percent_exceeded(100_000, 0, 4, goodwill=False)
    assert not max_percent_exceeded(100_000, 20_000, 4, goodwill=False)
    assert max_percent_exceeded(100_000, 0, 9, goodwill=True)
    assert not max_percent_exceeded(100_000, 0, 10, goodwill=True)
