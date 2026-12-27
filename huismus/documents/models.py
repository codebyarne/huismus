# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
from datetime import date
from typing import Literal

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import OuterRef, Q, Subquery, Sum
from django.db.models.functions import Coalesce, Lower
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from huismus.core.models import TimestampedModel
from huismus.core.templatetags.money import euros
from huismus.core.text import Text
from huismus.core.validators import validate_payment_link

# Credit notes share the invoice sequence/format (see huismus-intern/STATUS.md M3 plan):
# Settings (M1) has invoice_number_format and quote_number_format only, no
# separate credit-note format, and a credit note is financially in the
# invoice family, not the quote one.
SEQUENCE_KIND_CHOICES = [
    ("quote", _("offerte")),
    ("invoice", _("factuur")),
]


class NumberSequence(TimestampedModel):
    """SPEC.md section 4. Allocated only via documents.numbering.allocate_number.
    One row per series, kind and year: the series is "" for the main device
    and a linked device's letter otherwise (issue #74, devices.models)."""

    series = models.CharField(_("reeks"), max_length=1, blank=True, default="")
    kind = models.CharField(_("soort"), max_length=20, choices=SEQUENCE_KIND_CHOICES)
    year = models.PositiveSmallIntegerField(_("jaar"), null=True, blank=True)
    last_value = models.PositiveIntegerField(_("laatste waarde"), default=0)

    class Meta:
        verbose_name = _("nummerreeks")
        verbose_name_plural = _("nummerreeksen")
        constraints = [
            # Two constraints, not one on (kind, year): SQL treats every
            # NULL as distinct from every other NULL, so a plain unique
            # constraint on (kind, year) would let concurrent requests
            # create multiple rows for the same kind when year IS NULL
            # (no yearly reset) — exactly the case documents.numbering
            # relies on being unique to serialize allocation correctly.
            # Per series (issue #74): each device has its own rows.
            models.UniqueConstraint(
                fields=["series", "kind", "year"],
                condition=Q(year__isnull=False),
                name="documents_unique_series_sequence_with_year",
            ),
            models.UniqueConstraint(
                fields=["series", "kind"],
                condition=Q(year__isnull=True),
                name="documents_unique_series_sequence_without_year",
            ),
        ]

    def __str__(self):
        return f"{self.series} {self.kind} {self.year or ''}".strip()


class ImmutableDocumentError(Exception):
    """Raised by Document/DocumentLine.save()/delete() (SPEC.md invariant 1)."""


class Kind(models.TextChoices):
    """What a Document is. A member is a str with the stored value, so
    Kind.INVOICE == "invoice"; code still comparing with the plain string
    moves to these names file by file."""

    QUOTE = "quote", _("offerte")
    INVOICE = "invoice", _("factuur")
    CREDIT_NOTE = "credit_note", _("creditnota")


class Status(models.TextChoices):
    """Where a Document stands. Quotes and issuable documents use disjoint
    sets of these (ALLOWED_STATUSES_BY_KIND)."""

    DRAFT = "draft", _("concept")
    SENT = "sent", _("verzonden")
    ACCEPTED = "accepted", _("geaccepteerd")
    DECLINED = "declined", _("afgewezen")
    EXPIRED = "expired", _("verlopen")
    ISSUED = "issued", _("uitgegeven")


DOCUMENT_KIND_CHOICES = Kind.choices
STATUS_CHOICES = Status.choices

# The same vocabularies as types, for code that carries a kind or status
# without a Document (the imports' dataclasses).
DocumentKind = Literal["quote", "invoice", "credit_note"]
QuoteStatus = Literal["draft", "sent", "accepted", "declined", "expired"]
IssuableStatus = Literal["draft", "issued"]

# Quotes and issuable documents (invoice/credit_note) use disjoint status
# vocabularies (SPEC.md section 4); STATUS_CHOICES is their union for the
# one underlying CharField, validated per-kind in Document.clean().
ALLOWED_STATUSES_BY_KIND = {
    Kind.QUOTE: {Status.DRAFT, Status.SENT, Status.ACCEPTED, Status.DECLINED, Status.EXPIRED},
    Kind.INVOICE: {Status.DRAFT, Status.ISSUED},
    Kind.CREDIT_NOTE: {Status.DRAFT, Status.ISSUED},
}


class DocumentQuerySet(models.QuerySet):
    def with_payment_totals(self):
        """Annotate paid_cents (sum of payments) and credited_cents (sum of
        issued credit notes against this invoice). The one place both sums
        are made. Each is its own subquery: joining payments and credit
        notes in one query would count every payment once per credit note.
        """
        payments = (
            Payment.objects.filter(document=OuterRef("pk"))
            .values("document")
            .annotate(total=Sum("amount_cents"))
            .values("total")
        )
        credit_notes = (
            Document.objects.filter(
                kind=Kind.CREDIT_NOTE, status=Status.ISSUED, related_document=OuterRef("pk")
            )
            .values("related_document")
            .annotate(total=Sum("total_cents"))
            .values("total")
        )
        return self.annotate(
            paid_cents=Coalesce(Subquery(payments), 0),
            credited_cents=Coalesce(Subquery(credit_notes), 0),
        )


class Document(TimestampedModel):
    """A quote, invoice or credit note (SPEC.md section 4) — one table for
    all three kinds. Once status="issued" (invoices/credit notes) this row
    and its lines are immutable (invariant 1): blocked in save()/delete()
    below, and by SQLite triggers as defense in depth (see the
    0003_immutability_triggers and 0008_document_reopened_at migrations).
    Never call Document.objects.filter(...).update(...) on an issued row
    either — that bypasses save() entirely and only the trigger would catch
    it. The one exception is documents.reopening.reopen(), the user's
    explicit "Toch bewerken": it turns the document back into a draft that
    keeps its number, and the trigger lets exactly that change through.

    A draft invoice or credit note that has a number (reopened, or
    imported from Moneybird as scheduled) keeps it when issued and can't be
    deleted: deleting it would leave a gap (invariant 2).

    save()'s own check is not race-proof by itself: it reads the row's
    stored status with a plain, unlocked SELECT before writing, the same
    read-then-write shape numbering.py's allocate_number() avoids with a
    database-side UPDATE. Two concurrent requests — one issuing this
    document, another saving an unrelated edit to it — can both read
    status="draft" before either commits; the edit's own UPDATE would
    otherwise go through on that stale read once the issue commits first.
    The trigger is what actually stops that UPDATE (its WHEN clause reads
    OLD.status at UPDATE time, not at SELECT time), which is why both
    layers exist rather than the model check alone.
    """

    kind = models.CharField(_("soort"), max_length=20, choices=DOCUMENT_KIND_CHOICES)
    status = models.CharField(
        _("status"), max_length=20, choices=STATUS_CHOICES, default=Status.DRAFT
    )

    number = models.CharField(_("nummer"), max_length=50, blank=True)
    issue_date = models.DateField(_("uitgiftedatum"), null=True, blank=True)
    due_date = models.DateField(_("vervaldatum"), null=True, blank=True)
    delivery_date = models.DateField(_("leverdatum"), null=True, blank=True)
    # Quotes only (M4) — not in SPEC.md section 4's field list, added for
    # the "expiry date" feature section 6 asks for. Kept separate from
    # due_date, which means something invoice-specific (payment due)
    # everywhere else in this codebase.
    expiry_date = models.DateField(_("geldig tot"), null=True, blank=True)
    # A quote's answer: the day it was accepted or declined (documents.
    # quoting, or Moneybird's "geaccepteerd op" / "afgewezen op").
    accepted_on = models.DateField(_("geaccepteerd op"), null=True, blank=True)
    declined_on = models.DateField(_("afgewezen op"), null=True, blank=True)

    contact = models.ForeignKey(
        "contacts.Contact",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="documents",
        verbose_name=_("contact"),
    )
    # The "T.a.v." line under the customer's name: the contact's own
    # (Contact.attention) or one of its contact persons, chosen in the
    # editor. A name, not a reference: it is part of the document, and
    # locked with it once issued.
    attention = models.CharField(_("t.a.v."), max_length=200, blank=True)
    # "Kenmerk": the customer's own reference, under the title on the PDF
    # (Moneybird's "referentie").
    reference = models.CharField(_("kenmerk"), max_length=100, blank=True)
    # The payment link for this invoice only (#375), say a payment request
    # with the amount in it; it wins over the one in the settings
    # (documents.payment_link). Locked with the invoice once issued.
    payment_link = models.CharField(
        _("betaallink"), max_length=500, blank=True, validators=[validate_payment_link]
    )
    # Snapshots (invariant 4): copied at issue time, never a live
    # reference — see documents.issuing.
    contact_snapshot = models.JSONField(_("contact-snapshot"), null=True, blank=True)
    business_snapshot = models.JSONField(_("bedrijfs-snapshot"), null=True, blank=True)
    kor_text_snapshot = models.TextField(_("KOR-tekst-snapshot"), blank=True)
    # The reverse charge text from Settings, when a line is "verlegd" (M18).
    reverse_charge_text_snapshot = models.TextField(_("tekst-snapshot btw verlegd"), blank=True)
    # The text for exempt work under a document with a "vrijgesteld" line
    # (#282, SPEC.md M52), like the reverse charge text above. Not in
    # kor_text_snapshot: that one says the whole document is without VAT.
    exempt_text_snapshot = models.TextField(_("tekst-snapshot vrijgesteld"), blank=True)

    language = models.CharField(
        _("taal"), max_length=2, choices=[("nl", "Nederlands"), ("en", "English")], default="nl"
    )
    currency = models.CharField(_("valuta"), max_length=3, default="EUR")

    intro_text = models.TextField(_("introductietekst"), blank=True)
    footer_text = models.TextField(_("voettekst"), blank=True)
    notes = models.TextField(_("notities"), blank=True)

    # The prices of the lines include VAT (#362): the total is then the
    # sum of the lines as typed, and compute_totals() takes the VAT out
    # per rate group. Part of the document, locked with it once issued.
    prices_include_vat = models.BooleanField(_("prijzen inclusief btw"), default=False)

    # Computed by documents.totals.compute_totals() and stored only at
    # issue time (invariant 3) — 0 while still a draft.
    subtotal_cents = models.BigIntegerField(_("subtotaal (cent)"), default=0)
    tax_cents = models.BigIntegerField(_("btw (cent)"), default=0)
    total_cents = models.BigIntegerField(_("totaal (cent)"), default=0)

    related_document = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="related_documents",
        verbose_name=_("gerelateerd document"),
    )

    # When the user last chose "Toch bewerken" on this issued document
    # (documents.reopening): it went back to draft with its number kept.
    # Stays set after it is issued again, so the page can say it was edited
    # after issue. Null for a document that was never reopened.
    reopened_at = models.DateTimeField(_("heropend op"), null=True, blank=True)
    # While reopened: the document as it was issued, so "Annuleren" can put
    # it back exactly (documents.reopening.undo_reopen). Cleared when it is
    # issued again; null otherwise.
    before_reopening = models.JSONField(_("vóór heropenen"), null=True, blank=True)

    # Set only for documents that came in through an import (SPEC.md
    # section 7); blank for anything created by hand in this UI.
    source = models.CharField(_("bron"), max_length=50, blank=True)
    external_id = models.CharField(_("extern ID"), max_length=100, blank=True)
    # The id of the item it came from on a viewer (issue #74, step 5c), or
    # of a draft made there: as Expense.onderweg_id. Empty for everything
    # else. Unique by a constraint, not unique=True: SQLite can only add a
    # plain column, and rebuilding this table would drop its triggers.
    onderweg_id = models.UUIDField(_("id van onderweg"), null=True, blank=True, editable=False)

    objects = DocumentQuerySet.as_manager()

    class Meta:
        verbose_name = _("document")
        verbose_name_plural = _("documenten")
        ordering = ["-created_at"]
        constraints = [
            # Same pattern as Contact's own constraint (SPEC.md section 4:
            # "Unique on (source, external_id) when set") — a DB-level
            # backstop for huismus/imports/commit.py's application-level .exists()
            # idempotency check, the way Contact already has one for its
            # own import path.
            models.UniqueConstraint(
                fields=["source", "external_id"],
                condition=~Q(source="") & ~Q(external_id=""),
                name="documents_unique_source_external_id",
            ),
            models.UniqueConstraint(
                fields=["onderweg_id"],
                condition=Q(onderweg_id__isnull=False),
                name="documents_unique_onderweg_id",
            ),
        ]

    def __str__(self):
        return self.number or f"{self.get_kind_display()} (concept)"

    def _paid_and_credited_cents(self) -> tuple[int, int]:
        """(paid, credited) as with_payment_totals() computes them: from this
        instance if it was loaded through it, otherwise in one query."""
        if hasattr(self, "paid_cents") and hasattr(self, "credited_cents"):
            return self.paid_cents, self.credited_cents
        loaded = Document.objects.with_payment_totals().get(pk=self.pk)
        return loaded.paid_cents, loaded.credited_cents

    @property
    def payment_state(self) -> str | None:
        """unpaid/partial/paid/credited, derived — never stored (SPEC.md
        section 4).

        An invoice is settled by payments and by issued credit notes against
        it (decided for M8). "credited" when the credit notes alone cover
        the total; settled by a mix that includes payments is "paid".

        Only meaningful for an issued invoice; None otherwise (a draft has
        no total yet to compare against, and a credit note represents money
        owed back, not a balance to be paid off)."""
        if self.kind != Kind.INVOICE or self.status != Status.ISSUED:
            return None
        paid_cents, credited_cents = self._paid_and_credited_cents()
        settled_cents = paid_cents + credited_cents
        if settled_cents <= 0:
            return "unpaid"
        if credited_cents >= self.total_cents:
            return "credited"
        if settled_cents >= self.total_cents:
            return "paid"
        return "partial"

    @property
    def outstanding_cents(self) -> int | None:
        """What the customer still owes: invoice total minus issued credit
        notes minus payments. None for anything but an issued invoice."""
        if self.kind != Kind.INVOICE or self.status != Status.ISSUED:
            return None
        paid_cents, credited_cents = self._paid_and_credited_cents()
        return self.total_cents - credited_cents - paid_cents

    @property
    def customer_birth_date(self) -> date | None:
        """The customer's date of birth as kept with the document (SPEC.md
        M54), or None. A snapshot can come from another device, so a value
        that is no date shows nothing."""
        try:
            return date.fromisoformat((self.contact_snapshot or {}).get("birth_date", ""))
        except (TypeError, ValueError):
            return None

    @property
    def overpaid_cents(self) -> int:
        """How much more than the invoice was paid (a bank statement can book
        that, #77), else 0: the screens say "Te veel betaald" with this
        instead of a negative open amount."""
        outstanding = self.outstanding_cents
        return -outstanding if outstanding is not None and outstanding < 0 else 0

    @property
    def shown_status(self) -> str:
        """The status as every screen, the export and the assistant show it.
        A sent quote reads as expired from the day after its expiry date,
        while the stored status stays "sent" until the user records an
        answer or marks it (SPEC.md M8): Huismus changes nothing by itself,
        and a late yes can still be recorded. Today is the server's date,
        as for is_overdue."""
        past = self.expiry_date is not None and self.expiry_date < timezone.localdate()
        return Status.EXPIRED if self.status == Status.SENT and past else self.status

    def get_shown_status_display(self) -> Text:
        return dict(STATUS_CHOICES)[self.shown_status]

    @property
    def is_overdue(self) -> bool:
        """An issued invoice whose due date has passed and that isn't fully
        paid yet. Derived like payment_state, never stored (SPEC.md M8)."""
        return (
            self.payment_state in ("unpaid", "partial")
            and self.due_date is not None
            and self.due_date < timezone.localdate()
        )

    @property
    def days_overdue(self) -> int | None:
        """How many days past its due date an overdue issued invoice is
        ("12 dagen te laat"), or None when it isn't one: no reminder (#114)
        for anything else."""
        if self.kind != Kind.INVOICE or self.status != Status.ISSUED or not self.is_overdue:
            return None
        if self.due_date is None:  # is_overdue already says there is one
            return None
        return (timezone.localdate() - self.due_date).days

    def clean(self):
        super().clean()
        if self.status not in ALLOWED_STATUSES_BY_KIND[self.kind]:
            raise ValidationError(
                {"status": _("Deze status is niet geldig voor dit soort document.")}
            )

    def _stored(self, *fields):
        if not self.pk:
            return None
        return Document.objects.filter(pk=self.pk).values_list(*fields).first()

    def _current_db_status(self):
        stored = self._stored("status")
        return stored[0] if stored else None

    def primary_original_pdf(self):
        """The imported original PDF when it is still the document itself
        (SPEC.md section 7: the legal record), else None. After "Toch
        bewerken" the original no longer matches, and the PDF from the
        snapshots takes its place. The detail page and mailing both ask
        this, so the download and the mail are always the same file."""
        if self.reopened_at is not None:
            return None
        return self.attachments.filter(kind="original_pdf").first()

    @property
    def letterhead_is_gone(self) -> bool:
        """See business.letterhead.is_gone; here for the templates."""
        from huismus.business.letterhead import is_gone

        return is_gone(self)

    @property
    def is_deletable(self):
        """A draft that never took a number: deleting it leaves no gap."""
        return self.status == Status.DRAFT and not (self.kind != Kind.QUOTE and self.number)

    def save(self, *args, **kwargs):
        if self._current_db_status() == Status.ISSUED:
            raise ImmutableDocumentError(str(_("Uitgegeven documenten zijn onveranderlijk.")))
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        stored = self._stored("status", "number")
        if stored and stored[0] == Status.ISSUED:
            raise ImmutableDocumentError(str(_("Uitgegeven documenten zijn onveranderlijk.")))
        if stored and stored[1] and self.kind != Kind.QUOTE:
            raise ImmutableDocumentError(
                str(_("Een document met een nummer kan niet worden verwijderd."))
            )
        super().delete(*args, **kwargs)


class DocumentLine(TimestampedModel):
    """SPEC.md section 4. Immutable once its Document is issued — see
    Document's docstring; the same two-layer enforcement applies here."""

    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="lines")
    position = models.PositiveIntegerField(_("positie"), default=0)
    description = models.TextField(_("omschrijving"))
    # Empty = a fixed price: the line total is the unit price (quantity 1),
    # and the PDF shows no quantity. See documents.totals.
    quantity = models.DecimalField(
        _("aantal"), max_digits=10, decimal_places=3, null=True, blank=True
    )
    unit = models.CharField(_("eenheid"), max_length=20, blank=True)
    unit_price_cents = models.BigIntegerField(_("prijs per eenheid (cent)"))
    tax_rate_bp = models.PositiveIntegerField(_("btw-tarief (basispunten)"), default=0)
    # "Btw verlegd" (SPEC.md M18): the customer accounts for the VAT, so the
    # line has 0% (tax_rate_bp stays 0) and the PDF says "verlegd".
    reverse_charge = models.BooleanField(_("btw verlegd"), default=False)
    # "Vrijgesteld" (#282, SPEC.md M52): exempt work, at 0% like "verlegd";
    # the PDF says "vrijgesteld" and the text for exempt work goes under it.
    vat_exempt = models.BooleanField(_("vrijgesteld van btw"), default=False)
    # Computed by documents.totals.line_total_cents() and stored — never
    # entered directly, never recomputed by a different code path.
    line_total_cents = models.BigIntegerField(_("regeltotaal (cent)"), default=0)
    # What the work was for (#550, SPEC.md M53): the projects of the
    # expenses (#234), so the year overview shows revenue, costs and result
    # per project. Not on the PDF or the e-invoice. A project in use can't be
    # deleted; one that is done is archived.
    project = models.ForeignKey(
        "expenses.Project",
        verbose_name=_("project"),
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="document_lines",
    )

    class Meta:
        verbose_name = _("documentregel")
        verbose_name_plural = _("documentregels")
        ordering = ["document", "position"]

    def __str__(self):
        return self.description[:50]

    @property
    def project_name(self) -> str:
        """The name of its project, or "" without one: how the export, a
        linked device and the AI connection name it (#550)."""
        return self.project.name if self.project else ""

    def _document_is_issued(self):
        return Document.objects.filter(pk=self.document_id, status=Status.ISSUED).exists()

    def save(self, *args, **kwargs):
        if self._document_is_issued():
            raise ImmutableDocumentError(
                str(_("Regels van een uitgegeven document zijn onveranderlijk."))
            )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        if self._document_is_issued():
            raise ImmutableDocumentError(
                str(_("Regels van een uitgegeven document zijn onveranderlijk."))
            )
        super().delete(*args, **kwargs)


class DocumentVatRow(TimestampedModel):
    """The revenue and VAT of one rate on an issued invoice or credit note,
    reverse charge apart, as on its PDF (decided by the owner on
    2026-11-06, huismus-intern/besluiten.md, "Btw vastleggen: factuur per
    tarief"). Written once, when the document is issued
    (documents.vat_snapshot), from the one totals function; the VAT return
    reads these. Immutable once its Document is issued, like its lines:
    here and by SQLite triggers (migration 0016)."""

    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="vat_rows")
    rate_bp = models.PositiveIntegerField(_("btw-tarief (basispunten)"))
    reverse_charge = models.BooleanField(_("btw verlegd"), default=False)
    # Exempt revenue (#282): in no box of the VAT return.
    vat_exempt = models.BooleanField(_("vrijgesteld van btw"), default=False)
    # Without VAT. Positive on a credit note too, like its totals: what
    # reads them counts a credit note negative by its kind.
    revenue_cents = models.BigIntegerField(_("omzet (cent)"))
    tax_cents = models.BigIntegerField(_("btw (cent)"))

    class Meta:
        verbose_name = _("btw per tarief")
        verbose_name_plural = _("btw per tarief")
        ordering = ["document", "rate_bp", "reverse_charge", "vat_exempt"]
        constraints = [
            models.UniqueConstraint(
                fields=["document", "rate_bp", "reverse_charge", "vat_exempt"],
                name="documents_vat_row_unique_kind",
            )
        ]

    def __str__(self):
        return f"{self.rate_bp} bp: € {euros(self.revenue_cents)} / € {euros(self.tax_cents)}"

    def _document_is_issued(self):
        return Document.objects.filter(pk=self.document_id, status=Status.ISSUED).exists()

    def save(self, *args, **kwargs):
        if self._document_is_issued():
            raise ImmutableDocumentError(
                str(_("De btw van een uitgegeven document is onveranderlijk."))
            )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        if self._document_is_issued():
            raise ImmutableDocumentError(
                str(_("De btw van een uitgegeven document is onveranderlijk."))
            )
        super().delete(*args, **kwargs)


class Payment(TimestampedModel):
    """SPEC.md section 4. Not immutable itself — recording a payment or
    fixing a typo'd amount doesn't touch the invoice or its lines, so none
    of invariant 1's reasoning applies here."""

    document = models.ForeignKey(
        Document, on_delete=models.CASCADE, related_name="payments", verbose_name=_("document")
    )
    paid_on = models.DateField(_("betaald op"))
    amount_cents = models.BigIntegerField(_("bedrag (cent)"))
    method = models.CharField(_("methode"), max_length=100, blank=True)
    # The customer paid into the owner's own account (#160): the ledger
    # books Privé-opnamen instead of the bank. Only the user's choice sets
    # it, never the free text in `method` an import brings (rule 6).
    received_privately = models.BooleanField(_("privé ontvangen"), default=False)
    note = models.TextField(_("notitie"), blank=True)

    class Meta:
        verbose_name = _("betaling")
        verbose_name_plural = _("betalingen")
        ordering = ["paid_on"]

    def __str__(self):
        return f"€ {euros(self.amount_cents)} ({self.paid_on})"

    def clean(self):
        super().clean()
        if self.document_id and self.document.status != Status.ISSUED:
            raise ValidationError(
                {"document": _("Alleen op uitgegeven facturen kan een betaling worden geboekt.")}
            )

    @property
    def counts_as_private(self) -> bool:
        """Received privately: chosen as such (#160, part 2), or booked from a
        line of a private account (part 3). The ledger reads the same."""
        if self.received_privately:
            return True
        # Here, not at the top: bank imports this module.
        from huismus.bank.private_accounts import is_private

        line = self.bank_line
        return line is not None and is_private(line.account_iban)

    @property
    def bank_line(self):
        """The bank statement line this payment was booked from or found
        for, or None (#77): the line's one payment, or one part of a
        transfer for several invoices (#255). Reverse relations of
        huismus.bank, read without importing it."""
        line = getattr(self, "bank_transaction", None)
        if line is not None:
            return line
        split = getattr(self, "bank_split", None)
        return split.line if split is not None else None


class EmailLog(TimestampedModel):
    """SPEC.md section 4 and M10: one row per attempt to mail a document,
    successful or not. Append-only: a record of what was sent, so it is
    never changed or removed. Mailing itself never touches the document."""

    document = models.ForeignKey(
        Document, on_delete=models.PROTECT, related_name="emails", verbose_name=_("document")
    )
    sent_at = models.DateTimeField(_("verstuurd op"), default=timezone.now)
    to = models.TextField(_("aan"))
    bcc = models.TextField(_("bcc"), blank=True)
    subject = models.CharField(_("onderwerp"), max_length=300)
    body = models.TextField(_("tekst"), blank=True)
    attachment_name = models.CharField(_("bijlage"), max_length=200)
    attachment_sha256 = models.CharField(_("sha256 van de bijlage"), max_length=64)
    succeeded = models.BooleanField(_("gelukt"))
    error = models.TextField(_("fout"), blank=True)
    # A payment reminder for an overdue invoice (#114), not the invoice
    # itself: the same PDF, another text, and its own line on the page.
    reminder = models.BooleanField(_("herinnering"), default=False)
    # The e-invoice (documents.ubl, #169) when it went along, empty when not.
    e_invoice_name = models.CharField(_("e-factuur"), max_length=200, blank=True, default="")
    e_invoice_sha256 = models.CharField(
        _("sha256 van de e-factuur"), max_length=64, blank=True, default=""
    )
    # The terms and conditions (business.terms, SPEC.md M55) that went along
    # with a quote, empty when none did.
    terms_name = models.CharField(_("algemene voorwaarden"), max_length=200, blank=True, default="")
    terms_sha256 = models.CharField(
        _("sha256 van de algemene voorwaarden"), max_length=64, blank=True, default=""
    )
    # Mailed on a viewer (issue #74, step 5c): the id of its item, as
    # Document.onderweg_id. Empty for a mail sent here.
    onderweg_id = models.UUIDField(_("id van onderweg"), null=True, blank=True, editable=False)

    class Meta:
        verbose_name = _("verstuurde e-mail")
        verbose_name_plural = _("verstuurde e-mails")
        ordering = ["sent_at", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["onderweg_id"],
                condition=Q(onderweg_id__isnull=False),
                name="documents_unique_emaillog_onderweg_id",
            ),
        ]

    def __str__(self):
        return f"{self.subject} → {self.to}"

    @property
    def plain_error(self):
        """A plain sentence for the error, above its technical text."""
        # Here, not at the top: business imports documents.
        from huismus.business import smtp

        return smtp.plain_error(self.error)

    @property
    def terms_gone(self) -> bool:
        """Not sent, because the terms' PDF was no longer in data/."""
        return self.error.startswith("TermsGoneError:")

    @property
    def terms_url(self) -> str:
        """Opens the terms that went along; "" when that PDF isn't here."""
        # Here, not at the top: business imports documents.
        from huismus.business.terms import Terms

        return Terms(self.terms_name, self.terms_sha256).url

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ImmutableDocumentError(str(_("Een verstuurde e-mail is onveranderlijk.")))
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ImmutableDocumentError(str(_("Een verstuurde e-mail is onveranderlijk.")))


FREQUENCY_CHOICES = [
    ("month", _("elke maand")),
    ("quarter", _("elk kwartaal")),
    ("year", _("elk jaar")),
]


class RecurringInvoice(TimestampedModel):
    """A recurring invoice (#82, SPEC.md M27): a series that makes a draft
    every period, a copy of the latest invoice in it (documents.recurring).
    It never issues anything; a number is still the user's click.

    Never deleted: stopping sets stopped_on, and its invoices keep pointing
    to it (RecurringInvoiceDocument)."""

    frequency = models.CharField(_("hoe vaak"), max_length=10, choices=FREQUENCY_CHOICES)
    # The day of the month the series runs on. next_date may be earlier in a
    # short month (the 31st becomes 28 February); the month after, it is
    # this day again.
    day = models.PositiveSmallIntegerField(_("dag"))
    next_date = models.DateField(_("volgende factuur op"))
    stopped_on = models.DateField(_("gestopt op"), null=True, blank=True)

    class Meta:
        verbose_name = _("periodieke factuur")
        verbose_name_plural = _("periodieke facturen")
        ordering = ["next_date", "pk"]

    def __str__(self):
        return f"{self.get_frequency_display()} ({self.pk})"


class RecurringInvoiceDocument(TimestampedModel):
    """Which invoices belong to a series: the one it started from and every
    draft it made, with the date that draft was planned for. Its own table,
    so an issued invoice can join a series without its row changing
    (invariant 1). A draft deleted by the user takes its link along; an
    issued invoice is never deleted. An invoice can be in a stopped series
    and later start a new one, so a document may have more than one link."""

    series = models.ForeignKey(
        RecurringInvoice,
        on_delete=models.PROTECT,
        related_name="links",
        verbose_name=_("periodieke factuur"),
    )
    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name="recurring_links",
        verbose_name=_("document"),
    )
    # The period this draft is for ("gepland op 1 oktober"); empty for the
    # invoice the series started from.
    planned_on = models.DateField(_("gepland op"), null=True, blank=True)

    class Meta:
        verbose_name = _("factuur in een periodieke reeks")
        verbose_name_plural = _("facturen in een periodieke reeks")
        constraints = [
            models.UniqueConstraint(
                fields=["series", "document"], name="documents_unique_recurring_link"
            )
        ]


class Article(TimestampedModel):
    """A line someone uses often (#167): picked in the editor, it becomes an
    ordinary line with these values. A line keeps no link to its article,
    so changing or deleting one never touches a document (invariant 1, 4).
    The price is without VAT, like every line (huismus-intern/besluiten.md,
    2026-11-28)."""

    description = models.TextField(_("omschrijving"))
    unit = models.CharField(_("eenheid"), max_length=20, blank=True)
    unit_price_cents = models.BigIntegerField(_("prijs per eenheid (cent)"))
    # 21% also for one made under the KOR, where the form has no VAT field:
    # the rate is back when the KOR stops (product-owner agent, 2026-11-28).
    # In a document the rate follows documents.articles.line_values.
    tax_rate_bp = models.PositiveIntegerField(_("btw-tarief (basispunten)"), default=2100)
    reverse_charge = models.BooleanField(_("btw verlegd"), default=False)
    # What a line made from it is for (#554, SPEC.md M53 part 3): only an
    # active project goes along (documents.articles.line_values). An article
    # is no record, so deleting the project clears it (product-owner agent,
    # 2026-12-21) instead of being refused as for a line.
    project = models.ForeignKey(
        "expenses.Project",
        verbose_name=_("project"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="articles",
    )

    class Meta:
        verbose_name = _("artikel")
        verbose_name_plural = _("artikelen")
        # Alphabetical, capitals or not (product-owner agent, 2026-11-28).
        ordering = [Lower("description"), "pk"]

    def __str__(self):
        return self.description[:50]
