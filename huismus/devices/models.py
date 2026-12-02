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
