# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The payment of a VAT return (issue #110, design ronde-110-aanvullen):
what the VAT return page shows of it, and Btw betaald, for a payment that
is on no bank statement in Huismus or was made privately."""

from dataclasses import dataclass, replace
from datetime import date

from django import forms
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from huismus.bank.models import BankTransaction
from huismus.business.models import Settings
from huismus.core.forms import EuroCentsField, HTML5DateInput
from huismus.core.templatetags.money import money
from huismus.ledger.vat_bookings import vat_returns_paid
from huismus.ledger.vat_payments import MAX_ROUNDING_CENTS, ReturnPaid

from .models import VatPayment
from .periods import Period


@dataclass(frozen=True)
class Payment:
    """The payment of a period, as the card shows it."""

    day: date
    # Paid; below zero: received.
    signed_cents: int
    privately: bool = False
    # From a bank statement: undone on Bank, not here.
    from_bank: bool = False
    # What the return came to, when the difference is more than a rounding.
    counted_cents: int | None = None

    @property
    def cents(self) -> int:
        return abs(self.signed_cents)

    @property
    def received(self) -> bool:
        return self.signed_cents < 0


@dataclass(frozen=True)
class PaymentCard:
    """The card Betaling: the payment, or None with a way to fill it in."""

    payment: Payment | None


def payment_card(period: Period, balance_cents: int) -> PaymentCard | None:
    """No card for a period that isn't over, that came to nothing, or that
    shares days with another return that was paid: a month in a quarter, or
    the year around it."""
    if period.last_day >= period.today:
        return None
    overlapping = False
    for paid, payment in vat_returns_paid(period.today):
        if (paid.first, paid.last) == (period.first_day, period.last_day):
            return PaymentCard(replace(_shown(payment), counted_cents=_counted(paid)))
        overlapping |= paid.first <= period.last_day and period.first_day <= paid.last
    return PaymentCard(None) if balance_cents and not overlapping else None


def _counted(paid: ReturnPaid) -> int | None:
    rounded = paid.difference_cents == paid.rounding_cents
    return None if rounded else abs(paid.owed_cents)


def _shown(payment: BankTransaction | VatPayment) -> Payment:
    if isinstance(payment, BankTransaction):
        return Payment(payment.booked_on, -payment.amount_cents, from_bank=True)
    return Payment(payment.paid_on, payment.amount_cents, privately=payment.privately)


class VatPaymentForm(forms.Form):
    """`balance_cents`: what the return comes to; below zero, to get back.
    The user types an amount without a sign either way."""

    paid_on = forms.DateField(widget=HTML5DateInput())
    amount_cents = EuroCentsField(label=gettext_lazy("Bedrag"))
    privately = forms.BooleanField(required=False)

    def __init__(self, *args, period: Period, balance_cents: int, **kwargs):
        super().__init__(*args, **kwargs)
        self.period = period
        self.received = balance_cents < 0
        counted = abs(balance_cents)
        day, amount = self.fields["paid_on"], self.fields["amount_cents"]
        private = self.fields["privately"]
        day.label = _("Teruggekregen op") if self.received else _("Betaald op")
        day.initial = timezone.localdate()
        # A return is in whole euros; less than one stays as it is.
        amount.initial = counted if counted < 100 else counted // 100 * 100
        amount.help_text = (
            _("Wat je echt terugkreeg.") if self.received else _("Wat je echt overmaakte.")
        )
        amount.help_text += " " + _(
            "Huismus telde %(amount)s. Een verschil tot %(limit)s boekt Huismus als afronding."
        ) % {"amount": money(counted), "limit": money(MAX_ROUNDING_CENTS)}
        if Settings.load().only_private_account:
            # Only a private account (M59): always private, nothing to tick.
            del self.fields["privately"]
        elif self.received:
            private.label = _("Op je privérekening")
            private.help_text = _("Het bedrag telt dan als privé-opname.")
        else:
            private.label = _("Privé betaald")
            private.help_text = _("Van je eigen rekening. Het bedrag telt dan als privéstorting.")

    def clean_paid_on(self) -> date:
        day = self.cleaned_data["paid_on"]
        if day > timezone.localdate():
            raise forms.ValidationError(_("Kies een dag die al geweest is, of vandaag."))
        if day <= self.period.last_day:
            raise forms.ValidationError(_("Kies een dag na het einde van deze periode."))
        return day

    def clean_amount_cents(self) -> int:
        cents = self.cleaned_data["amount_cents"]
        if cents <= 0:
            raise forms.ValidationError(_("Vul een bedrag boven nul in."))
        return cents

    def save(self) -> bool:
        """False when this return got its payment meanwhile."""
        cents = self.cleaned_data["amount_cents"]
        try:
            with transaction.atomic():
                VatPayment.objects.create(
                    period=str(self.period),
                    first_day=self.period.first_day,
                    last_day=self.period.last_day,
                    paid_on=self.cleaned_data["paid_on"],
                    amount_cents=-cents if self.received else cents,
                    privately=self.cleaned_data.get("privately", True),
                )
        except IntegrityError:
            return False
        return True
