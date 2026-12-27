# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.text import capfirst
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_POST

from huismus.core import help, updates
from huismus.core.appearance import theme_of
from huismus.devices.series import series_rows
from huismus.documents.numbering import NumberingError, next_numbers_if_issued_today
from huismus.expenses.forms import DeductionPercentageFormSet

from . import letterhead, smtp, terms, topics
from .forms import (
    MAIL_TEXT_FIELDS,
    MAIL_TEXT_HELP,
    MAIL_TEXT_PARTS,
    MAIL_TEXT_TITLES,
    SettingsPartForm,
    vat_choice_of,
)
from .models import Settings

# The slug of Instellingen → Btw (it began as the page of the KOR), and the
# prefix of its rows with the own percentage per year (#282).
VAT_TOPIC, PERCENTAGES = "kor", "eigen"


def _mail_text_blocks(form):
    """The mail texts for the template: one foldable block per kind of
    document, with a subject and a text per language. A block with an error
    in it starts open. The label on the screen is the part alone, not
    field.label ("Factuur: onderwerp …"), which is for the error summary."""
    blocks = {}
    for kind, part, language, name in MAIL_TEXT_FIELDS:
        block = blocks.setdefault(
            kind,
            {
                "title": MAIL_TEXT_TITLES[kind],
                "help": MAIL_TEXT_HELP.get(kind, ""),
                "fields": [],
                "has_errors": False,
            },
        )
        block["fields"].append((form[name], capfirst(MAIL_TEXT_PARTS[part, language])))
        block["has_errors"] |= bool(form[name].errors)
    return list(blocks.values())


@login_required
def overview(request):
    from huismus.devices import identity as device_identity

    if device_identity.is_viewer():
        return _viewer_settings(request)
    cards = topics.cards(Settings.load(), theme=theme_of(request.user))
    return render(request, "business/overview.html", {"groups": topics.grouped(cards)})


def _viewer_settings(request):
    """Instellingen on a viewer (issue #74, design K10): this device and its
    language; the rest is the main device's."""
    from huismus.devices import drafts
    from huismus.devices import identity as device_identity
    from huismus.devices import state as device_state
    from huismus.devices.models import Device
    from huismus.devices.places import place_label, relink_url
    from huismus.devices.viewer_views import default_name

    if device_identity.has_begun():
        # Without a main device yet (issue #74, step 6e; design T09).
        from huismus.devices.begin_views import begun_settings

        return begun_settings(request)
    state = device_state.load()
    letter = device_identity.this_device_letter()
    device = Device.objects.filter(letter=letter).first()
    return render(
        request,
        "devices/viewer_settings.html",
        {
            "letter": letter,
            "name": device.name if device else default_name(),
            "main_name": state.main_name,
            "place_label": place_label(state.place),
            "relink_url": relink_url(state.place),
            "drafts": drafts.drafts_here(),
            "version": updates.current_version(),
        },
    )


@login_required
def topic_page(request, slug):
    topic = topics.BY_SLUG.get(slug)
    if topic is None:
        raise Http404
    instance = Settings.load()

    # Instellingen → Btw also holds the own percentage per year for shared
    # costs (#282): rows of their own, saved with the settings.
    percentages = None
    if request.method == "POST":
        vat_before = vat_choice_of(instance)
        form = SettingsPartForm(request.POST, request.FILES, instance=instance, fields=topic.fields)
        # Without the rows (a form from before #282) the years stay as they are.
        if slug == VAT_TOPIC and f"{PERCENTAGES}-TOTAL_FORMS" in request.POST:
            percentages = DeductionPercentageFormSet(request.POST, prefix=PERCENTAGES)
        if form.is_valid() and (percentages is None or percentages.is_valid()):
            try:
                with transaction.atomic():
                    form.save()
                    if percentages is not None:
                        percentages.save()
            except NumberingError as error:
                form.add_error(None, str(error))
            else:
                if vat_choice_of(instance) != vat_before:
                    messages.success(
                        request,
                        _(
                            "Opgeslagen. Dit geldt voor wat je vanaf nu uitgeeft. "
                            "Facturen die je al uitgaf, blijven zoals ze zijn."
                        ),
                    )
                else:
                    messages.success(request, _("Instellingen opgeslagen."))
                return redirect("business:topic", slug=slug)
    else:
        form = SettingsPartForm(instance=instance, fields=topic.fields)
    if slug == VAT_TOPIC and percentages is None:
        percentages = DeductionPercentageFormSet(prefix=PERCENTAGES)

    context = {"form": form, "settings": instance, "topic": topic, "percentages": percentages}
    if slug == "facturen":
        # "Volgende als je vandaag uitgeeft: ..." under the number formats,
        # from the saved settings.
        # A rejected form has already changed instance; load it afresh.
        saved = Settings.load()
        next_numbers = next_numbers_if_issued_today(saved)
        context["next_invoice_number"] = next_numbers["invoice"]
        context["next_quote_number"] = next_numbers["quote"]
        # "Reeksen per apparaat" (issue #74), once there is another device.
        context["series_rows"] = series_rows(saved)
    elif slug == "huisstijl":
        context["letterhead"] = letterhead.current(instance)
    elif slug == "mailen":
        context["smtp_password_set"] = bool(smtp.password())
        context["smtp_configured"] = smtp.is_configured(instance)
        context["smtp_sender"] = smtp.sender(instance)
        context["mail_text_blocks"] = _mail_text_blocks(form)
        context["help_url"] = help.url("mailen")
        context["terms"] = terms.current(instance)
    return render(request, "business/topic.html", context)


@login_required
@require_POST
def test_mail(request):
    business = Settings.load()
    if not smtp.is_configured(business):
        messages.error(request, _("Mailen is nog niet ingesteld."))
    else:
        try:
            smtp.send_test_mail(business)
        except smtp.SEND_ERRORS as error:
            # The plain sentence, and on a second line the technical text,
            # which the toast shows small (core/_toasts.html, "has-detail").
            technical = smtp.describe_error(error)
            messages.error(
                request,
                _("De testmail is niet verstuurd. %(sentence)s")
                % {"sentence": smtp.plain_error(technical)}
                + "\n"
                + technical,
                extra_tags="has-detail",
            )
        else:
            messages.success(
                request,
                _("Testmail verstuurd naar %(address)s.") % {"address": smtp.sender(business)},
            )
    return redirect("business:topic", slug="mailen")
