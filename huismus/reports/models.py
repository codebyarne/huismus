# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
from django.db import models
from django.utils.translation import gettext_lazy as _

from huismus.core.models import TimestampedModel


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


class VatPayment(TimestampedModel):
    """VAT of a return paid or received without a line of a bank statement
    (issue #110; the owner, 2026-12-31): from a bank without statements in
    Huismus, or privately. The user fills it in with the VAT return. One
    from a statement is a bank line (BankTransaction.State.VAT)."""

    # The return it was for, as in VatFiling. One payment per return.
    period = models.CharField(_("periode"), max_length=7, unique=True)
    first_day = models.DateField(_("eerste dag"))
    last_day = models.DateField(_("laatste dag"))
    paid_on = models.DateField(_("betaald op"))
    # Paid to the Belastingdienst; below zero: received from it.
    amount_cents = models.BigIntegerField(_("bedrag (cent)"))
    # From or to the owner's own account: a private deposit or withdrawal.
    privately = models.BooleanField(_("privé betaald"), default=False)

    class Meta:
        verbose_name = _("btw-betaling")
        verbose_name_plural = _("btw-betalingen")
        ordering = ["first_day"]

    def __str__(self) -> str:
        return self.period


class YearClosing(models.Model):
    """A year the user closed (issue #407; the owner, 2026-12-31): the
    balance sheet at its end and its result as Huismus counted them then, so
    the page can say when they change later. As a VatFiling it refuses
    nothing and changes no document or expense.

    `amounts` (integer cents, CLAUDE.md hard rule 1): {account number:
    [name, cents]}. reports.closing reads and writes it."""

    year = models.PositiveIntegerField(_("jaar"), unique=True)
    closed_at = models.DateTimeField(_("afgesloten op"))
    amounts = models.JSONField(_("bedragen"))

    class Meta:
        verbose_name = _("afgesloten jaar")
        verbose_name_plural = _("afgesloten jaren")
        ordering = ["year"]

    def __str__(self) -> str:
        return str(self.year)
