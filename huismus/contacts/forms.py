# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
from django import forms
from django.forms import inlineformset_factory
from django.utils.translation import gettext_lazy as _

from huismus.core.forms import HTML5DateInput

from .models import Contact, ContactPerson
from .numbering import next_customer_number


class ContactForm(forms.ModelForm):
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

    def save(self, commit=True):
        # A new contact without a typed customer number gets the next one.
        # An existing contact is left as it is: an old contact without a
        # number gets one when its first document is issued.
        contact = super().save(commit=False)
        if self.hand_out_number and not contact.pk and not contact.customer_number.strip():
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
