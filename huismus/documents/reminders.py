# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""How many payment reminders went out for an invoice, and whether it is
time for another (#376, on top of #114).

Only a reminder that went out counts: a failed attempt is in the timeline,
but the customer never got it. Nothing is stored for this; it is read from
the mail log (EmailLog.reminder). Huismus never sends one by itself: it
only says when another one makes sense, and the user clicks."""

from dataclasses import dataclass
from datetime import date

from django.utils import timezone

# Days after the last reminder before Te doen asks for another one
# (product-owner agent 2026-12-01, #376). Fixed, not a setting, and not a
# rule from any law: the app says nowhere that it is.
NEXT_REMINDER_AFTER_DAYS = 14


@dataclass(frozen=True)
class Reminders:
    count: int
    # The local date the last one went out, or None without any.
    last_on: date | None

    @property
    def next_number(self) -> int:
        """The number of the reminder the user would send now: 1, 2, 3…"""
        return self.count + 1

    def wants_another(self, today: date) -> bool:
        """Whether a reminder makes sense now: none went out yet, or the
        last one is NEXT_REMINDER_AFTER_DAYS or more ago."""
        if self.last_on is None:
            return True
        return (today - self.last_on).days >= NEXT_REMINDER_AFTER_DAYS


def sent_reminders(invoice) -> Reminders:
    sent = invoice.emails.filter(succeeded=True, reminder=True)
    last = sent.order_by("-sent_at").values_list("sent_at", flat=True).first()
    return Reminders(
        count=sent.count(),
        last_on=timezone.localdate(last) if last else None,
    )
