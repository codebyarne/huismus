# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What an AI assistant can do in Huismus (SPEC.md M16). Since
huismus-intern/besluiten.md, 2026-11-21 "een assistent mag wat jij mag"
(#273): what the user may do in the app, an assistant may do here, and what
can't be undone or goes outside asks the user first.

Five kinds of tool:

- "read": changes nothing. Marked read-only, so the assistant's app may
  run it without asking: the overview with Te doen, documents and their
  PDF, contacts, expenses, categories, the receipts without an expense,
  the bank page, the year overview, the VAT return, and the settings an
  assistant needs (never passwords, keys or backups). The previews before
  a "confirm" are read tools too.
- "draft": makes or changes a draft, through the editor's own forms and
  documents.drafts: a new one, a copy, a quote turned into an invoice, a
  credit note.
- "add": adds an expense, through the expense page's own forms and
  expenses.adding, with a receipt from the tray if given (SPEC.md M20,
  part 2). It gets no number and the user can still change or delete it
  in the app, so it is not marked destructive.
- "change": changes what the user can change back: an expense (marked to
  check again), a receipt from the tray onto an expense, categories,
  customers and archiving them, skipping a bank line. Not destructive
  either; the answer has the path to the place in Huismus.
- "confirm": what can't be undone or goes outside (huismus-intern/
  besluiten.md, 2026-11-22, "AI-koppeling deel 2"): issuing, sending a
  quote, mailing, a reminder, recording a payment, a quote's answer,
  deleting, "Toch bewerken" and undoing it, booking a bank line and
  undoing that. Marked destructive and never read-only, so the
  assistant's app asks the user first; the button is the app's, the
  assistant cannot press it. Each has a preview tool before it that says
  what will happen (a quote's answer: get_document).

Every action goes through the same function as the app's screen (issue(),
send_quote(), send_document(), documents.drafts, documents.payments,
documents.quoting, documents.reopening, expenses.adding, ContactForm,
bank.reading), so numbering, totals and immutability are checked where
they always are. Contact persons stay in the app for now.

Titles are gettext, shown in the default language from the settings
(assistants.views); descriptions are English, for the assistant."""

from .catalog import BY_NAME, TOOLS

__all__ = ["BY_NAME", "TOOLS"]
