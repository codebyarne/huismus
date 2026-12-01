# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The ledger (issue #397): every invoice, credit note, payment and expense
as a booking on accounts, each account with a kind and an RGS code. The
user never books debit and credit: Huismus derives the bookings from what
they already do (journal.py). The year overview (reports/year_overview.py,
and with it the profit and loss statement) and the auditfile (export/xaf.py)
read from here, so they can never differ."""
