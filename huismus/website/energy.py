# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What building Huismus took in electricity and water (issue #552).

The page "Zo wordt Huismus gemaakt" shows it: the tokens the AI read and wrote
while building Huismus (counted), what that took in electricity and in water
for cooling (estimated), and two comparisons a visitor knows. Every factor
comes from a published source, with its link and date in `SOURCES`; how the
numbers are counted and how to bring them up to date is in docs/energie.md.

The count is a floor (huismus-intern/besluiten.md, 2026-12-20): sessions on
the owner's computer without Remote Control, CI, the owner's own devices and
the training of the model are not in it. The page says so next to the numbers.

These are not amounts of money, so the hard rules on cents don't apply; still
everything below is whole numbers and fractions, so the page shows the same
figure on every machine.
"""

from dataclasses import dataclass
from datetime import date
from fractions import Fraction

# ---------- The count (docs/energie.md, "Bijwerken") ----------

# The day the tokens were counted. The page shows it ("Stand: …").
COUNTED_ON = date(2026, 12, 21)
# The tokens of the Claude Code sessions that built Huismus, by kind, as the
# sessions themselves report them. Cache reads are context the model reads
# again at each step; they are far cheaper than fresh input.
TOKENS = {
    "input": 7_008_831,
    "cache_write": 141_963_853,
    "cache_read": 7_559_773_401,
    "output": 20_405_748,
}

# ---------- The factors, each from one source ----------

# Hausfather counted 3.2 billion Claude Code tokens (96 % cache reads) and
# estimated them at about 170 kWh, between 70 and 330 kWh across three published methods.
# Huismus uses the same ratio per token.
SOURCE_TOKENS = 3_200_000_000
SOURCE_KWH = 170
SOURCE_KWH_LOW = 70
SOURCE_KWH_HIGH = 330
SOURCE_CACHE_READ_SHARE = Fraction(96, 100)
# Google's water use for cooling (WUE, category 2), litres per kWh.
WATER_LITRES_PER_KWH = Fraction(115, 100)
# The average Dutch household uses this much electricity in a year.
HOUSEHOLD_KWH_PER_YEAR = 2430
# An average shower in the Netherlands, in litres.
SHOWER_LITRES = Fraction(569, 10)


@dataclass(frozen=True)
class Source:
    name: str
    title: str
    url: str
    published: str  # as the source itself dates it
    checked: date  # when Huismus read the number at the source


SOURCES = {
    "tokens": Source(
        "Zeke Hausfather, The Climate Brink",
        "The real energy use of agentic AI",
        "https://www.theclimatebrink.com/p/the-real-energy-use-of-agentic-ai",
        "2026-08-05",
        date(2026, 12, 20),
    ),
    "water": Source(
        "Google",
        "Measuring the environmental impact of delivering AI at Google Scale (3.3)",
        "https://arxiv.org/abs/2508.15734",
        "2025-08-21",
        date(2026, 12, 20),
    ),
    "household": Source(
        "Milieu Centraal",
        "Gemiddeld energieverbruik",
        "https://www.milieucentraal.nl/energie-besparen/inzicht-in-je-energierekening/gemiddeld-energieverbruik/",
        "2026-09-04",
        date(2026, 12, 20),
    ),
    "shower": Source(
        "CBS",
        "Watergebruik thuis 2021, 6. De douche",
        "https://www.cbs.nl/nl-nl/longread/aanvullende-statistische-diensten/2022/watergebruik-thuis--wgt---2021/6-de-douche",
        "2022-09-12",
        date(2026, 12, 20),
    ),
}


@dataclass(frozen=True)
class Range:
    """A middle estimate with its low and high bound, rounded for the page."""

    low: int
    middle: int
    high: int


@dataclass(frozen=True)
class Footprint:
    tokens: int
    cache_read_percent: int
    kwh: Range
    litres: Range
    household_days: Range
    showers: Range


def round_half_up(value: Fraction, step: int = 1) -> int:
    """Half up to a multiple of `step`: 64.5 kWh → 65, 74 litres → 70."""
    return int((value / step + Fraction(1, 2)) // 1) * step


def footprint(tokens: dict[str, int] = TOKENS) -> Footprint:
    """The numbers on the page, from the tokens and the factors above."""
    total = sum(tokens.values())
    kwh = {
        name: Fraction(total * source_kwh, SOURCE_TOKENS)
        for name, source_kwh in (
            ("low", SOURCE_KWH_LOW),
            ("middle", SOURCE_KWH),
            ("high", SOURCE_KWH_HIGH),
        )
    }
    litres = {name: value * WATER_LITRES_PER_KWH for name, value in kwh.items()}

    def rounded(values: dict[str, Fraction], step: int = 1) -> Range:
        return Range(*(round_half_up(values[name], step) for name in ("low", "middle", "high")))

    return Footprint(
        tokens=total,
        cache_read_percent=(
            round_half_up(Fraction(100 * tokens["cache_read"], total)) if total else 0
        ),
        kwh=rounded(kwh),
        litres=rounded(litres, 10),
        household_days=rounded({k: v * 365 / HOUSEHOLD_KWH_PER_YEAR for k, v in kwh.items()}),
        showers=rounded({k: v / SHOWER_LITRES for k, v in litres.items()}),
    )
