# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Veelgestelde vragen on the Huismus site: the questions people ask on
LinkedIn when the maker mentions Huismus, so one link answers them (the owner,
2026-12-07).

All of them are on their own page (website.pages, /vragen/); the home page
shows the ones in ON_HOME. The answers of "gratis" and "bv" are the owner's
own; every other claim is checked against the help (docs/hulp/) it links to.
The page's FAQPage data for search engines is built from these same texts, so
what a search engine shows can't drift from what the page says.

Each question has a fixed anchor (#faq-<slug>), in both languages, so a link
to one keeps working.
"""

from dataclasses import dataclass

from django.utils.translation import gettext_lazy as _

from huismus.core.text import Text

# Where an answer's "more" link goes: a help topic (its slug), or one of the
# site's own pages by name.
WHY = "why"
FEATURES = "features"


@dataclass(frozen=True)
class Question:
    slug: str
    question: Text
    answer: Text
    # A help topic's slug, or WHY or FEATURES.
    link: str
    link_text: Text
    # A heading on that help page, per language: {"nl": ..., "en": ...}.
    # The English help has its own anchors (docs/hulp/<topic>.en.md).
    anchors: dict[str, str] | None = None

    @property
    def anchor(self) -> str:
        return f"faq-{self.slug}"


QUESTIONS = (
    Question(
        "gratis",
        _("Waarom is Huismus gratis?"),
        _(
            "Huismus is een app die je op je eigen computer installeert. Hij draait niet "
            "in de cloud, dus er hoeven geen servers te draaien om Huismus in de lucht te "
            "houden. Je back-ups en bonnetjes laat je via je eigen cloud lopen, zoals "
            "Dropbox. Een centrale server van Huismus is er niet."
        ),
        WHY,
        _("Waarom Huismus bestaat"),
    ),
    Question(
        "stoppen",
        _("Wat gebeurt er met mijn administratie mocht Huismus ooit stoppen?"),
        _(
            "Je administratie staat op je eigen computer, en Huismus heeft geen account "
            "of server van de maker nodig. Met een export krijg je alles als "
            "CSV-bestanden, pdf’s, bonnetjes en een auditfile per jaar, en die open je ook "
            "zonder Huismus. De code staat openbaar op GitHub onder de AGPL-3.0, dus "
            "iedereen kan ermee verder."
        ),
        "exporteren",
        _("Zo maak je een export"),
    ),
    Question(
        "bv",
        _("Werkt Huismus voor een bv?"),
        _(
            "Huismus wil op termijn alle soorten bedrijven ondersteunen, maar dat gaat "
            "stap voor stap. Nu is Huismus gemaakt voor de eenmanszaak en de vof. Een bv "
            "met één directeur-eigenaar komt later, samen met de balans."
        ),
        FEATURES,
        _("Alle functies, ook wat nog komt"),
    ),
    Question(
        "bank",
        _("Is er een bankkoppeling?"),
        _(
            "Nee, Huismus maakt geen verbinding met je bank. Je downloadt bij je bank een "
            "afschrift (CAMT.053 of MT940) en leest dat in Huismus in. Huismus koppelt de "
            "betalingen dan aan je facturen en uitgaven, en wat zeker is, boekt hij zelf."
        ),
        "bankafschrift",
        _("Zo lees je een bankafschrift in"),
    ),
    Question(
        "btw",
        _("Doet Huismus mijn btw-aangifte?"),
        _(
            "Nee, de aangifte doe je zelf bij de Belastingdienst. Huismus zet per "
            "kwartaal, maand of jaar de bedragen per rubriek klaar, uit je facturen en "
            "uitgaven, zodat je ze kunt overnemen. Huismus verstuurt zelf niets."
        ),
        "kor-en-btw",
        _("Meer over de btw-aangifte"),
        {"nl": "#btw-aangifte", "en": "#vat-return"},
    ),
    Question(
        "boekhouder",
        _("Kan ik Huismus gebruiken samen met mijn boekhouder?"),
        _(
            "Ja. Je boekhouder logt niet zelf in, maar werkt met wat jij downloadt: een "
            "export met je facturen, uitgaven, pdf’s en bonnetjes, het jaaroverzicht en de "
            "winst-en-verliesrekening. Er zit ook een auditfile per jaar bij, die veel "
            "boekhoudprogramma’s in één keer inlezen."
        ),
        "boekhouder",
        _("Voor je boekhouder"),
    ),
    Question(
        "gegevens",
        _("Waar staat mijn data en wie kan erbij?"),
        _(
            "Je administratie staat op je eigen computer of je eigen server. Mailen, een "
            "back-up naar je eigen cloud en een AI-assistent staan uit tot jij ze aanzet. "
            "De maker krijgt je administratie niet te zien: er is geen account en geen "
            "server van Huismus."
        ),
        "gegevens",
        _("Wat er met je gegevens gebeurt"),
    ),
)

# The home page shows these, in this order; "Alle vragen" goes to the rest.
ON_HOME = ("gratis", "stoppen", "bank", "gegevens")
