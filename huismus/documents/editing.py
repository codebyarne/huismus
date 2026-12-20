# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Live totals for the draft editor (SPEC.md M8).

While the user types, the editor posts the unsaved form to the preview
endpoint, which shows totals computed here. They go through
compute_totals() like everything else (invariant 3); nothing is saved.
"""

from .totals import LineInput, Totals, TotalsLine, compute_totals, with_exempt_row


def preview_totals(
    formset, *, prices_include_vat: bool = False
) -> tuple[Totals, dict[str, int | None]]:
    """Totals for the lines as the editor shows them right now.

    Counted: every line form that is filled in, valid and not marked for
    deletion — the same lines saving would keep. Returns the totals and,
    per line form (by prefix), its line total in cents, or None for a line
    that isn't counted. `prices_include_vat`: the choice as the form
    shows it now (Document.prices_include_vat).

    An unbound formset (the page's first load) has nothing typed in yet:
    then the saved lines are what the editor shows, so those are counted.
    """
    lines = _counted_lines(formset)
    totals = compute_totals(
        (line for _prefix, line in lines), prices_include_vat=prices_include_vat
    )
    line_totals: dict[str, int | None] = {form.prefix: None for form in formset.forms}
    for (prefix, _line), cents in zip(lines, totals.line_totals_cents, strict=True):
        line_totals[prefix] = cents
    return totals, line_totals


def shown_tax_rows(formset, totals: Totals) -> list:
    """The VAT rows under the editor's totals: those of preview_totals(),
    with the exempt lines in a row of their own (totals.with_exempt_row)."""
    return with_exempt_row(totals.tax_per_rate, (line for _prefix, line in _counted_lines(formset)))


def _counted_lines(formset) -> list[tuple[str, TotalsLine]]:
    """(form prefix, line) of the lines preview_totals() counts: the saved
    lines on a first load, else the typed lines counted_forms() keeps."""
    if not formset.is_bound:
        return [(form.prefix, form.instance) for form in formset.forms if form.instance.pk]
    formset.is_valid()  # fills cleaned_data, which counted_forms() reads
    return [
        (
            form.prefix,
            LineInput(
                quantity=data["quantity"],
                unit_price_cents=data["unit_price_cents"],
                tax_rate_bp=data["tax_rate_bp"],
                vat_exempt=bool(data.get("vat_exempt")),
            ),
        )
        for form, data in counted_forms(formset)
    ]


def line_place(order, index):
    """Where a line stands: its ORDER value (issue #428), else its place
    in the form. The index breaks ties."""
    try:
        return (int(order), index)
    except (TypeError, ValueError):
        return (index + 1, index)


def lines_in_order(formset):
    """The line forms in the order the editor shows them. Saving uses the
    same order, so what you see is what the PDF gets."""
    numbered = sorted(
        enumerate(formset.forms),
        key=lambda pair: line_place(pair[1]["ORDER"].value(), pair[0]),
    )
    return [form for _index, form in numbered]


def counted_forms(formset):
    """(form, cleaned_data) of every line form that is filled in, valid and
    not marked for deletion — the lines saving would keep. The one place
    that decides this, for the live totals and the PDF preview alike. The
    caller has called formset.is_valid() (the errors are shown by the page).
    In the order the editor shows them, so the PDF preview has it too."""
    for form in lines_in_order(formset):
        data = getattr(form, "cleaned_data", None) or {}
        is_blank_extra = not form.has_changed() and not form.instance.pk
        if is_blank_extra or form.errors or data.get("DELETE"):
            continue
        yield form, data
