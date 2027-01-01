# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from huismus.core.models import TimestampedModel
from huismus.core.validators import (
    validate_dutch_postal_code,
    validate_iban,
    validate_kvk_number,
    validate_payment_link,
)

from .choices import LEGAL_ENTITY_CHOICES, ORGANISATION_CHOICES, STATUS_CHOICES


def logo_upload_to(instance, filename):
    # Deliberately always the same path per extension: business/views.edit
    # deletes the old logo file before saving a new one, so there is always
    # exactly one current logo, not an accumulating pile of them.
    #
    # M3 warning: this means the logo is a live, mutable reference, not a
    # versioned one. When Document.business_snapshot is built at issue time
    # (SPEC.md invariant 4), it must copy the logo's bytes into the
    # snapshot/Attachment — never store this path or URL — or replacing the
    # logo later would silently change how already-issued PDFs render.
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else "bin"
    return f"logo/logo.{extension}"


class Settings(TimestampedModel):
    """The one business-profile row (SPEC.md section 4: "Settings (singleton)").

    Always has pk=1 — see save()/load(). Changing a field here never touches
    already-issued documents: those store their own business/contact/KOR-text
    snapshot at issue time (SPEC.md invariant 4), not a live reference to
    this row.
    """

    business_name = models.CharField(_("bedrijfsnaam"), max_length=200)
    # Free text that older versions asked for: kept as it is and in every
    # snapshot, but no document shows it. Instellingen › Bedrijf shows the
    # field only while it holds text; legal_entity is the choice (#302).
    legal_form = models.CharField(_("rechtsvorm"), max_length=100, blank=True)
    # The choice, for the profile (overview.profile, #302). Never in a snapshot.
    legal_entity = models.CharField(
        _("rechtsvorm"), max_length=20, choices=LEGAL_ENTITY_CHOICES, blank=True
    )
    address_line1 = models.CharField(_("adresregel 1"), max_length=200)
    address_line2 = models.CharField(_("adresregel 2"), max_length=200, blank=True)
    postal_code = models.CharField(_("postcode"), max_length=10)
    city = models.CharField(_("plaats"), max_length=100)
    country = models.CharField(_("land"), max_length=2, default="NL")

    # Optional: an invoice needs it only from a business registered with the
    # KvK (docs/invoice-requirements.md).
    kvk_number = models.CharField(
        _("KvK-nummer"), max_length=8, blank=True, validators=[validate_kvk_number]
    )
    vat_number = models.CharField(_("btw-nummer"), max_length=20, blank=True)
    iban = models.CharField(_("IBAN"), max_length=34, validators=[validate_iban])
    bic = models.CharField(_("BIC"), max_length=11, blank=True)
    # Who the account is in the name of, when that isn't the business name
    # (SPEC.md M61). 70 characters: what the EPC QR code can hold.
    account_name = models.CharField(_("naam op de rekening"), max_length=70, blank=True)
    # No business account (SPEC.md M59): what is entered from now on is stored
    # as paid or received privately, without a tick. Stored per expense and
    # payment, not derived from this: switching it never changes the past.
    only_private_account = models.BooleanField(
        _("alleen een privérekening, geen zakelijke rekening"), default=False
    )

    email = models.EmailField(_("e-mail"))
    phone = models.CharField(_("telefoon"), max_length=30, blank=True)
    website = models.URLField(_("website"), blank=True)

    kor_enabled = models.BooleanField(_("KOR van toepassing"), default=False)
    kor_text = models.TextField(
        _("KOR-vermeldingstekst"),
        blank=True,
        help_text=_("Wordt getoond op elke factuur zolang “KOR van toepassing” aan staat."),
    )
    # No VAT for another reason than the KOR (issue #53): an exemption, or not
    # an entrepreneur for VAT. For the VAT it behaves like the KOR (no_vat
    # below); the text under the invoice is the user's own, empty by
    # default. The field's help gives an example from the source
    # (docs/belastingregels.md section 6), nothing is filled in.
    vat_exempt = models.BooleanField(_("geen btw om een andere reden"), default=False)
    exempt_text = models.TextField(_("tekst bij geen btw"), blank=True)
    # Exempt work next to work with VAT (issue #282, SPEC.md M52): VAT as
    # with vat_exempt off, plus "vrijgesteld" per document line and, per
    # expense line, which work it is for (huismus/expenses/deduction.py).
    # The text under a document with an exempt line is exempt_text.
    vat_mixed = models.BooleanField(_("deels vrijgesteld werk"), default=False)
    # Under every document with a "verlegd" line (SPEC.md M18). The user's
    # own words: Huismus suggests no legal text.
    reverse_charge_text = models.TextField(_("tekst bij btw verlegd"), blank=True)
    # What a new invoice or quote starts with (Document.prices_include_vat,
    # #362); per document it can still be changed.
    prices_include_vat = models.BooleanField(_("prijzen standaard inclusief btw"), default=False)

    # The revenue at which Huismus warns (business.kor_limit). A setting, not
    # a rule this app knows: the user sets the amount that applies to them.
    kor_limit_cents = models.PositiveIntegerField(
        _("KOR-grens"), default=2_000_000, validators=[MinValueValidator(1)]
    )
    kor_warning_percent = models.PositiveSmallIntegerField(
        _("waarschuw vanaf (%)"),
        default=80,
        validators=[MinValueValidator(1), MaxValueValidator(100)],
    )

    logo = models.FileField(_("logo"), upload_to=logo_upload_to, blank=True)

    # The PDF that goes along when a quote is mailed (SPEC.md M55): the
    # user's own file name, and which file it is (business.terms).
    terms_name = models.CharField(
        _("algemene voorwaarden"), max_length=200, blank=True, editable=False
    )
    terms_sha256 = models.CharField(
        _("sha256 van de algemene voorwaarden"), max_length=64, blank=True, editable=False
    )
    # The PDF behind every new invoice, credit note and quote (SPEC.md M56),
    # in the same way (business.letterhead).
    letterhead_name = models.CharField(_("briefpapier"), max_length=200, blank=True, editable=False)
    letterhead_sha256 = models.CharField(
        _("sha256 van het briefpapier"), max_length=64, blank=True, editable=False
    )

    default_payment_terms_days = models.PositiveSmallIntegerField(
        _("standaard betalingstermijn (dagen)"), default=14, validators=[MinValueValidator(1)]
    )
    # Your own payment link (#375): on every invoice as a link and a QR
    # code, through the business snapshot (documents.snapshots).
    payment_link = models.CharField(
        _("betaallink"),
        max_length=500,
        blank=True,
        validators=[validate_payment_link],
        help_text=_(
            "Een link waarmee je klant je kan betalen, bijvoorbeeld van je bank of een betaalapp. "
            "Huismus zet hem op elke nieuwe factuur, als link en als QR-code, "
            "in plaats van de QR-code met je IBAN. "
            "Per factuur kun je een andere link plakken."
        ),
    )
    invoice_number_format = models.CharField(
        _("factuurnummerformaat"), max_length=50, default="{year}-{seq:04d}"
    )
    quote_number_format = models.CharField(
        _("offertenummerformaat"), max_length=50, default="OFF-{year}-{seq:04d}"
    )
    # True to match invoice_number_format's own default, which includes
    # {year} — number_reset_yearly=False with a {year} placeholder in the
    # format renders the literal word "None" in every number (found by
    # M3's issuing tests, which use both defaults together for the first
    # time; M1 never exercised the two settings against each other).
    number_reset_yearly = models.BooleanField(_("nummering elk jaar resetten"), default=True)

    default_footer_text = models.TextField(_("standaard voettekst"), blank=True)
    default_language = models.CharField(
        _("standaardtaal"),
        max_length=2,
        choices=[("nl", "Nederlands"), ("en", "English")],
        default="nl",
    )
    # On no screen, and nothing reads it: Huismus works in euros only, until
    # invoices in another currency are built (#381).
    currency = models.CharField(_("valuta"), max_length=3, default="EUR")

    # Mailing documents (SPEC.md M10). No password field: the password is
    # kept in a file of its own (business.smtp), never in the database.
    smtp_provider = models.CharField(
        _("mailen via"),
        max_length=10,
        choices=[("", _("Niet ingesteld")), ("gmail", "Gmail"), ("other", _("Anders"))],
        blank=True,
    )
    smtp_host = models.CharField(_("SMTP-server"), max_length=200, blank=True)
    smtp_port = models.PositiveIntegerField(_("poort"), null=True, blank=True)
    smtp_security = models.CharField(
        _("beveiliging"),
        max_length=10,
        choices=[("starttls", "STARTTLS"), ("ssl", "SSL/TLS")],
        default="starttls",
    )
    smtp_username = models.CharField(_("gebruikersnaam"), max_length=200, blank=True)
    smtp_from_email = models.EmailField(
        _("afzender"),
        blank=True,
        help_text=_("Leeg: het e-mailadres van je bedrijf."),
    )

    # The text a mail starts from, per kind and language (documents.mail_texts).
    # Empty: the standard text.
    mail_invoice_subject_nl = models.CharField(
        _("onderwerp factuur (nederlands)"), max_length=300, blank=True
    )
    mail_invoice_body_nl = models.TextField(_("tekst factuur (nederlands)"), blank=True)
    mail_invoice_subject_en = models.CharField(
        _("onderwerp factuur (engels)"), max_length=300, blank=True
    )
    mail_invoice_body_en = models.TextField(_("tekst factuur (engels)"), blank=True)
    mail_credit_note_subject_nl = models.CharField(
        _("onderwerp creditnota (nederlands)"), max_length=300, blank=True
    )
    mail_credit_note_body_nl = models.TextField(_("tekst creditnota (nederlands)"), blank=True)
    mail_credit_note_subject_en = models.CharField(
        _("onderwerp creditnota (engels)"), max_length=300, blank=True
    )
    mail_credit_note_body_en = models.TextField(_("tekst creditnota (engels)"), blank=True)
    mail_quote_subject_nl = models.CharField(
        _("onderwerp offerte (nederlands)"), max_length=300, blank=True
    )
    mail_quote_body_nl = models.TextField(_("tekst offerte (nederlands)"), blank=True)
    mail_quote_subject_en = models.CharField(
        _("onderwerp offerte (engels)"), max_length=300, blank=True
    )
    mail_quote_body_en = models.TextField(_("tekst offerte (engels)"), blank=True)
    mail_reminder_subject_nl = models.CharField(
        _("onderwerp herinnering (nederlands)"), max_length=300, blank=True
    )
    mail_reminder_body_nl = models.TextField(_("tekst herinnering (nederlands)"), blank=True)
    mail_reminder_subject_en = models.CharField(
        _("onderwerp herinnering (engels)"), max_length=300, blank=True
    )
    mail_reminder_body_en = models.TextField(_("tekst herinnering (engels)"), blank=True)
    # Every reminder after the first (#376).
    mail_next_reminder_subject_nl = models.CharField(
        _("onderwerp volgende herinnering (nederlands)"), max_length=300, blank=True
    )
    mail_next_reminder_body_nl = models.TextField(
        _("tekst volgende herinnering (nederlands)"), blank=True
    )
    mail_next_reminder_subject_en = models.CharField(
        _("onderwerp volgende herinnering (engels)"), max_length=300, blank=True
    )
    mail_next_reminder_body_en = models.TextField(
        _("tekst volgende herinnering (engels)"), blank=True
    )

    # Hoe gebruik je Huismus? (huismus.overview.feedback): the organisation an
    # older card sent, read only for the legal form suggestion
    # (business.legal_entity); nothing writes it. And whether the done page
    # still asks.
    feedback_organisation = models.CharField(
        _("organisatie"), max_length=20, choices=ORGANISATION_CHOICES, blank=True
    )
    feedback_status = models.CharField(max_length=10, choices=STATUS_CHOICES, blank=True)

    # Instellingen › Menu (#260, SPEC.md principle 7): whether a whole
    # part is in the menu and under "Nieuw". A choice of the user, not a
    # feature flag. A part with data in it shows whatever this says
    # (overview.profile.Profile.parts_shown); the data itself is never hidden.
    show_quotes = models.BooleanField(_("Offertes"), default=True)
    show_expenses = models.BooleanField(_("Uitgaven"), default=True)
    show_bank = models.BooleanField(_("Bank"), default=True)
    # Off by default, unlike the three above (huismus-intern/besluiten.md,
    # 2026-11-22, "Uren en Kilometers standaard uit").
    show_hours = models.BooleanField(_("Uren"), default=False)
    show_mileage = models.BooleanField(_("Kilometers"), default=False)

    class Meta:
        verbose_name = _("instellingen")
        verbose_name_plural = _("instellingen")

    def __str__(self):
        return self.business_name or _("Bedrijfsinstellingen")

    def clean(self):
        super().clean()
        if self.kor_enabled and not self.kor_text.strip():
            raise ValidationError(
                {
                    "kor_text": _(
                        "KOR-vermeldingstekst is verplicht zolang “KOR van toepassing” aan staat."
                    )
                }
            )
        # The one choice on Instellingen → Btw and in Je werk can't set both;
        # this guards every other way in (a form, the shell, a future import).
        if self.kor_enabled and self.vat_exempt:
            raise ValidationError(_("Kies de KOR of geen btw om een andere reden, niet allebei."))
        if self.vat_mixed and (self.kor_enabled or self.vat_exempt):
            raise ValidationError(_("Kies één antwoord op de vraag of je btw rekent."))
        if self.country == "NL" and self.postal_code:
            validate_dutch_postal_code(self.postal_code)

    @property
    def no_vat(self) -> bool:
        """No VAT on new documents: under the KOR, or for another reason
        (issue #53). What the KOR alone does (its revenue limit, its text)
        still asks kor_enabled."""
        return self.kor_enabled or self.vat_exempt

    @property
    def default_prices_include_vat(self) -> bool:
        """Whether a new invoice or quote starts with prices including VAT
        (#362): the setting, only for who charges VAT."""
        return self.prices_include_vat and not self.no_vat

    @property
    def no_vat_text(self) -> str:
        """The text under a document without VAT, for the choice made."""
        if self.kor_enabled:
            return self.kor_text
        return self.exempt_text if self.vat_exempt else ""

    def save(self, *args, **kwargs):
        self.pk = 1
        if self.created_at is None:
            # This instance was never loaded from the DB (e.g. a fresh
            # Settings() built directly rather than via load()), but forcing
            # pk=1 above turns this into an UPDATE if a row already exists —
            # auto_now_add then never fires, and created_at would be
            # written as NULL. Backfill it from the existing row instead.
            existing_created_at = (
                Settings.objects.filter(pk=1).values_list("created_at", flat=True).first()
            )
            if existing_created_at is not None:
                self.created_at = existing_created_at
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        obj, _created = cls.objects.get_or_create(pk=1)
        return obj


class OpeningBalance(TimestampedModel):
    """What the business had and owed on the day its balance sheet begins
    (issue #110; the owner, 2026-12-30): one row, or none as long as the
    user hasn't filled it in. Only what Huismus can't know from the
    invoices, expenses and investments themselves; the ledger works out the
    rest, and the equity, from the day itself (ledger.opening)."""

    # At the start of this day, before its first booking.
    starts_on = models.DateField(_("eerste dag"))
    # Per IBAN of a statement, in cents: {"NL91...": 821430}.
    banks = models.JSONField(_("banksaldo per rekening"), default=dict)
    # The bank of who had no statement yet when filling this in.
    bank_cents = models.BigIntegerField(_("banksaldo zonder afschrift (cent)"), default=0)
    # Below zero: to get back.
    vat_to_pay_cents = models.BigIntegerField(_("btw te betalen (cent)"), default=0)
    # What was there to sell (StockCount has the end of each year since).
    stock_cents = models.BigIntegerField(_("voorraad (cent)"), default=0)

    class Meta:
        verbose_name = _("beginbalans")
        verbose_name_plural = _("beginbalans")

    def __str__(self) -> str:
        return str(self.starts_on)

    def save(self, *args, **kwargs):
        self.pk = 1  # one per administration, like Settings
        super().save(*args, **kwargs)

    @classmethod
    def current(cls) -> "OpeningBalance | None":
        return cls.objects.filter(pk=1).first()


class Loan(TimestampedModel):
    """Money borrowed for the business (issue #110; the owner, 2026-12-31).
    What came in and what was paid back are bank lines
    (bank.BankTransaction.loan); what is owed follows from those
    (ledger.loans) and is stored nowhere."""

    name = models.CharField(_("naam"), max_length=100)
    lender = models.CharField(_("van wie je leende"), max_length=100, blank=True)
    # Under Langlopende schulden on the balance sheet, else Kortlopende.
    long_term = models.BooleanField(_("langer dan een jaar"), default=True)
    # Owed on the day the balance sheet begins (OpeningBalance.starts_on).
    opening_cents = models.BigIntegerField(_("schuld op de beginbalans (cent)"), default=0)

    class Meta:
        verbose_name = _("lening")
        verbose_name_plural = _("leningen")
        ordering = ["name", "pk"]

    def __str__(self) -> str:
        return self.name


class StockCount(TimestampedModel):
    """What the business had to sell at the end of a year, at what it paid
    for it (issue #110; the owner, 2026-12-31). A year without one has the
    stock of the year before; the first is OpeningBalance.stock_cents."""

    year = models.PositiveIntegerField(_("jaar"), unique=True)
    cents = models.BigIntegerField(_("voorraad (cent)"))

    class Meta:
        verbose_name = _("voorraad")
        verbose_name_plural = _("voorraad")
        ordering = ["year"]

    def __str__(self) -> str:
        return str(self.year)
