# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
from collections import Counter
from functools import cached_property

from django import forms
from django.forms import inlineformset_factory
from django.utils.translation import gettext_lazy as _

from huismus.core.forms import HTML5DateInput

from .models import Contact, ContactPerson
from .numbering import next_customer_number


class ContactForm(forms.ModelForm):
    # What an ordinary invoice does without: folded away under "Meer
    # gegevens" (contacts/form.html), in these cards, until it's in use.
    MORE_CARDS = (
        (
            _("Op de factuur"),
            (
                "customer_number",
                "attention",
                "address_line2",
                "kvk_number",
                "vat_number",
                "birth_date",
            ),
        ),
        (
            _("Versturen en betalen"),
            ("quote_email", "delivery_method", "iban", "payment_terms_days"),
        ),
        (_("Voor jezelf"), ("phone", "notes")),
    )
    # The line next to "Meer gegevens" names the first three still folded.
    HINT_FIELDS = ("vat_number", "kvk_number", "phone", "iban", "notes", "customer_number")

    class Meta:
        model = Contact
        fields = [
            "customer_number",
            "company_name",
            "first_name",
            "last_name",
            "attention",
            "address_line1",
            "address_line2",
            "postal_code",
            "city",
            "country",
            "email",
            "quote_email",
            "phone",
            "delivery_method",
            "birth_date",
            "kvk_number",
            "vat_number",
            "iban",
            "payment_terms_days",
            "notes",
        ]
        widgets = {
            "birth_date": HTML5DateInput(),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, hand_out_number: bool = True, **kwargs):
        """hand_out_number=False: a new customer on a viewer (issue #74,
        step 5b), who gets his number on the main device."""
        super().__init__(*args, **kwargs)
        self.hand_out_number = hand_out_number
        if not hand_out_number:
            self.fields["customer_number"].help_text = _(
                "Laat je het leeg, dan krijgt deze klant zijn klantnummer op je hoofdapparaat."
            )
        # The number a new customer's form came with, sent back in a hidden
        # field: save() sees from it whether the user typed one of their own.
        self.suggested_number = ""
        if self.is_bound:
            self.suggested_number = self.data.get("suggested_number", "")
        elif hand_out_number and not self.instance.pk:
            self.suggested_number = next_customer_number()
            self.initial["customer_number"] = self.suggested_number

    @cached_property
    def in_view(self) -> set[str]:
        """The MORE_CARDS fields you use, shown with the name and address
        (owner, 2026-12-30): what more than half of your last ten customers
        have, and at least three, so one customer doesn't bring them all
        back. A date of birth from the first customer on: it belongs on the
        invoice. Never the customer number: it fills itself in."""
        recent = Contact.objects.filter(archived=False).order_by("-created_at", "-pk")[:10]
        filled = Counter(
            name
            for contact in recent
            for _title, names in self.MORE_CARDS
            for name in names
            if getattr(contact, name) not in (None, "")
        )
        used = {name for name, count in filled.items() if count >= 3 and count * 2 > len(recent)}
        if Contact.objects.filter(birth_date__isnull=False).exists():
            used.add("birth_date")
        return used - {"customer_number"}

    @property
    def more_cards(self) -> list[tuple[str, list]]:
        """The cards under "Meer gegevens" with their fields still folded."""
        cards = [
            (str(title), [self[name] for name in names if name not in self.in_view])
            for title, names in self.MORE_CARDS
        ]
        return [(title, fields) for title, fields in cards if fields]

    @property
    def more_in_view(self) -> list:
        """The fields in view that belong under the name; those of the
        address stand in the card Adres."""
        return [
            self[name]
            for _title, names in self.MORE_CARDS
            for name in names
            if name in self.in_view and name not in ("attention", "address_line2")
        ]

    @property
    def more_hint(self) -> str:
        names = [name for name in self.HINT_FIELDS if name not in self.in_view][:3]
        labels = {field.name: str(field.verbose_name) for field in Contact._meta.fields}
        return ", ".join(labels[name] for name in names)

    @property
    def more_open(self) -> bool:
        """Whether "Meer gegevens" starts open: something in it is filled in
        or wrong. A customer number alone doesn't count: every customer has
        one, and the page shows it at the top."""
        return any(
            field.errors or (field.name != "customer_number" and field.value() not in (None, ""))
            for _title, fields in self.more_cards
            for field in fields
        )

    def save(self, commit=True):
        # A new contact without a typed customer number gets the next one, now
        # and not as the form showed it: another customer may have taken that
        # number since (a second tab, the back button).
        # An existing contact is left as it is: an old contact without a
        # number gets one when its first document is issued.
        contact = super().save(commit=False)
        typed = contact.customer_number.strip() not in ("", self.suggested_number)
        if self.hand_out_number and not contact.pk and not typed:
            contact.customer_number = next_customer_number()
        if commit:
            contact.save()
            self.save_m2m()
        return contact


ContactPersonFormSet = inlineformset_factory(
    Contact,
    ContactPerson,
    fields=["name", "email", "phone", "department"],
    extra=1,
    can_delete=True,
)
