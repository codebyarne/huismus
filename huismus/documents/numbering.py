# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Gap-free document numbering (SPEC.md invariant 2).

The tricky part is concurrency on SQLite specifically: Django's sqlite3
backend does not support SELECT ... FOR UPDATE at all (it silently drops
it), so a Python-side read-increment-write would race under concurrent
issuance. Instead, the increment happens as a single database-side UPDATE
expression (last_value = last_value + 1), which SQLite serializes via its
normal write lock regardless of FOR UPDATE support — the second of two
concurrent writers blocks on that UPDATE (up to DATABASES.OPTIONS.timeout,
set in huismus/config/settings.py) rather than racing to read a stale value.

Numbers are gap-free per series (issue #74, hard rule 3): every device of
an administration numbers in a series of its own, and only that device
draws from it. The main device's series is "" and its numbers are as they
always were; a linked device puts its letter in front of the same format
("B-2026-0003"). Which series this installation draws from comes from
devices.identity, never from the caller: a function that takes `series`
uses this device's when it is None.
"""

import re

from django.db import connection, transaction
from django.db.models import F
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from huismus.contacts.numbering import ensure_customer_number
from huismus.core.text import Text
from huismus.devices.identity import this_series

from .models import Document, NumberSequence

# The main device's series: no letter in its numbers.
MAIN_SERIES = ""


def _series(series: str | None) -> str:
    return this_series() if series is None else series


def series_template(template: str, series: str) -> str:
    """The number format of a series: the letter and a dash in front, for
    invoices and quotes alike. Nothing in front for the main device."""
    return f"{series}-{template}" if series else template


def ensure_sequence_row(kind: str, year: int | None, *, series: str) -> None:
    # Not NumberSequence.objects.get_or_create(): its SELECT-then-INSERT
    # runs inside its own nested savepoint, which under concurrent first-
    # ever-allocation for a (kind, year) raises SQLite's "database table is
    # locked" (SQLITE_LOCKED) — unlike "database is locked" (SQLITE_BUSY),
    # that error is not retried via DATABASES.OPTIONS.timeout at all.
    # INSERT OR IGNORE is a single atomic statement with no such race.
    # Shared by allocate_number() and the Moneybird import's numbering
    # continuation (huismus/imports/commit.py) — both write this table and both
    # need the same protection, found the hard way once already.
    table = NumberSequence._meta.db_table
    now = timezone.now()
    with connection.cursor() as cursor:
        cursor.execute(
            f"INSERT OR IGNORE INTO {table} "  # noqa: S608 — table name from Django's own metadata, not input
            "(series, kind, year, last_value, created_at, updated_at) "
            "VALUES (%s, %s, %s, 0, %s, %s)",
            [series, kind, year, now, now],
        )


def allocate_number(kind: str, year: int | None, *, series: str | None = None) -> int:
    """Must be called inside the same transaction that issues the document.
    Draws from this device's series unless `series` says which."""
    if not transaction.get_connection().in_atomic_block:
        # A plain exception, not an assert: this is a programmer error in
        # a caller (missing transaction.atomic()), not a condition that
        # should ever depend on -O/PYTHONOPTIMIZE being off to be caught —
        # asserts are stripped entirely under those, silently reopening
        # the exact race this function exists to close.
        raise RuntimeError("allocate_number() must be called inside transaction.atomic()")

    series = _series(series)
    ensure_sequence_row(kind, year, series=series)
    row = NumberSequence.objects.filter(series=series, kind=kind, year=year)
    row.update(last_value=F("last_value") + 1)
    return row.values_list("last_value", flat=True).get()


def holds_last_number(
    kind: str, *, template: str, year: int | None, customer: str, number: str
) -> bool:
    """Whether `number` is the last one this device's sequence gave, and
    this device may still give numbers. Reads only, for the page."""
    try:
        check_may_issue()
    except NumberingError:
        return False
    last = next_sequence_number(kind, year=year) - 1
    return (
        last > 0
        and not _gave_a_later_year(kind, year)
        and number == _formatted(template, year=year, seq=last, customer=customer)
    )


def release_last_number(
    kind: str, *, template: str, year: int | None, customer: str, number: str
) -> None:
    """Take back the last number of this device's sequence: the next
    document gets it again. The inverse of allocate_number(), inside the
    transaction that deletes the document (documents.deleting). Raises
    NumberingError when `number` isn't the last one; the caller's rollback
    then undoes the UPDATE, which comes first because it takes SQLite's
    write lock."""
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("release_last_number() must be called inside transaction.atomic()")
    check_may_issue()
    row = NumberSequence.objects.filter(series=this_series(), kind=kind, year=year)
    released = row.filter(last_value__gt=0).update(last_value=F("last_value") - 1)
    last = row.values_list("last_value", flat=True).get() + 1 if released else 0
    if (
        not released
        or _gave_a_later_year(kind, year)
        or number != _formatted(template, year=year, seq=last, customer=customer)
    ):
        raise NumberingError(_("Dit is niet het laatste nummer."))


def _gave_a_later_year(kind: str, year: int | None) -> bool:
    """With a yearly reset the last number of 2026 is no longer the last
    one once 2027 has a number."""
    return (
        year is not None
        and NumberSequence.objects.filter(
            series=this_series(), kind=kind, year__gt=year, last_value__gt=0
        ).exists()
    )


def _formatted(template: str, *, year: int | None, seq: int, customer: str) -> str:
    return format_number(
        series_template(template, this_series()), year=year, seq=seq, customer=customer
    )


# Where the customer number goes when it isn't known yet: the settings
# page shows the next number without a document or contact to take it from.
CUSTOMER_PLACEHOLDER = gettext_lazy("[klantnummer]")


def format_number(
    template: str, *, year: int | None, seq: int, customer: Text = CUSTOMER_PLACEHOLDER
) -> str:
    """{year}, {seq} and {customer}: the contact's customer number, for
    Moneybird's own default numbering ("580097" is customer 58 with
    sequence number 97; the sequence runs across all customers)."""
    return template.format(year=year, seq=seq, customer=customer)


def uses_customer_number(template: str) -> bool:
    return "{customer" in template


def number_for(kind: str, template: str, *, year: int | None, contact) -> str:
    """Allocate and format the number of a document being issued or sent.
    Inside the caller's transaction, like allocate_number(): raising here
    rolls the allocation back with everything else, so a refused document
    leaves no gap (invariant 3)."""
    check_may_issue()
    # A contact without a customer number gets the next one here, inside the
    # caller's transaction: if this document is refused, the contact is not
    # left with a number it never used.
    customer = ensure_customer_number(contact) if uses_customer_number(template) else ""
    series = this_series()
    number = format_number(
        series_template(template, series),
        year=year,
        seq=allocate_number(kind, year, series=series),
        customer=customer,
    )
    # Numbers are unique per series. With {customer} two could coincide
    # (customer 1 at sequence 10012 and customer 11 at 0012 are both
    # "110012"), and an imported document may already hold a number.
    kinds = ["quote"] if kind == "quote" else ["invoice", "credit_note"]
    if Document.objects.filter(kind__in=kinds, number=number).exists():
        raise NumberingError(
            _("Nummer %(number)s bestaat al. Pas het nummerformaat aan in Instellingen.")
            % {"number": number}
        )
    return number


class NumberingError(Exception):
    pass


def check_may_issue() -> None:
    """Whether this installation may give a number now (issue #74). Not a
    main device whose administration moved to another device (design H13):
    the other one numbers in the same series now (invariant 2). Not a
    viewer in step 4 either: it adds nothing yet, also not through a
    command or the AI connection, which pass no viewer's middleware."""
    from huismus.devices import identity
    from huismus.devices.state import DeviceStateError
    from huismus.devices.sync import stopped, viewer_may_issue

    if identity.has_begun():
        # A phone without a main device has no letter, so no series of its
        # own yet (issue #74, step 6e; hard rule 3).
        raise NumberingError(_("Uitgeven kan zodra je computer je hoofdapparaat is."))
    if identity.is_viewer() and not viewer_may_issue():
        raise NumberingError(_("Uitgeven doe je op je hoofdapparaat."))
    try:
        moved = stopped()
    except DeviceStateError:
        raise NumberingError(
            _("Huismus kan niet lezen welk apparaat dit is. Uitgeven kan nu niet.")
        ) from None
    if moved:
        raise NumberingError(
            _(
                "Je administratie staat nu op een ander apparaat."
                " Geef daar uit; hier geeft Huismus niets meer uit."
            )
        )


def peek_next_number(
    kind: str,
    template: str,
    *,
    year: int | None,
    customer: Text = CUSTOMER_PLACEHOLDER,
    series: str | None = None,
) -> str | None:
    """The number the next issued document of this kind would get, for
    display only (the settings page's "Volgende: ..."). Reads the sequence,
    never creates or changes it — allocate_number() is still the only way
    to get a number (invariant 2). None if the template can't be filled in,
    also for {year} without a year, which format_number() would fill in
    as "None".
    """
    if year is None and "{year" in template:
        return None
    series = _series(series)
    seq = next_sequence_number(kind, year=year, series=series)
    try:
        return format_number(
            series_template(template, series), year=year, seq=seq, customer=customer
        )
    except (KeyError, IndexError, ValueError):
        return None


def next_numbers_if_issued_today(settings) -> dict[str, str | None]:
    """The settings page's "Volgende als je vandaag uitgeeft: ...", per kind
    ("invoice", "quote"). issue() takes the year of the document's issue
    date; this assumes today. Without a yearly reset the sequence has no
    year (Settings.number_reset_yearly)."""
    year = year_if_issued_today(settings.number_reset_yearly)
    return {
        "invoice": peek_next_number("invoice", settings.invoice_number_format, year=year),
        "quote": peek_next_number("quote", settings.quote_number_format, year=year),
    }


# Which document kinds take their numbers from a sequence: credit notes
# share the invoice sequence (models.SEQUENCE_KIND_CHOICES).
_SEQUENCE_DOCUMENT_KINDS = {"invoice": ["invoice", "credit_note"], "quote": ["quote"]}


def next_sequence_number(kind: str, *, year: int | None, series: str | None = None) -> int:
    """The {seq} the next document of this sequence gets. Reads only."""
    last_value = (
        NumberSequence.objects.filter(series=_series(series), kind=kind, year=year)
        .values_list("last_value", flat=True)
        .first()
    )
    return (last_value or 0) + 1


def next_sequence_number_is_fixed(kind: str) -> bool:
    """True once Huismus itself gave a document of this kind a number, in
    any year. From then on numbers only move by issuing: setting the next
    one by hand could leave a gap after a number Huismus gave, also in a
    new year's sequence (invariant 3). Imported documents don't count:
    their numbers come from the package the user left, which is what the
    user continues by hand. A reopened document ("Toch bewerken") keeps its
    number, so it still counts."""
    return Document.objects.filter(
        # source is empty for a document made in Huismus, set for an imported one.
        kind__in=_SEQUENCE_DOCUMENT_KINDS[kind],
        number__isnull=False,
        source="",
    ).exists()


def lowest_next_sequence_number(
    kind: str, template: str, *, year: int | None, series: str | None = None
) -> int:
    """Just above the highest {seq} already in this sequence: the numbers
    that fit the format, of this year when it resets yearly. Below that the
    sequence would reach a number that exists. In this device's series
    unless `series` says which: another series' numbers don't fit, they
    have another letter in front."""
    template = series_template(template, _series(series))
    highest = 0
    documents = Document.objects.filter(
        kind__in=_SEQUENCE_DOCUMENT_KINDS[kind], number__isnull=False
    ).select_related("contact")
    for document in documents:
        if year is not None and (document.issue_date is None or document.issue_date.year != year):
            continue
        customer = (document.contact.customer_number if document.contact else "") or ""
        seq = parse_number(template, document.number, year=year, customer=customer)
        if seq is not None:
            highest = max(highest, seq)
    return highest + 1


def check_next_sequence_number(
    kind: str, template: str, *, year: int | None, value: int, series: str | None = None
) -> None:
    """Raise NumberingError if the next {seq} can't be set to `value`
    without a gap or a number twice (invariant 3): not once Huismus issued
    a document of this kind, not onto or below a number that already
    exists. Up and down are both fine before that: nothing was issued from
    the sequence yet, so nothing is skipped. Changes nothing; the settings
    form shows its errors with it, set_next_sequence_number() checks
    again under the write lock. In this device's series unless `series`
    says which."""
    series = _series(series)
    if value < 1:
        raise NumberingError(_("Het volgnummer is minstens 1."))
    if next_sequence_number_is_fixed(kind):
        raise NumberingError(
            _("Je hebt in Huismus al een nummer uitgegeven. Het nummer loopt nu vanzelf door.")
        )
    lowest = lowest_next_sequence_number(kind, template, year=year, series=series)
    if value < lowest:
        raise NumberingError(
            _("Kies %(lowest)s of hoger. Een lager nummer bestaat al.") % {"lowest": lowest}
        )
    if not uses_customer_number(template):
        # An existing number that doesn't fit the format (an import) can
        # still be hit exactly. With {customer} the number isn't known
        # until the customer is; number_for() refuses it then.
        number = format_number(series_template(template, series), year=year, seq=value)
        if Document.objects.filter(kind__in=_SEQUENCE_DOCUMENT_KINDS[kind], number=number).exists():
            raise NumberingError(
                _("Nummer %(number)s bestaat al. Kies een hoger volgnummer.") % {"number": number}
            )


def set_next_sequence_number(
    kind: str, template: str, *, year: int | None, value: int, series: str | None = None
) -> None:
    """Set the {seq} of the next document of this sequence by hand (SPEC.md
    section 7, "the user sets the next number manually"; issue #141), for
    someone continuing the numbers of another package. Raises
    NumberingError where check_next_sequence_number() does. Only the
    sequence row changes; a number is still given only by
    allocate_number(), when issuing. In this device's series unless
    `series` says which."""
    series = _series(series)
    if value == next_sequence_number(kind, year=year, series=series):
        return
    with transaction.atomic():
        # A write first, as in allocate_number(): from here SQLite holds the
        # write lock, so no document can be issued between the check and
        # the update. Reading first and writing after could instead
        # deadlock with a concurrent issue().
        ensure_sequence_row(kind, year, series=series)
        check_next_sequence_number(kind, template, year=year, value=value, series=series)
        NumberSequence.objects.filter(series=series, kind=kind, year=year).update(
            last_value=value - 1
        )


def year_if_issued_today(reset_yearly: bool) -> int | None:
    """The year of the sequence a document issued today takes; without a
    yearly reset the sequence has no year (Settings.number_reset_yearly)."""
    return timezone.localdate().year if reset_yearly else None


_SEQ_PLACEHOLDER = re.compile(r"\{seq(:[^}]*)?\}")


def parse_number(template: str, number: str, *, year: int | None, customer: str = "") -> int | None:
    """The inverse of format_number() for a known `year` — used by the
    Moneybird import to continue numbering after imported numbers
    (SPEC.md section 7: "the sequence continues after the highest
    imported number"). Returns None if `number` doesn't fit the
    template's shape at all; SPEC.md's fallback for that case is "the
    user sets the next number manually," not a guess.
    """
    match = _SEQ_PLACEHOLDER.search(template)
    if not match:
        return None
    prefix = re.escape(template[: match.start()].format(year=year, customer=customer))
    suffix = re.escape(template[match.end() :].format(year=year, customer=customer))
    parsed = re.match(f"^{prefix}(\\d+){suffix}$", number)
    return int(parsed.group(1)) if parsed else None
