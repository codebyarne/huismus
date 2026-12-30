# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
from decimal import Decimal

from django import forms
from django.core.files.uploadedfile import UploadedFile
from django.db import models
from django.db.models import Max
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from huismus.business.models import Settings
from huismus.core.forms import EuroCentsField, HTML5DateInput
from huismus.core.templatetags.money import money
from huismus.ledger import rgs

from . import payment
from .lines import ExpenseLineInput
from .models import (
    Expense,
    ExpenseCategory,
    ExpenseLine,
    Project,
    UsedFor,
    VatDeductionPercentage,
    VatRate,
)
from .receipts import stored_receipt, validate_receipt


class ExpenseForm(forms.ModelForm):
    """The expense itself; its amount is the sum of its lines
    (ExpenseLineFormSet, huismus/expenses/lines.py).

    The block Betaling (#398; product-owner agent 2026-12-18): already paid
    (with Privé betaald) or still to pay (with a due date). Without JS both
    fields show; Privé betaald with Nog te betalen is refused, as paying
    privately happens when you pay (expenses/payment.py, Betaald)."""

    PAID, TO_PAY = "betaald", "te_betalen"
    payment = forms.ChoiceField(
        label=_("Betaling"),
        choices=[(PAID, _("Al betaald")), (TO_PAY, _("Nog te betalen"))],
        widget=forms.RadioSelect,
        initial=PAID,
        # Not sent (a form from before #398): the expense stays as it is.
        required=False,
    )

    class Meta:
        model = Expense
        fields = ["date", "supplier", "description", "paid_privately", "due_date"]
        labels = {"paid_privately": _("Privé betaald"), "due_date": _("Vervaldatum")}
        help_texts = {
            "paid_privately": _(
                "Met je eigen geld, niet van de zakelijke rekening. Huismus zoekt er dan "
                "geen afschrijving bij."
            ),
            "due_date": _("Huismus zet hem bij Te doen als hij bijna vervalt."),
        }
        widgets = {
            "date": HTML5DateInput(),
            "due_date": HTML5DateInput(),
            "description": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, show_private=False, show_to_pay=False, on_bank_line=False, **kwargs):
        """`show_private`: the page offers Privé betaald (#160); bind_forms
        decides. Elsewhere (a photo, the AI connection) the field isn't there,
        so a posted value is ignored and the expense stays as it was.
        `show_to_pay`: the page offers the block Betaling (#398): never on a
        bank line, nor on a viewer (an expense on the road is paid).
        `on_bank_line`: the account of that line says whether it is private.

        With only a private account (Settings.only_private_account, M59) every
        expense that becomes paid here is private, on every page and way in:
        nothing to tick. An older paid expense keeps the tick until it is
        private, so the user can still put it right."""
        super().__init__(*args, **kwargs)
        # Read now: clean() sets `to_pay` on the instance.
        paid_before = self.instance.pk is not None and not self.instance.to_pay
        only_private = Settings.load().only_private_account
        self.becomes_private = only_private and not on_bank_line and not paid_before
        if self.becomes_private or (only_private and self.instance.paid_privately):
            show_private = False
        self.show_to_pay = show_to_pay
        if not show_to_pay:
            del self.fields["payment"]
            del self.fields["due_date"]
        elif self.instance.to_pay:
            self.initial["payment"] = self.TO_PAY
            # Paid privately belongs to its payment (Betaald), not to this
            # choice: the box under Al betaald starts empty.
            self.initial["paid_privately"] = False
        if not show_private:
            del self.fields["paid_privately"]

    def clean(self):
        """The block Betaling. What the expense becomes:

        was        chosen          becomes
        paid       Al betaald      paid; no due date (Privé betaald as ticked)
        paid       Nog te betalen  to pay, open; Privé betaald refused
        to pay     Al betaald      paid; no due date; its payments go
                                   (editing.save_expense)
        to pay     Nog te betalen  to pay; its payments stay (Betaald and
                                   Terugdraaien change them)

        Nothing chosen keeps what it was. Sets `instance.to_pay` before the
        model is checked; the page shows the card from the stored expense
        (views._expense_form), so an error doesn't show the choice as saved."""
        cleaned = super().clean()
        if not self.show_to_pay:
            self._set_private()
            return cleaned
        chosen = cleaned.get("payment")
        to_pay = chosen == self.TO_PAY if chosen else self.instance.to_pay
        if to_pay and cleaned.get("paid_privately"):
            self.add_error("paid_privately", _("Privé betaald hoort bij Al betaald."))
        # Set here, before the model is checked: a due date belongs to an
        # expense still to pay (Expense.Meta.constraints).
        self.instance.to_pay = to_pay
        if not to_pay:
            cleaned["due_date"] = None
        self._set_private()
        return cleaned

    def _set_private(self):
        """Only a private account: private once it is paid. Still to pay
        gets it with its payment (PaidForm)."""
        if self.becomes_private:
            self.instance.paid_privately = not self.instance.to_pay


def _used_for_help(line) -> str:
    """The help under "Voor welk werk?": by the revenue, or by the own
    percentage of the expense's year (this year for a new expense)."""
    year = line.expense.date.year if line.pk else timezone.localdate().year
    if VatDeductionPercentage.objects.filter(year=year).exists():
        return _("Bij allebei trekt Huismus een deel van de btw af, naar je eigen percentage.")
    return _("Bij allebei trekt Huismus een deel van de btw af, naar je omzet.")


class ProjectChoiceField(forms.ModelChoiceField):
    """A project in the list of a line: an archived one, only there for the
    line that has it, says so."""

    def label_from_instance(self, obj):
        if obj.archived:
            return _("%(name)s (gearchiveerd)") % {"name": obj.name}
        return obj.name


def project_field(line, kept=()) -> ProjectChoiceField | None:
    """The field Project of a line, an expense line (#234) or a document
    line (#550): only when there is an active project, or the line already
    has one (product-owner agent 2026-12-20). It offers
    and takes the active projects and the line's own, archived ones last;
    `kept`: archived projects a new line may keep, when the AI connection
    replaces the lines (huismus/expenses/adding.py, change_expense)."""
    keep = [project.pk for project in kept]
    if line.project_id:
        keep.append(line.project_id)
    offered = Project.objects.filter(models.Q(archived=False) | models.Q(pk__in=keep))
    if not offered.exists():
        return None
    field = ProjectChoiceField(
        queryset=offered.order_by("archived", "sort_order", "name"),
        label=_("Project"),
        empty_label=_("Geen project"),
        initial=line.project_id,
        required=False,
        widget=forms.Select(attrs={"class": "select"}),
    )
    return field


class ExpenseLineForm(forms.ModelForm):
    """One line. A category that isn't there yet can be made on the spot
    (owner, 2026-11-20): its name is typed in new_category. With JS the
    list and that field are one field to type in (app.js, the combobox);
    without JS they are a list and a field under it. A name wins over the
    list. The category is made when the expense is saved
    (category_to_save), never by a form with an error."""

    new_category = forms.CharField(
        label=_("nieuwe categorie"),
        required=False,
        max_length=ExpenseCategory._meta.get_field("name").max_length,
    )
    amount_cents = EuroCentsField(label=_("bedrag"))
    vat_info_cents = EuroCentsField(label=_("btw ter info"), required=False)

    class Meta:
        model = ExpenseLine
        fields = [
            "description",
            "category",
            "new_category",
            "amount_cents",
            "vat_info_cents",
            "vat_rate",
        ]
        widgets = {"description": forms.TextInput()}

    def __init__(self, *args, kept_projects=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].empty_label = _("Geen categorie")
        # expenses/_category_field.html draws these two itself.
        self.fields["category"].widget.attrs.update(
            {"class": "select", "data-combobox": _("Kies of typ")}
        )
        self.fields["new_category"].widget.attrs.update(
            {
                "class": "input",
                "data-combobox-new": "",
                "placeholder": _("Of typ een nieuwe categorie"),
                "aria-label": _("Nieuwe categorie"),
            }
        )
        project = project_field(self.instance, kept_projects)
        if project is not None:
            self.fields["project"] = project
        settings = Settings.load()
        if settings.no_vat:
            # Under the KOR, or without VAT for another reason (issue #53),
            # the rate is not asked; a stored one stays
            # (rate_to_save takes it from the line).
            del self.fields["vat_rate"]
            return
        # Which work the line is for (#282): with exempt work, or on a line
        # that already says something else than work with VAT (the data
        # wins over the setting).
        if settings.vat_mixed or self.instance.used_for != UsedFor.TAXED:
            self.fields["used_for"] = forms.ChoiceField(
                label=_("Voor welk werk?"),
                choices=UsedFor.choices,
                initial=self.instance.used_for,
                help_text=_used_for_help(self.instance),
                # Not sent (a form from before #282): the line keeps its choice.
                required=False,
            )
        # Without the KOR every line needs its VAT, € 0,00 included
        # (decision of the owner, 2026-11-05), and its rate, with no preset
        # choice (SPEC.md M21). The amount stays gross (CLAUDE.md, hard
        # rule 7); the VAT is what the user enters, never computed.
        vat = self.fields["vat_info_cents"]
        # Not "ter info" (#96). Its help is the note under the lines
        # (expenses/_fields.html), once rather than under every line.
        vat.label = _("btw")
        vat.required = True
        vat.error_messages["required"] = _("Vul het btw-bedrag in. Geen btw betaald? Vul dan 0 in.")
        rate = self.fields["vat_rate"]
        rate.required = True
        rate.choices = [("", _("Kies…")), *VatRate.choices]
        rate.error_messages["required"] = _("Kies het btw-tarief.")

    def clean(self):
        cleaned = super().clean()
        vat = cleaned.get("vat_info_cents")
        if cleaned.get("vat_rate") == VatRate.ZERO and vat:
            self.add_error("vat_info_cents", _("Bij 0% of geen btw is het btw-bedrag € 0,00."))
        # A name typed wins over the list. One that is there already,
        # whatever its capitals, is that category.
        name = " ".join(cleaned.get("new_category", "").split())
        cleaned["new_category"] = ""
        if name:
            cleaned["category"] = ExpenseCategory.objects.filter(name__iexact=name).first()
            if cleaned["category"] is None:
                cleaned["new_category"] = name
        return cleaned

    def category_to_save(self) -> ExpenseCategory | None:
        """The category chosen, or the new one, made here: call this only
        inside the transaction that saves the expense. Two lines with the
        same new name get one category."""
        name = self.cleaned_data.get("new_category")
        if not name:
            return self.cleaned_data.get("category")
        existing = ExpenseCategory.objects.filter(name__iexact=name).first()
        return existing or ExpenseCategory.at_the_bottom(name)

    def rate_to_save(self) -> str:
        """The rate to save: the one chosen, or under the KOR the one the
        line already had."""
        if "vat_rate" in self.fields:
            return self.cleaned_data.get("vat_rate", "")
        return self.instance.vat_rate if self.instance.pk else ""

    def used_for_to_save(self) -> str:
        """Which work the line is for (SPEC.md M52): the choice, or where the
        form doesn't ask or get it (the KOR, no exempt work, an older form)
        what the line had; a new line is for work with VAT (the model's
        default)."""
        return self.cleaned_data.get("used_for") or self.instance.used_for

    def project_to_save(self) -> Project | None:
        """The project chosen, "Geen project" included; where the form
        doesn't ask for it or doesn't get it (an app or a page from before
        #234) what the line had, so no way of editing loses it."""
        if "project" in self.fields and self.add_prefix("project") in self.data:
            return self.cleaned_data.get("project")
        return self.instance.project if self.instance.pk else None


class BaseExpenseLineFormSet(forms.BaseInlineFormSet):
    def clean(self):
        super().clean()
        # Not line_inputs(): that makes a new category, and this is checking.
        if not any(self.errors) and not self._filled_forms():
            raise forms.ValidationError(_("Vul minstens één regel in met een bedrag."))
        if not any(self.errors):
            self._check_paid_part()
        self._check_investments()

    def _check_investments(self):
        """A line of an investment (#124) isn't deleted or emptied while
        it is one (product-owner agent 2026-12-19): "Geen investering meer"
        first."""
        filled = self._filled_forms()
        for form in self.forms:
            if form.instance.pk and form.instance.asset_id and form not in filled:
                raise forms.ValidationError(
                    _("Hier hoort een investering bij. Klik eerst op Geen investering meer.")
                )

    def _check_paid_part(self):
        """Still to pay with payments (#398, part 2): never below what was
        paid (product-owner agent 2026-12-19). ExpenseForm.clean set
        `to_pay` on the instance before this runs."""
        expense = self.instance
        if expense.pk is None or not expense.to_pay:
            return
        total = sum(form.cleaned_data["amount_cents"] for form in self._filled_forms())
        paid = payment.refused_amount_change(expense, total)
        if paid is not None:
            raise forms.ValidationError(
                _("Er is al %(amount)s betaald. Draai eerst een betaling terug."),
                params={"amount": money(paid)},
            )

    def saved_line_ids(self) -> list[int | None]:
        """Per line that save_lines() saves, in its order, the id the line
        had (None for a new one): line_inputs() and this read the same
        forms in the same order."""
        return [form.instance.pk for form in self._filled_forms()]

    def _filled_forms(self) -> list:
        """Every filled-in line not marked to delete. The empty line to fill
        in is left out (Django leaves its cleaned_data empty)."""
        return [
            form for form in self.forms if form.cleaned_data and not form.cleaned_data.get("DELETE")
        ]

    def counted(self) -> list[tuple[int, int | None, str, str]]:
        """What of the lines counts in a VAT return: gross, VAT, rate and
        which work per line, in a fixed order (reports.filing.counted)."""
        from huismus.reports.filing import line_order

        return sorted(
            (
                (
                    form.cleaned_data["amount_cents"],
                    form.cleaned_data.get("vat_info_cents"),
                    form.rate_to_save(),
                    form.used_for_to_save(),
                )
                for form in self._filled_forms()
            ),
            key=line_order,
        )

    def line_inputs(self) -> list[ExpenseLineInput]:
        """The lines to save. Makes a line's new category
        (ExpenseLineForm.category_to_save): call it where the expense is
        saved, inside that transaction."""
        return [
            ExpenseLineInput(
                description=form.cleaned_data.get("description", ""),
                amount_cents=form.cleaned_data["amount_cents"],
                vat_info_cents=form.cleaned_data.get("vat_info_cents"),
                category=form.category_to_save(),
                vat_rate=form.rate_to_save(),
                asset_id=form.instance.asset_id if form.instance.pk else None,
                used_for=form.used_for_to_save(),
                project=form.project_to_save(),
            )
            for form in self._filled_forms()
        ]


# A new expense starts with one line (min_num), an existing one shows its
# lines and no empty one. "Regel toevoegen" adds one: with JS on the spot
# (app.js), without JS by saving and coming back with an empty line
# (views._expense_form, ExpenseLineFormSetWithEmptyLine).
ExpenseLineFormSet = forms.inlineformset_factory(
    Expense,
    ExpenseLine,
    form=ExpenseLineForm,
    formset=BaseExpenseLineFormSet,
    extra=0,
    min_num=1,
    can_delete=True,
)


class ExpenseLineFormSetWithEmptyLine(ExpenseLineFormSet):
    extra = 1


class ExpenseCategoryForm(forms.ModelForm):
    # The RGS code of its account (issue #397): a closed list, the empty
    # choice is Huismus's suggestion for the name (huismus.ledger.rgs).
    rgs_code = forms.ChoiceField(
        label=_("Soort kosten"),
        required=False,
        help_text=_(
            "Huismus stelt er een voor bij de naam. Je boekhouder ziet de RGS-code in de auditfile."
        ),
    )

    class Meta:
        model = ExpenseCategory
        fields = ["name", "rgs_code"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["rgs_code"].choices = rgs.choices(self.instance.name or "")

    @property
    def suggested_rgs_code(self) -> str:
        """The code of the empty choice: Huismus's suggestion for the name."""
        return rgs.suggest(self.instance.name or "")

    @property
    def current_rgs_code(self) -> str:
        """The code of what the list shows now, shown small under it."""
        return self["rgs_code"].value() or self.suggested_rgs_code

    def save(self, commit=True):
        """A new category goes to the bottom; its place changes by dragging
        or with the arrows on Categorieën (issue #427), not here."""
        if self.instance.pk is None:
            last = ExpenseCategory.objects.aggregate(Max("sort_order"))["sort_order__max"]
            self.instance.sort_order = 0 if last is None else last + 1
        return super().save(commit)


class ReceiptUploadForm(forms.Form):
    file = forms.FileField(
        label=_("bonnetje"), error_messages={"required": _("Kies eerst een bonnetje.")}
    )

    def clean_file(self):
        uploaded = self.cleaned_data["file"]
        if isinstance(uploaded, UploadedFile):
            validate_receipt(uploaded)
            return stored_receipt(uploaded)
        return uploaded


class NewExpenseReceiptForm(ReceiptUploadForm):
    """The optional receipt in the form for a new expense, so it needn't
    wait until the expense is saved (views._expense_form)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, prefix="receipt", **kwargs)
        self.fields["file"].required = False


class PaidForm(forms.Form):
    """Betaald (#398): how much, the day, and whether it was the owner's own
    money. The amount starts at what is open; less leaves the rest open
    (part 2). `open_cents`: what is open on the expense now."""

    amount_cents = EuroCentsField(
        label=_("Bedrag"), help_text=_("Minder dan wat openstaat? Dan blijft de rest open.")
    )
    paid_on = forms.DateField(label=_("Betaald op"), widget=HTML5DateInput())
    privately = forms.BooleanField(
        label=_("Privé betaald"),
        required=False,
        help_text=_("Met je eigen geld, niet van de zakelijke rekening."),
    )

    def __init__(self, *args, open_cents: int, **kwargs):
        super().__init__(*args, **kwargs)
        self.open_cents = open_cents
        self.fields["amount_cents"].initial = open_cents
        # Only a private account (M59): always private, nothing to tick.
        self.only_private = Settings.load().only_private_account
        if self.only_private:
            del self.fields["privately"]

    def clean(self):
        cleaned = super().clean()
        if self.only_private:
            cleaned["privately"] = True
        return cleaned

    def clean_amount_cents(self):
        """Above zero and at most what is open: payment.mark_paid's rules,
        said where the user typed it (product-owner agent 2026-12-19)."""
        amount = self.cleaned_data["amount_cents"]
        try:
            payment.check_amount(self.open_cents, amount)
        except payment.PaymentRefused as refused:
            if refused.reason == payment.PaymentRefused.NOT_ABOVE_ZERO:
                raise forms.ValidationError(_("Vul een bedrag hoger dan nul in.")) from None
            raise forms.ValidationError(
                _("Er staat nog %(amount)s open."), params={"amount": money(self.open_cents)}
            ) from None
        return amount


class DeductionPercentageForm(forms.ModelForm):
    """One year of the own percentage for shared costs (#282, Instellingen →
    Btw): typed as a percentage with two decimals, stored in basis points
    (CLAUDE.md, hard rule 1)."""

    percent = forms.DecimalField(
        label=_("Aftrekbaar"),
        min_value=0,
        max_value=100,
        max_digits=5,
        decimal_places=2,
        localize=True,
    )

    class Meta:
        model = VatDeductionPercentage
        fields = ["year"]
        labels = {"year": _("Jaar")}
        widgets = {"year": forms.TextInput(attrs={"inputmode": "numeric"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["year"].localize = False
        self.fields["percent"].widget.attrs["inputmode"] = "decimal"
        if self.instance.pk:
            self.initial["percent"] = Decimal(self.instance.percent_bp) / 100

    def clean_year(self):
        year = self.cleaned_data["year"]
        if not 2000 <= year <= 2100:
            raise forms.ValidationError(_("Vul een jaar in, zoals 2026."))
        return year

    def save(self, commit=True):
        self.instance.percent_bp = int(self.cleaned_data["percent"] * 100)
        return super().save(commit=commit)


# Each year that has one, plus one empty row to add a year. A row with both
# fields empty is skipped; "Verwijderen" takes a year away.
DeductionPercentageFormSet = forms.modelformset_factory(
    VatDeductionPercentage,
    form=DeductionPercentageForm,
    extra=1,
    can_delete=True,
)
