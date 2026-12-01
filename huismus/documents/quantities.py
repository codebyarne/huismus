# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A stored quantity as people write it: the editor and the document's
page both show it without the three decimals it is stored with."""

from decimal import Decimal


def plain_quantity(value: Decimal) -> Decimal:
    """Decimal("1.000") -> Decimal("1"), Decimal("2.500") -> Decimal("2.5"):
    shown in the editor without the three stored decimals ("1.000" reads as
    one thousand in Dutch)."""
    if value == value.to_integral_value():
        return value.quantize(Decimal(1))
    return value.normalize()
