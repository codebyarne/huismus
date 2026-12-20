# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Beginning on your phone (issue #74, step 6e; design
docs/design/ronde-74-telefoon/, T01 to T08).

On the phone, the app for iPhone and iPad: "Nog niet, hier beginnen" on
K00 begins without a main device (devices.identity.begin_here), with a
few welcome questions (T02). From then on it is a viewer without a copy:
what you add stays on the phone ("Alleen op dit apparaat") until you link
it, and "Zet Huismus op je computer" (T05) says how.

On the computer: "Ik ben op mijn telefoon begonnen" (T06) makes it the
main device through the steps of Apparaat toevoegen (H03 to H06), then
waits for the phone's answers (T08) and opens the welcome questions with
them filled in."""

from datetime import timedelta
from typing import cast

from django import forms
from django.conf import settings as django_settings
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import get_language
from django.utils.translation import gettext_lazy as _

from huismus.business.models import Settings
from huismus.core import help, site_urls
from huismus.overview import sample_data
from huismus.overview.onboarding import (
    VAT_KOR,
    VAT_LATER,
    VAT_MIXED,
    VAT_OTHER,
    VAT_YES,
    Round,
    WorkForm,
)

from . import drafts, identity, intake, outbox, sync
from .models import MAIN_LETTER, Device

SHOWS = (
    ("show_quotes", _("Offertes")),
    ("show_expenses", _("Uitgaven")),
    ("show_hours", _("Uren")),
    ("show_mileage", _("Kilometers")),
)


def vat_choice(settings: Settings) -> str:
    """The answer to the VAT question of Je werk these settings give, with
    "Weet ik nog niet", which no setting holds (outbox.answered_later)."""
    if settings.kor_enabled:
        return VAT_KOR
    if settings.vat_exempt:
        return VAT_OTHER
    if settings.vat_mixed:
        return VAT_MIXED
    return VAT_LATER if outbox.answered_later() else VAT_YES


# The VAT question of Je werk, with its answers and their translations.
WORK_VAT = cast(forms.ChoiceField, WorkForm.base_fields["vat"])


class BeginForm(forms.Form):
    """The welcome questions on the phone (T02): the name, the question
    about VAT of Je werk, and what you keep. Saved in the phone's own
    settings; they go to the computer when it is linked (outbox.link_begun)."""

    business_name = forms.CharField(label=_("Naam van je bedrijf"), max_length=200)
    vat = forms.ChoiceField(
        label=WORK_VAT.label,
        choices=WORK_VAT.choices,
        widget=forms.RadioSelect,
    )
    shows = forms.MultipleChoiceField(
        label=_("Wat houd je naast je facturen bij?"),
        choices=SHOWS,
        widget=forms.CheckboxSelectMultiple,
        required=False,
    )

    @classmethod
    def from_settings(cls, settings: Settings) -> "BeginForm":
        return cls(
            initial={
                "business_name": settings.business_name,
                "vat": vat_choice(settings),
                "shows": [name for name, _label in SHOWS if getattr(settings, name)],
            }
        )

    def save(self, settings: Settings) -> None:
        from huismus.business.forms import DEFAULT_KOR_TEXT, apply_vat_choice

        data = self.cleaned_data
        settings.business_name = data["business_name"].strip()
        apply_vat_choice(settings, data["vat"])
        if settings.kor_enabled and not settings.kor_text.strip():
            settings.kor_text = str(DEFAULT_KOR_TEXT)
        for name, _label in SHOWS:
            setattr(settings, name, name in data["shows"])
        settings.save()
        outbox.set_answered_later(data["vat"] == VAT_LATER)


def _may_begin() -> bool:
    """The app's first start (K00 in the app), or a phone that began."""
    if not django_settings.IOS:
        # Only the app: never because it makes no files (6f will make PDFs
        # on the iPhone, and it stays a viewer).
        return False
    if identity.has_begun():
        return True
    return not identity.is_viewer() and sample_data.is_empty()


@login_required
def begin(request):
    """T02: the welcome questions on the phone. The first Opslaan begins
    on the phone; later, until it is linked, they can be changed."""
    if not _may_begin():
        if not django_settings.IOS:
            raise Http404
        return redirect("home")
    settings = Settings.load()
    if request.method == "POST":
        form = BeginForm(request.POST)
        if form.is_valid():
            if not identity.has_begun():
                identity.begin_here()
                # Drafts made here keep their address when the first copy
                # comes in (drafts.lift_ids).
                drafts.lift_ids()
            form.save(settings)
            return redirect("home")
    else:
        form = BeginForm.from_settings(settings)
    return render(
        request,
        "devices/begin.html",
        {
            "form": form,
            "first": not identity.has_begun(),
            "kor_help_url": help.url("kor-en-btw"),
        },
    )


def install_link(language: str | None) -> str:
    """The page of the site where you download Huismus for your computer."""
    language = "en" if (language or "")[:2] == "en" else "nl"
    return f"https://{site_urls.DOMAIN}{site_urls.install_url(language)}"


@login_required
def to_computer(request):
    """T05: Zet Huismus op je computer, with the link to send to it."""
    if not identity.has_begun():
        return redirect("home")
    return render(
        request, "devices/to_computer.html", {"install_link": install_link(get_language())}
    )


def begun_settings(request):
    """Instellingen on a phone that began (T09): Apparaten says it is only
    here and leads to T05; "Je antwoorden" until it is linked; the
    language; the version of the app. Called from business.views.overview,
    which has login_required."""
    from huismus.core import updates

    settings = Settings.load()
    vat = dict(WORK_VAT.choices)[vat_choice(settings)]
    shows = [str(label) for name, label in SHOWS if getattr(settings, name)]
    return render(
        request,
        "devices/begun_settings.html",
        {
            "business_name": settings.business_name,
            "vat": vat,
            "shows": shows,
            "version": updates.current_version(),
        },
    )


# How long T08 waits for the phone's answers before "Zonder antwoorden verder".
WAIT_FOR_ANSWERS = timedelta(minutes=2)
FROM_PHONE = "devices_from_phone"
# The welcome questions here say they were filled in from the app (T08).
FILLED_FROM_APP = "devices_filled_from_app"


def _linked_phone() -> Device | None:
    """The phone that began: the device linked last. Was that another one,
    without answers, T08 says after two minutes they aren't there and offers
    "Zonder antwoorden verder"."""
    return _newest_device()


def _newest_device() -> Device | None:
    return (
        Device.objects.exclude(letter=MAIN_LETTER)
        .filter(unlinked_at=None)
        .order_by("-linked_at")
        .first()
    )


@login_required
def from_phone(request):
    """T06 to T08 on the computer. Without a linked device yet: Apparaat
    toevoegen (H03 to H06), which comes back here once the phone is
    linked (views.link_status). Then: wait for its answers, and on to the
    welcome questions with them filled in."""
    if identity.is_viewer():
        return redirect("home")
    phone = _linked_phone()
    if phone is None:
        if not sample_data.is_empty() and not request.session.get(FROM_PHONE):
            return redirect("home")
        request.session[FROM_PHONE] = True
        return redirect("devices:add")
    welcome = intake.welcome_from(phone.letter)
    if welcome is not None:
        request.session.pop(FROM_PHONE, None)
        request.session[FILLED_FROM_APP] = welcome.detail == intake.FILLED
        target = Round(kor_later=bool(welcome.summary.get("later"))).url("bedrijf")
        return redirect_htmx(request, target)
    if not sync.busy():
        # One round at a time (sync.busy), at most once per look of the page
        # (every 5 seconds): it takes in the phone's items first.
        sync.run_in_background(sync.main_round)
    late = timezone.now() - phone.linked_at > WAIT_FOR_ANSWERS
    template = (
        "devices/_from_phone_status.html"
        if request.headers.get("HX-Request")
        else ("devices/from_phone.html")
    )
    return render(
        request,
        template,
        {"phone": phone, "late": late, "onboarding_url": reverse("onboarding_start")},
    )


def redirect_htmx(request, url: str):
    """A redirect, also for htmx's look every few seconds (HX-Redirect)."""
    if request.headers.get("HX-Request"):
        response = HttpResponse(status=204)
        response["HX-Redirect"] = url
        return response
    return redirect(url)


def came_from_phone(request) -> bool:
    """For views.link_status: after linking, to T08 instead of Apparaten."""
    return bool(request.session.get(FROM_PHONE)) and not django_settings.IOS
