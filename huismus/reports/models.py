# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
from django.db import models
from django.utils.translation import gettext_lazy as _


class VatFiling(models.Model):
    """A VAT return the user said they filed (issue #377): the amounts
    Huismus counted for that period at that moment, so the report can say
    when they change later. What the user actually filed may differ (they
    round to whole euros, they may fill in 1d); this is what Huismus
    counted. It holds no link to a document or expense and changes none.

    `amounts` (integer cents, CLAUDE.md hard rule 1): {"boxes": {code:
    [revenue, vat]}, "owed": 5a, "input_vat": 5b, "reverse_charged":
    "waarvan verlegd"}. reports.filing reads and writes it."""

    # "2026-Q3", "2026-07" or "2026", as Period prints it.
    period = models.CharField(_("periode"), max_length=7, unique=True)
    first_day = models.DateField(_("eerste dag"))
    last_day = models.DateField(_("laatste dag"))
    filed_at = models.DateTimeField(_("vastgelegd op"))
    amounts = models.JSONField(_("bedragen"))

    class Meta:
        verbose_name = _("vastgelegde btw-aangifte")
        verbose_name_plural = _("vastgelegde btw-aangiftes")
        ordering = ["first_day"]

    def __str__(self) -> str:
        return self.period
