# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The devices of one administration (issue #74): the main device and the
devices linked to it, each with a letter of its own. The letter is the
series its documents are numbered in (documents.numbering): the main device
is "A" and has no letter in its numbers, a linked device puts its letter in
front ("B-2026-0003").

A row stays once it exists, also after unlinking: its letter is in the
numbers it gave, and is never given out again (devices.letters)."""

from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from huismus.core.models import TimestampedModel

# The main device's letter. Never in a number: its series is "".
MAIN_LETTER = "A"
# Every letter a device can have, the main device's first.
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


class DeviceRowKept(Exception):
    """Raised by Device.delete(): a letter that was given out stays taken."""


class Device(TimestampedModel):
    letter = models.CharField(_("letter"), max_length=1, unique=True)
    name = models.CharField(_("naam"), max_length=100)
    linked_at = models.DateTimeField(_("gekoppeld op"), default=timezone.now)
    unlinked_at = models.DateTimeField(_("ontkoppeld op"), null=True, blank=True)

    class Meta:
        verbose_name = _("apparaat")
        verbose_name_plural = _("apparaten")
        ordering = ["letter"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(letter__in=list(LETTERS)),
                name="device_letter_is_one_capital",
            ),
        ]

    def __str__(self):
        return f"{self.letter} {self.name}"

    @property
    def is_main(self) -> bool:
        return self.letter == MAIN_LETTER

    @property
    def series(self) -> str:
        """What documents.numbering calls this device's series: "" for the
        main device, else its letter."""
        return "" if self.is_main else self.letter

    def delete(self, *args, **kwargs):
        # Only this method is guarded: a queryset's delete() or plain SQL
        # passes. No trigger for it: nothing in Huismus deletes devices, and
        # a letter that is gone would only be given out again, not change a
        # number that exists.
        raise DeviceRowKept(f"Device {self.letter} stays: its letter is never given out again.")


def _road_file_to(instance, filename):
    return f"onderweg/{instance.item_id}/{filename}"


class RoadItem(TimestampedModel):
    """Something a viewer added on the road (issue #74, step 5), as the main
    device took it in (devices.intake): taken over, or waiting with the
    reason (design O08). In the administration, so it goes to the viewers
    with the copy: that is how a viewer hears what became of its items
    (O04, O05). The row stays: its id is never taken in twice.

    A waiting item keeps what it needs to be taken over by hand
    ("Overnemen"): its data, and its receipt as a file of the
    administration. Once taken over, the file goes; the expense has its own."""

    TAKEN, WAITING = "taken", "waiting"
    STATES = [(TAKEN, _("overgenomen")), (WAITING, _("wacht"))]

    item_id = models.UUIDField(_("id"), unique=True)
    letter = models.CharField(_("letter"), max_length=1)
    seq = models.PositiveIntegerField(_("volgnummer"))
    kind = models.CharField(_("soort"), max_length=20)
    made_at = models.DateTimeField(_("gemaakt op"))
    state = models.CharField(_("stand"), max_length=10, choices=STATES)
    # Why it waits (devices.intake.REASONS), and the detail for its
    # sentence: a category's name, or the form's own message.
    reason = models.CharField(_("reden"), max_length=20, blank=True)
    detail = models.TextField(_("toelichting"), blank=True)
    # What the lists show (devices.items.summary): per kind, e.g. supplier,
    # date and amount_cents of an expense.
    summary = models.JSONField(_("samenvatting"), default=dict)
    # While waiting: the item's data without its file.
    data = models.JSONField(_("gegevens"), default=dict)
    file = models.FileField(_("bestand"), upload_to=_road_file_to, blank=True)
    taken_at = models.DateTimeField(_("overgenomen op"), null=True, blank=True)
    expense = models.ForeignKey(
        "expenses.Expense",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("uitgave"),
    )
    # What it became for the other kinds (step 5b): one of these, by kind.
    contact = models.ForeignKey(
        "contacts.Contact",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("klant"),
    )
    time_entry = models.ForeignKey(
        "hours.TimeEntry",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("uren"),
    )
    trip = models.ForeignKey(
        "mileage.Trip",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("rit"),
    )

    # A quote or invoice (step 5c), and a mail of one.
    document = models.ForeignKey(
        "documents.Document",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("document"),
    )
    email = models.ForeignKey(
        "documents.EmailLog",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("e-mail"),
    )

    class Meta:
        verbose_name = _("item van onderweg")
        verbose_name_plural = _("items van onderweg")
        ordering = ["letter", "seq"]

    def __str__(self):
        return f"{self.letter} {self.seq} {self.kind} {self.state}"
