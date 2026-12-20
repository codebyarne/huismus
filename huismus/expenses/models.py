# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from huismus.core.models import TimestampedModel
from huismus.core.templatetags.money import euros


class VatRate(models.TextChoices):
    """The VAT rate of an expense line (SPEC.md M21, part 2; product-owner
    agent 2026-11-06, huismus-intern/besluiten.md). Reverse charge three
    times, as the VAT return asks them apart. Empty on a line: entered under
    the KOR or before rates were kept; it never counts as input VAT."""

    HIGH = "21", "21%"
    LOW = "9", "9%"
    ZERO = "0", _("0% of geen btw")
    REVERSE_NL = "reverse_nl", _("Btw verlegd: Nederland")
    REVERSE_EU = "reverse_eu", _("Btw verlegd: ander EU-land")
    REVERSE_NON_EU = "reverse_non_eu", _("Btw verlegd: buiten de EU")


# The rates whose VAT is in what was paid, and so is input VAT without the
# KOR. Reverse charge isn't: the supplier charged none. A line with one of
# these rates and no VAT amount (a foreign-currency import has none) adds
# no input VAT: its costs stay gross.
INPUT_VAT_RATES = (VatRate.HIGH, VatRate.LOW, VatRate.ZERO)


class UsedFor(models.TextChoices):
    """Which work an expense line is for, when there is exempt work next to
    work with VAT (#282, SPEC.md M52; docs/belastingregels.md section 6,
    "Gedeeltelijk aftrekbaar"). Decides how much of its VAT is input VAT:
    huismus/expenses/deduction.py."""

    TAXED = "taxed", _("Werk met btw")
    EXEMPT = "exempt", _("Vrijgesteld werk")
    BOTH = "both", _("Allebei")


class ExpenseCategory(TimestampedModel):
    """SPEC.md section 4. No `archived` flag: `category` PROTECTs any
    ExpenseLine that references it, so a category actually in use simply
    can't be deleted — nothing to orphan."""

    name = models.CharField(_("naam"), max_length=100)
    sort_order = models.PositiveSmallIntegerField(_("sorteervolgorde"), default=0)
    # The code of its account in the ledger (issue #397), chosen from
    # huismus.ledger.rgs.COST_CODES. Empty: Huismus's suggestion for the
    # name (rgs.code_of), which follows the name when it changes.
    rgs_code = models.CharField(_("soort kosten"), max_length=20, blank=True)
    # The expense Huismus made this category for while reading its receipt
    # (expenses.reading): that expense says "Nieuwe categorie: …" until the
    # user has checked it. Empty for every category a person made.
    made_for = models.ForeignKey(
        "Expense",
        null=True,
        blank=True,
        editable=False,
        on_delete=models.SET_NULL,
        related_name="new_categories",
    )

    class Meta:
        verbose_name = _("uitgavecategorie")
        verbose_name_plural = _("uitgavecategorieën")
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name

    @classmethod
    def at_the_bottom(cls, name: str) -> "ExpenseCategory":
        """A new category with this name, last in the list."""
        last = cls.objects.aggregate(models.Max("sort_order"))["sort_order__max"]
        return cls.objects.create(name=name, sort_order=0 if last is None else last + 1)


class Project(TimestampedModel):
    """What an expense line's costs were for: a job, a client or a part of
    the business (#234, SPEC.md M53; "Projecten" as in Moneybird; owner's
    issue, product-owner agent 2026-12-20). Apart from the category, which
    says what kind of costs they are. Only reads: no amount, VAT or ledger
    account changes for it. A project in use can't be deleted (`project`
    PROTECTs its lines); one that is done is archived instead."""

    name = models.CharField(_("naam"), max_length=100, unique=True)
    sort_order = models.PositiveSmallIntegerField(_("sorteervolgorde"), default=0)
    # Archived: not offered for a new line any more; a line that has it
    # keeps it, and it stays in the filter, the year overview and the export.
    archived = models.BooleanField(_("gearchiveerd"), default=False)

    class Meta:
        verbose_name = _("project")
        verbose_name_plural = _("projecten")
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name

    @classmethod
    def next_sort_order(cls) -> int:
        """The place of a new project: last in the list."""
        last = cls.objects.aggregate(models.Max("sort_order"))["sort_order__max"]
        return 0 if last is None else last + 1

    @classmethod
    def at_the_bottom(cls, name: str) -> "Project":
        """A new project with this name, last in the list."""
        return cls.objects.create(name=name, sort_order=cls.next_sort_order())

    @classmethod
    def named(cls, name: str, *, archived_too: bool = True) -> "Project | None":
        """The project with this name, in any case, or None. What a caller
        does with a name it doesn't find is its own choice: the AI
        connection refuses it, a phone leaves the line without one, the
        import makes it."""
        if not name:
            return None
        projects = cls.objects.all() if archived_too else cls.objects.filter(archived=False)
        return projects.filter(name__iexact=name).first()


class Expense(TimestampedModel):
    """SPEC.md section 4. Not immutable the way an issued Document is —
    nothing in SPEC.md or CLAUDE.md's invariants asks for that here."""

    date = models.DateField(_("datum"))
    supplier = models.CharField(_("leverancier"), max_length=200, blank=True)
    description = models.TextField(_("omschrijving"), blank=True)
    # Gross amount actually paid (invariant 7), always stored as such and
    # never changed by anything that reads it. Under the KOR it is what the
    # year overview counts; without the KOR the year overview reads the
    # costs per line without their VAT (huismus/reports/year_overview.py,
    # SPEC.md M21). The sum of the lines (ExpenseLine), stored here by
    # huismus/expenses/lines.py, the one place that writes it.
    amount_cents = models.BigIntegerField(_("bedrag (cent)"))
    # The VAT as on the receipt: under the KOR for information only;
    # without it the input VAT of the lines that have a rate (SPEC.md M21).
    # Never subtracted from what is stored (invariant 7). The sum of the
    # lines' VAT, or empty when no line has any.
    vat_info_cents = models.BigIntegerField(_("btw ter info (cent)"), null=True, blank=True)
    # Paid with the owner's own money, not from the business account (#160):
    # the ledger books it against Privé-stortingen, and no bank line waits
    # for it. Amounts and VAT don't change (CLAUDE.md rule 7).
    paid_privately = models.BooleanField(_("privé betaald"), default=False)
    # Still to pay (#398): a bill with a payment term. Off for every expense
    # paid at once, which is paid on its date as before. On, its payments
    # are ExpensePayment rows (by hand or by a bank line); until they cover
    # it, it is open, or late past `due_date`. huismus/expenses/payment.py
    # reads them together.
    to_pay = models.BooleanField(_("nog te betalen"), default=False)
    due_date = models.DateField(_("vervaldatum"), null=True, blank=True)

    # Set only for expenses that came in through an import; blank for
    # anything entered by hand in this UI — same pattern as Contact and
    # Document.
    source = models.CharField(_("bron"), max_length=50, blank=True)
    external_id = models.CharField(_("extern ID"), max_length=100, blank=True)
    # "Nakijken": an AI assistant filled it in (add_expense), and the user
    # hasn't said yet that it's right. "Klopt" or saving the expense turns
    # it off (huismus-intern/besluiten.md, 2026-11-05, "Bonnetjes onderweg,
    # deel 2").
    needs_review = models.BooleanField(_("nakijken"), default=False)
    # Added on a viewer on the road (issue #74, step 5): the id of its item
    # (devices.items). Unique, so the main device takes an item over once,
    # also after a backup was restored. Empty for everything else.
    onderweg_id = models.UUIDField(
        _("id van onderweg"), null=True, blank=True, unique=True, editable=False
    )

    class Meta:
        verbose_name = _("uitgave")
        verbose_name_plural = _("uitgaven")
        ordering = ["-date"]
        constraints = [
            # Same pattern as Contact/Document: unique on (source,
            # external_id) only when both are actually set.
            models.UniqueConstraint(
                fields=["source", "external_id"],
                condition=~Q(source="") & ~Q(external_id=""),
                name="expenses_unique_source_external_id",
            ),
            # A due date belongs to an expense still to pay (#398); one paid
            # at once is paid on its own date.
            models.CheckConstraint(
                condition=Q(to_pay=True) | Q(due_date__isnull=True),
                name="expenses_due_date_only_to_pay",
            ),
        ]

    @property
    def category_names(self) -> str:
        """The categories of its lines, each once, in line order: for the
        list and the AI assistants. Prefetch "lines__category" for a list."""
        names = []
        for line in self.lines.all():
            if line.category and line.category.name not in names:
                names.append(line.category.name)
        return ", ".join(names)

    def __str__(self):
        label = self.supplier or self.description[:30] or str(_("Uitgave"))
        return f"{label} (€ {euros(self.amount_cents)})"

    @property
    def counts_as_paid_privately(self) -> bool:
        """Paid privately: ticked (#160, part 2), or linked to a line of a
        private account (part 3). The ledger reads the same."""
        if self.paid_privately:
            return True
        # Still to pay, paid privately by hand (#398). Prefetch "payments"
        # for a list.
        if self.to_pay and any(paid.privately for paid in self.payments.all()):
            return True
        # Here, not at the top: bank imports this module.
        from huismus.bank.private_accounts import is_private

        return any(is_private(line.account_iban) for line in self.bank_lines.all())

    @property
    def bank_line(self):
        """The bank line it was paid with, for an expense paid at once: at
        most one. One still to pay can have several, one per payment (#398,
        part 2): read its payments for those. Prefetch "bank_lines" for a
        list."""
        lines = list(self.bank_lines.all())
        return lines[0] if lines else None


class ExpensePayment(TimestampedModel):
    """A payment of an expense still to pay (#398; product-owner agent
    2026-12-19): by hand (Betaald, privately or not) or by a bank line
    (`bank_line`, its booking day). Every payment of such an expense is a
    row here, and the card, the ledger, open_on and the export read only
    these. An expense paid at once has none: it is paid on its own date."""

    expense = models.ForeignKey(
        Expense, on_delete=models.CASCADE, related_name="payments", verbose_name=_("uitgave")
    )
    paid_on = models.DateField(_("betaald op"))
    amount_cents = models.BigIntegerField(_("bedrag (cent)"))
    # With the owner's own money (#160): the ledger books Privé-stortingen.
    privately = models.BooleanField(_("privé betaald"), default=False)
    # Paid by this bank line; undoing the line on Bank removes the payment.
    bank_line = models.OneToOneField(
        "bank.BankTransaction",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="expense_payment",
        verbose_name=_("bankregel"),
    )

    class Meta:
        verbose_name = _("betaling van een uitgave")
        verbose_name_plural = _("betalingen van uitgaven")
        ordering = ["paid_on", "pk"]
        constraints = [
            # Private money never went through a bank line.
            models.CheckConstraint(
                condition=Q(privately=False) | Q(bank_line__isnull=True),
                name="expenses_payment_private_without_line",
            ),
        ]

    def __str__(self):
        return f"€ {euros(self.amount_cents)} ({self.paid_on})"


class ExpenseLine(TimestampedModel):
    """One line of an expense, as in Moneybird's incoming documents: its
    own description, gross amount and category (huismus-intern/besluiten.md,
    2026-11-02). Written only through huismus/expenses/lines.py, which keeps
    Expense.amount_cents the sum of these."""

    expense = models.ForeignKey(
        Expense, on_delete=models.CASCADE, related_name="lines", verbose_name=_("uitgave")
    )
    position = models.PositiveIntegerField(_("positie"), default=0)
    description = models.TextField(_("omschrijving"), blank=True)
    # Gross, as on Expense (invariant 7).
    amount_cents = models.BigIntegerField(_("bedrag (cent)"))
    vat_info_cents = models.BigIntegerField(_("btw ter info (cent)"), null=True, blank=True)
    # The rate the VAT above was charged at, as on the receipt. Required
    # without the KOR (huismus/expenses/forms.py); never used to compute
    # the VAT, which is always what the user entered.
    vat_rate = models.CharField(_("btw-tarief"), max_length=20, choices=VatRate, blank=True)
    # Exempt work (#282): only the VAT for work with VAT is input VAT; for
    # both, a part (huismus/expenses/deduction.py). The stored amounts never
    # change for it (hard rule 7).
    used_for = models.CharField(
        _("voor welk werk"), max_length=10, choices=UsedFor, default=UsedFor.TAXED
    )
    # PROTECT, as before on Expense: a category in use can't be deleted.
    category = models.ForeignKey(
        ExpenseCategory,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="lines",
        verbose_name=_("categorie"),
    )
    # What the costs were for (#234). PROTECT, as the category: a project
    # in use is archived, not deleted.
    project = models.ForeignKey(
        Project,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="lines",
        verbose_name=_("project"),
    )
    # The investment this line is part of (#124). save_lines() carries it
    # over when it replaces the lines; "Geen investering meer" deletes the
    # investment and so frees its lines (SET_NULL).
    asset = models.ForeignKey(
        "Asset",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="lines",
        verbose_name=_("investering"),
    )

    class Meta:
        verbose_name = _("uitgaveregel")
        verbose_name_plural = _("uitgaveregels")
        ordering = ["position", "pk"]

    def __str__(self):
        return f"{self.description[:30]} (€ {euros(self.amount_cents)})"


class AssetKind(models.TextChoices):
    """The kind decides the ledger accounts (huismus/ledger/accounts.py)
    and, for goodwill, the most per year (huismus/expenses/depreciation.py)."""

    INVENTORY = "inventory", _("Inventaris")
    MACHINES = "machines", _("Machines en installaties")
    VEHICLES = "vehicles", _("Auto's en andere vervoermiddelen")
    GOODWILL = "goodwill", _("Goodwill")


class Asset(TimestampedModel):
    """An investment (#124): one or more lines of one expense, written off
    over the years (docs/belastingregels.md, section 9). Its cost isn't
    stored: it is what the ledger books for its lines (ledger.journal.
    line_cost_cents), so it follows the expense when that changes."""

    # PROTECT: an expense with an investment isn't deleted by accident
    # (product-owner agent 2026-12-19); the page refuses it first.
    expense = models.ForeignKey(
        Expense, on_delete=models.PROTECT, related_name="assets", verbose_name=_("uitgave")
    )
    name = models.CharField(_("naam"), max_length=200)
    kind = models.CharField(
        _("soort"), max_length=20, choices=AssetKind, default=AssetKind.INVENTORY
    )
    in_use_from = models.DateField(_("in gebruik vanaf"))
    life_years = models.PositiveSmallIntegerField(_("gebruiksduur in jaren"))
    residual_cents = models.BigIntegerField(_("restwaarde (cent)"), default=0)

    class Meta:
        verbose_name = _("investering")
        verbose_name_plural = _("investeringen")
        ordering = ["in_use_from", "pk"]
        constraints = [
            models.CheckConstraint(
                condition=Q(life_years__gte=1), name="asset_life_at_least_a_year"
            ),
            models.CheckConstraint(
                condition=Q(residual_cents__gte=0), name="asset_residual_not_negative"
            ),
        ]

    def __str__(self):
        return self.name


class VatDeductionPercentage(TimestampedModel):
    """The user's own percentage of the VAT on costs for both kinds of work
    that is input VAT, for one year, instead of the one from the revenue
    (#282; decided by the owner on 2026-12-19). The source allows it only
    when it fits better than the revenue (docs/belastingregels.md section 6)."""

    year = models.PositiveIntegerField(_("jaar"), unique=True)
    # Basis points, 0 to 10000 (CLAUDE.md, hard rule 1).
    percent_bp = models.PositiveIntegerField(_("percentage (basispunten)"))

    class Meta:
        verbose_name = _("eigen aftrekpercentage")
        verbose_name_plural = _("eigen aftrekpercentages")
        ordering = ["year"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(percent_bp__lte=10000),
                name="expenses_deduction_percent_at_most_100",
            )
        ]

    def __str__(self):
        return f"{self.year}: {self.percent_bp} bp"
