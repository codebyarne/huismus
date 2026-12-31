# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A booking of the ledger and its lines (issue #397): what every part of
the journal is made of. The journal itself is journal.py."""

from dataclasses import dataclass, field
from datetime import date

from .accounts import INPUT_VAT, VAT_TO_PAY

SALES, BANK_JOURNAL, PURCHASES, GENERAL = "VK", "BNK", "IK", "MEM"
# The accounts of what is owed and claimed back in the VAT return: not the
# VAT that is in no box.
VAT_RETURN_ACCOUNTS = {*VAT_TO_PAY.values(), INPUT_VAT}
# The VAT code of input VAT: box 5b of the VAT return.
INPUT_VAT_CODE = "5b"


@dataclass(frozen=True)
class VatInfo:
    """The VAT that a revenue or cost line is the base of."""

    code: str  # the box of the VAT return, or INPUT_VAT_CODE
    percent: str  # "21", "9", "0", or another rate of an old document
    cents: int  # debit positive, as the line


@dataclass
class Line:
    account: str
    cents: int  # debit positive, credit negative
    description: str = ""
    contact_id: int | None = None
    vat: VatInfo | None = None


@dataclass
class Transaction:
    journal: str
    day: date
    description: str
    reference: str
    invoice: str = ""
    lines: list[Line] = field(default_factory=list)
    # The correction for the year of VAT on shared costs (#282): its cost
    # lines carry no VatInfo, so the year overview needs this to count them.
    year_correction: bool = False
