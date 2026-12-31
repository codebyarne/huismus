# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later

from django import forms
from django.core.validators import validate_email
from django.forms import inlineformset_factory
from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy

from huismus.business.models import Settings
from huismus.core.form_messages import NOT_AN_EMAIL_ADDRESS
from huismus.core.forms import EuroCentsField, HTML5DateInput, WebAddressInput
from huismus.expenses.forms import project_field

from .models import (
    FREQUENCY_CHOICES,
    Article,
    Document,
    DocumentLine,
    Payment,
    RecurringInvoice,
)
from .quantities import plain_quantity
from .vat import (
    EXEMPT,
    REVERSE_CHARGE,
    default_rate,
    editor_value,
    fields_of_choice,
    line_choices,
    rate_label,
)


def default_attention(contact) -> str:
    """The "T.a.v." line a new document for `contact` starts with: the
    contact's own, or else, for a company, the person named on it. Never
    the contact's own name ("Ruben de Boer, T.a.v. Ruben de Boer")."""
    if contact is None:
        return ""
    line = contact.attention
    if not line and contact.company_name:
        line = f"{contact.first_name} {contact.last_name}".strip()
    return "" if line == contact.display_name else line


def attention_options(contact) -> list[str]:
    """What the editor offers for "T.a.v.": the contact's own line, then
    its contact persons, each name once."""
    if contact is None:
        return []
    names = [default_attention(contact), *contact.persons.values_list("name", flat=True)]
    return [name for name in dict.fromkeys(names) if name and name != contact.display_name]


class DocumentForm(forms.ModelForm):
    # For which customer the T.a.v. line was chosen. Another customer, picked
    # without the live editor updating the list, gets their own default.
    attention_contact = forms.CharField(required=False, widget=forms.HiddenInput)

    class Meta:
        model = Document
        fields = [
            "contact",
            "attention",
            "reference",
            "payment_link",
            "issue_date",
            "due_date",
            "delivery_date",
            "language",
            "intro_text",
            "footer_text",
            "notes",
            "prices_include_vat",
        ]
        widgets = {
            "issue_date": HTML5DateInput(),
            "due_date": HTML5DateInput(),
            "delivery_date": HTML5DateInput(),
            "intro_text": forms.Textarea(attrs={"rows": 2}),
            "footer_text": forms.Textarea(attrs={"rows": 2}),
            "notes": forms.Textarea(attrs={"rows": 2}),
            "payment_link": WebAddressInput(attrs={"autocomplete": "off"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # The customer is fixed for a credit note (the credited invoice's),
        # for a quote once sent and for a reopened invoice (their PDF shows
        # the contact snapshot taken then, invariant 5). disabled: a posted
        # value is ignored.
        document = self.instance
        if (
            document.kind == "credit_note"
            or (document.kind == "quote" and document.number)
            or document.reopened_at is not None
        ):
            self.fields["contact"].disabled = True
        # Your own payment link (#375) is for an invoice: a credit note or a
        # quote has nothing to pay.
        if document.kind != "invoice":
            del self.fields["payment_link"]
        # "Prijzen inclusief btw" (#362): only for who charges VAT, and
        # always on a document that already has it on. A credit note keeps
        # its invoice's choice, so its amounts mirror the invoice's.
        if Settings.load().no_vat and not document.prices_include_vat:
            del self.fields["prices_include_vat"]
        elif document.kind == "credit_note":
            self.fields["prices_include_vat"].disabled = True

    def clean(self):
        cleaned_data = super().clean()
        contact = cleaned_data.get("contact")
        if contact is not None and cleaned_data.get("attention_contact") != str(contact.pk):
            cleaned_data["attention"] = default_attention(contact)
        # Every amount is in euros. A draft from when the editor had a field
        # Valuta may say otherwise; a credit note follows its invoice.
        if self.instance.kind != "credit_note":
            self.instance.currency = "EUR"
        return cleaned_data


class QuoteForm(DocumentForm):
    """DocumentForm plus expiry_date — kept off the shared form since
    "geldig tot" is meaningless on an invoice/credit note."""

    class Meta(DocumentForm.Meta):
        fields = [*DocumentForm.Meta.fields, "expiry_date"]
        widgets = {
            **DocumentForm.Meta.widgets,
            "expiry_date": HTML5DateInput(),
        }


class DocumentLineForm(forms.ModelForm):
    unit_price_cents = EuroCentsField(label=_("prijs per eenheid"))
    # A choice, not a free number: a typo would silently make a wrong rate.
    # The choices are set per document in __init__ (documents.vat): a rate
    # in basis points as text, or "verlegd"; clean() turns it into the
    # line's tax_rate_bp, reverse_charge and vat_exempt.
    tax_rate_bp = forms.ChoiceField(
        label=_("btw"),
        choices=[],
        widget=forms.Select(attrs={"class": "select input-sm input-quiet line-vat"}),
    )
    # localize: "2,5" is accepted (and shown) in Dutch; "2.5" still works
    # because the thousand separator isn't used for input.
    # Optional: empty is a fixed price, the unit price is the line total.
    quantity = forms.DecimalField(
        label=_("aantal"),
        required=False,
        max_digits=10,
        decimal_places=3,
        localize=True,
        widget=forms.TextInput(attrs={"inputmode": "decimal"}),
        error_messages={"invalid": _("Vul een getal in, zoals 2 of 1,5.")},
    )

    class Meta:
        model = DocumentLine
        fields = ["description", "quantity", "unit", "unit_price_cents", "tax_rate_bp"]
        widgets = {"description": forms.TextInput()}

    def __init__(self, *args, choices, default_rate, **kwargs):
        super().__init__(*args, **kwargs)
        # Which choices and which one a new line starts with come from
        # documents.vat (invariant 6): under the KOR only 0%, so the user
        # doesn't find out at the very last step that issue() refuses more.
        field = self.fields["tax_rate_bp"]
        field.choices = [(choice, _choice_label(choice)) for choice in choices]
        field.initial = str(default_rate)
        if self.instance.pk:
            self.initial["tax_rate_bp"] = editor_value(self.instance)
        if self.instance.pk and self.instance.quantity is not None:
            self.initial["quantity"] = plain_quantity(self.instance.quantity)
        # What the work was for (#550): only once there is a project, as on
        # an expense line. Not a field of Meta: project_to_save() decides.
        project = project_field(self.instance)
        if project is not None:
            self.fields["project"] = project

    def clean(self):
        cleaned = super().clean()
        choice = cleaned.get("tax_rate_bp")
        if choice is not None:
            cleaned.update(fields_of_choice(choice))
        return cleaned

    def _post_clean(self):
        # Django's ModelForm copies cleaned_data onto the instance here, after
        # clean(): tax_rate_bp as the number clean() made of the choice. The
        # field keeps its name so the editor, the AI connection and every
        # posted form stay the same.
        super()._post_clean()
        # Not fields of the form: they come with the choice (clean above).
        self.instance.reverse_charge = self.cleaned_data.get("reverse_charge", False)
        self.instance.vat_exempt = self.cleaned_data.get("vat_exempt", False)
        self.instance.project = self.project_to_save()

    def project_to_save(self):
        """The project chosen, "Geen project" included; where the form
        doesn't ask for it or doesn't get it (a page from before #550, the
        AI connection keeping a line) what the line had, so no way of
        editing loses it."""
        kept = self.instance.project if self.instance.pk else None
        if "project" not in self.fields:
            # No project to choose (none yet): the line keeps its own.
            return kept
        if self.add_prefix("project") not in self.data:
            # Not sent: a page from before #550, or the AI connection
            # keeping the line as it is.
            return kept
        return self.cleaned_data.get("project")

    def has_changed(self):
        # Django skips an extra (new) form that is unchanged from its
        # initial values. A new line starts at the default rate (21% with
        # the KOR off), so an empty line posted with another rate would
        # count as filled in and fail as "required". The rate alone is no
        # line; for a saved line, changing only the rate does count. Nor is
        # a project alone (#550). ORDER
        # (issue #428) is where the line stands: the blank line at the bottom
        # that only moved stays blank.
        if self.instance.pk is None:
            return any(
                name not in ("tax_rate_bp", "ORDER", "project") for name in self.changed_data
            )
        return super().has_changed()


def _choice_label(choice: str) -> str:
    if choice == REVERSE_CHARGE:
        # Short, to fit the narrow column ("reversed", not "reverse charge").
        return str(pgettext_lazy("btw-keuze van een regel", "verlegd"))
    if choice == EXEMPT:
        return str(_("vrijgesteld"))
    return rate_label(int(choice))


class BaseDocumentLineFormSet(forms.BaseInlineFormSet):
    """The lines in your own order (issue #428): ORDER is a hidden field
    per line, set by core/sortable.js after a drag; editing.lines_in_order()
    reads it. Not required: without it the lines keep the form's order."""

    @classmethod
    def get_ordering_widget(cls):
        return forms.HiddenInput(attrs={"data-sortable-position": ""})


DocumentLineFormSet = inlineformset_factory(
    Document,
    DocumentLine,
    form=DocumentLineForm,
    formset=BaseDocumentLineFormSet,
    fields=["description", "quantity", "unit", "unit_price_cents", "tax_rate_bp"],
    extra=1,
    can_delete=True,
    can_order=True,
)


class ArticleForm(forms.ModelForm):
    """An article (#167): the same fields and checks as a line of an
    invoice, so every article is a valid line. The VAT choices are those of
    a new invoice (documents.vat). With the KOR or no VAT there is no VAT
    field: the stored rate stays, so it is back when the KOR stops
    (product-owner agent, 2026-11-28)."""

    unit_price_cents = EuroCentsField(label=_("prijs per eenheid"))
    tax_rate_bp = forms.ChoiceField(label=_("btw"), choices=[])

    class Meta:
        model = Article
        fields = ["description", "unit", "unit_price_cents", "tax_rate_bp"]
        widgets = {"description": forms.TextInput()}

    def __init__(self, *args, settings, **kwargs):
        super().__init__(*args, **kwargs)
        # The project a line made from it gets (#554): only once there is a
        # project, as on a line (expenses.forms.project_field).
        project = project_field(self.instance)
        if project is not None:
            self.fields["project"] = project
        if settings.no_vat:
            del self.fields["tax_rate_bp"]
            return
        # Prices are without VAT (huismus-intern/besluiten.md, 2026-11-28).
        self.fields["unit_price_cents"].label = _("prijs per eenheid, zonder btw")
        field = self.fields["tax_rate_bp"]
        choices = line_choices(Document(kind="invoice"), settings)
        # An exempt article stays exempt when only its price changes, also
        # after the user stopped offering exempt work (product-owner agent,
        # 2026-12-30). A line made from it is then a plain 0% line.
        if self.instance.vat_exempt and EXEMPT not in choices:
            choices.append(EXEMPT)
        field.choices = [(choice, _choice_label(choice)) for choice in choices]
        field.initial = str(default_rate(settings))
        if self.instance.pk:
            self.initial["tax_rate_bp"] = editor_value(self.instance)

    def clean(self):
        cleaned = super().clean()
        choice = cleaned.get("tax_rate_bp")
        if choice is not None:
            cleaned.update(fields_of_choice(choice))
        return cleaned

    def _post_clean(self):
        # As DocumentLineForm: Django copies cleaned_data onto the instance
        # here, after clean(), so tax_rate_bp is already the number clean()
        # made of the choice; the other two are no fields and are set by hand.
        super()._post_clean()
        if "tax_rate_bp" in self.fields:
            self.instance.reverse_charge = self.cleaned_data.get("reverse_charge", False)
            self.instance.vat_exempt = self.cleaned_data.get("vat_exempt", False)
        # Not a field of Meta: added only once there is a project (above).
        if "project" in self.fields:
            self.instance.project = self.cleaned_data.get("project")


# Offered in the payment form; the field itself stays free text, so methods
# that came in with an import ("bank", ...) are kept as they are.
PAYMENT_METHOD_CHOICES = [
    ("Overboeking", _("Overboeking")),
    ("Contant", _("Contant")),
    ("Anders", _("Anders")),
]


# Received privately (#160): only on the page, before Anders. Choosing it
# sets Payment.received_privately, which the ledger reads; the text in
# `method` is only what the page showed. The AI connection keeps the
# choices above (product-owner agent 2026-12-01: private there is later).
RECEIVED_PRIVATELY = "Privé"
PAGE_PAYMENT_METHOD_CHOICES = [
    ("Overboeking", _("Overboeking")),
    ("Contant", _("Contant")),
    (RECEIVED_PRIVATELY, _("Privé ontvangen")),
    ("Anders", _("Anders")),
]


class PaymentForm(forms.ModelForm):
    amount_cents = EuroCentsField(label=_("bedrag"))
    method = forms.ChoiceField(label=_("methode"), choices=PAYMENT_METHOD_CHOICES)

    class Meta:
        model = Payment
        fields = ["paid_on", "amount_cents", "method", "note"]
        widgets = {"paid_on": HTML5DateInput(), "note": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, on_page=False, **kwargs):
        """`on_page`: Betaling registreren, which offers Privé ontvangen. The AI
        connection builds this form too and never can (#160): there "Privé"
        is not a valid choice. With only a private account
        (Settings.only_private_account, M59) every payment by hand is received
        privately, whatever the method, so nobody offers it."""
        super().__init__(*args, **kwargs)
        self.only_private = Settings.load().only_private_account
        if on_page and not self.only_private:
            self.fields["method"].choices = PAGE_PAYMENT_METHOD_CHOICES
            self.fields["method"].help_text = _(
                "Kreeg je het geld contant en hield je het zelf, of kwam het op je eigen "
                "rekening? Kies dan Privé ontvangen."
            )

    def _post_clean(self):
        super()._post_clean()
        self.instance.received_privately = (
            self.only_private or self.cleaned_data.get("method") == RECEIVED_PRIVATELY
        )


class MailForm(forms.Form):
    """Mailing a document (SPEC.md M10). Not a ModelForm: it writes nothing
    to the document; documents.mailing logs what was sent."""

    to = forms.CharField(
        label=_("Aan"),
        help_text=_("Meerdere adressen scheid je met een komma."),
        error_messages={"required": _("Vul een e-mailadres in.")},
    )
    subject = forms.CharField(label=_("Onderwerp"), max_length=300)
    body = forms.CharField(
        label=_("Bericht"),
        widget=forms.Textarea(attrs={"rows": 10}),
    )
    bcc_self = forms.BooleanField(label=_("Stuur mij een kopie (BCC)"), required=False)
    # Only on the page when the document has an e-invoice (documents.ubl,
    # #169); the view then sets the label with the file name and drops it
    # otherwise.
    e_invoice = forms.BooleanField(
        required=False,
        help_text=_("Een bestand dat het boekhoudpakket van je klant zelf inleest."),
    )

    # Only for a quote, and only with terms and conditions in the settings
    # (documents.mailing.offered_terms, SPEC.md M55); same pattern.
    terms = forms.BooleanField(required=False)
    # Only for a quote that can be accepted (documents.quote_acceptance,
    # #559); the help shows the line it adds to this quote's mail.
    accept_link = forms.BooleanField(
        label=_("Ook een link om akkoord te geven meesturen"), required=False
    )

    def __init__(
        self,
        *args,
        e_invoice_name: str = "",
        terms_name: str = "",
        accept_link_help: str = "",
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        if e_invoice_name:
            self.fields["e_invoice"].label = _("Ook de e-factuur meesturen (%(name)s)") % {
                "name": e_invoice_name
            }
        else:
            del self.fields["e_invoice"]
        if terms_name:
            self.fields["terms"].label = _("Ook je algemene voorwaarden meesturen (%(name)s)") % {
                "name": terms_name
            }
        else:
            del self.fields["terms"]
        if accept_link_help:
            self.fields["accept_link"].help_text = accept_link_help
        else:
            del self.fields["accept_link"]

    def clean_to(self):
        addresses = [a.strip() for a in self.cleaned_data["to"].split(",") if a.strip()]
        if not addresses:
            raise forms.ValidationError(_("Vul een e-mailadres in."))
        for address in addresses:
            try:
                validate_email(address)
            except forms.ValidationError as exc:
                raise forms.ValidationError(NOT_AN_EMAIL_ADDRESS % {"value": address}) from exc
        return addresses


class RecurringForm(forms.ModelForm):
    """ "Periodiek maken…" and "Wijzigen" on the page Periodiek (#82):
    how often, and the date of the next draft. Never a date that has passed
    (huismus-intern/besluiten.md, 2026-11-23): a series makes nothing
    behind the user's back."""

    class Meta:
        model = RecurringInvoice
        fields = ["frequency", "next_date"]
        widgets = {"next_date": HTML5DateInput()}

    def __init__(self, *args, today, **kwargs):
        super().__init__(*args, **kwargs)
        self.today = today
        # Always one of the three: no empty "---------" to pick.
        self.fields["frequency"].choices = FREQUENCY_CHOICES

    def clean_next_date(self):
        next_date = self.cleaned_data["next_date"]
        if next_date <= self.today:
            raise forms.ValidationError(_("Kies een datum na vandaag."))
        return next_date
