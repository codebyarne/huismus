# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Everything Huismus does today, and the big steps that are still to come:
the one list behind the overview on the site's home page and the page Functies
(huismus/website/pages.py), so both always say the same.

FEATURES is what works now, per part of the app. COMING is what is still
missing next to a full bookkeeping package, all "Binnenkort verwacht" and never
a date (the owner, 2026-12-01: the important steps, not a count of every issue;
the open issues on GitHub hold the rest). The release PR moves what is finished
from COMING to FEATURES (CLAUDE.md, Releases).
"""

from dataclasses import dataclass

from django.utils.translation import gettext_lazy as _

from huismus.core.text import Text


@dataclass(frozen=True)
class Feature:
    name: Text
    text: Text = ""
    # The help topic that explains it (docs/hulp/<slug>.*.md).
    help: Text = ""


@dataclass(frozen=True)
class Group:
    name: Text
    # The anchor on Functies (#factureren).
    slug: str
    intro: Text
    items: tuple[Feature, ...]


FEATURES = (
    Group(
        _("Factureren"),
        "factureren",
        _(
            "Van offerte tot betaling. Een factuur krijgt pas een nummer als je hem "
            "uitgeeft, en daarna verandert hij niet meer."
        ),
        (
            Feature(_("Klanten"), _("Elk met een eigen betalingstermijn, als je dat wilt.")),
            Feature(
                _("Facturen en creditnota’s als pdf met je logo"),
                _(
                    "Een factuur krijgt een nummer als je hem uitgeeft. "
                    "Corrigeren doe je met een creditnota."
                ),
                "facturen",
            ),
            Feature(
                _("Offertes, met één klik naar een factuur"),
                _("Verzend een offerte en zet hem om als je klant ja zegt."),
                "offertes",
            ),
            Feature(
                _("Akkoord op een offerte per mail"),
                _("Je klant klikt op een link en stuurt de mail die al klaarstaat."),
                "offertes",
            ),
            Feature(
                _("Je eigen briefpapier"),
                _("Als pdf onder elke factuur, creditnota en offerte."),
                "facturen",
            ),
            Feature(
                _("Betalingen, ook in delen"),
                _("Op het overzicht zie je wat openstaat en wat te laat is."),
            ),
            Feature(
                _("Mailen via je eigen mail"),
                _("Vanuit Huismus, via je eigen Gmail of de mailserver van je domein."),
                "mailen",
            ),
            Feature(
                _("Betaalherinnering"),
                _("Bij een factuur die te laat is, met de factuur als bijlage."),
            ),
            Feature(_("Periodieke facturen"), _("Zoals elke maand dezelfde."), "facturen"),
            Feature(_("Uren bijhouden"), _("En daar een factuur van maken."), "uren"),
            Feature(_("Artikelen"), _("Vaste regels met prijs en btw-tarief."), "facturen"),
            Feature(
                _("E-factuur als bijlage"),
                _("Een factuur die het boekhoudpakket van je klant kan inlezen."),
                "facturen",
            ),
            Feature(
                _("Een betaallink op je factuur"),
                _("Je klant scant de QR-code en betaalt."),
                "facturen",
            ),
        ),
    ),
    Group(
        _("Uitgaven"),
        "uitgaven",
        _(
            "Elk bonnetje bij zijn uitgave. Maak een foto, zet hem in een map, en Huismus "
            "vult de uitgave alvast in."
        ),
        (
            Feature(
                _("Bonnetjes als foto of pdf"),
                _("Bij elke uitgave bewaar je het bonnetje."),
                "uitgaven",
            ),
            Feature(
                _("Bonnetjesmap, ook vanaf je telefoon"),
                _("Zet een foto in een map die meesynchroniseert. Huismus haalt hem op."),
                "bonnetjes",
            ),
            Feature(
                _("Bonnetjes laten lezen"),
                _("Een AI-dienst die jij kiest vult de uitgave alvast in. Jij kijkt na."),
                "bonnetjes",
            ),
            Feature(
                _("E-facturen van leveranciers"),
                _("Huismus vult de uitgave zelf in, tot op de cent."),
                "uitgaven",
            ),
            Feature(
                _("Uitgaven die je nog moet betalen"),
                _("Inkoopfacturen die openstaan, te laat zijn of betaald."),
                "uitgaven",
            ),
            Feature(
                _("Projecten"),
                _("Per opdracht zie je je omzet, je kosten en je winst."),
                "uitgaven",
            ),
            Feature(_("Categorieën"), _("Je deelt je kosten in zoals jij dat wilt.")),
            Feature(_("Kilometers"), _("Je ritten bij je administratie."), "kilometers"),
        ),
    ),
    Group(
        _("Btw, bank en jaar"),
        "btw",
        _(
            "Met of zonder KOR. Aan het eind van het kwartaal staan de bedragen per rubriek "
            "klaar om over te nemen."
        ),
        (
            Feature(
                _("Kleineondernemersregeling (KOR), met je grens in beeld"),
                _(
                    "Jouw KOR-tekst op elke factuur, en op het overzicht hoe ver je "
                    "van je grens bent."
                ),
                "kor-en-btw",
            ),
            Feature(
                _("Geen btw om een andere reden"),
                _("Voor werk dat vrijgesteld is van btw. Jouw tekst op elke factuur."),
                "kor-en-btw",
            ),
            Feature(
                _("Werk met en zonder btw door elkaar"),
                _("Per regel een tarief of vrijgesteld. Huismus verdeelt de btw van je kosten."),
                "kor-en-btw",
            ),
            Feature(
                _("Btw per regel, ook verlegd"),
                _(
                    "Op je facturen kies je per regel het tarief. "
                    "Van elk bonnetje leg je de btw vast."
                ),
                "kor-en-btw",
            ),
            Feature(
                _("Btw-aangifterapport per kwartaal"),
                _("De bedragen per rubriek, klaar om over te nemen. Huismus verstuurt zelf niets."),
                "kor-en-btw",
            ),
            Feature(
                _("Jaaroverzicht"),
                _("Je omzet, je kosten en wat je overhoudt, ook per kwartaal."),
            ),
            Feature(
                _("Je bankafschrift inlezen"),
                _(
                    "Je ziet welke factuur betaald is en welke uitgave bij een afschrijving "
                    "hoort. Zonder verbinding met je bank."
                ),
                "bankafschrift",
            ),
            Feature(
                _("Privé-opnames en -stortingen"),
                _("Wat je uit je zaak haalt of erin stopt, apart bijgehouden."),
                "bankafschrift",
            ),
            Feature(
                _("Investeringen en afschrijving"),
                _("Een laptop of een bus over een paar jaar afschrijven."),
                "uitgaven",
            ),
            Feature(_("Winst-en-verliesrekening"), _("Per jaar."), "boekhouder"),
        ),
    ),
    Group(
        _("Overstappen en bewaren"),
        "overstappen",
        _(
            "Neem al je jaren mee, met de pdf’s en de bonnetjes. En alles gaat er net zo "
            "makkelijk weer uit."
        ),
        (
            Feature(
                _("Import uit Moneybird met proefdraai"),
                _(
                    "Je klanten, facturen, offertes en uitgaven, met de pdf’s en de "
                    "bonnetjes. Tot op de cent nagerekend."
                ),
                "moneybird",
            ),
            Feature(
                _("Elke dag een back-up, naar een map, Dropbox of WebDAV"),
                _("Zolang Huismus open staat."),
                "back-ups",
            ),
            Feature(
                _("Export als CSV met pdf’s en bonnetjes"),
                _("Eén ZIP-bestand dat ook zonder Huismus opent."),
                "exporteren",
            ),
            Feature(
                _("Importeren uit andere pakketten en uit Excel"),
                _(
                    "Met het sjabloon, en een handleiding voor Rompslomp, Tellow, "
                    "e-Boekhouden.nl, Jortt, Exact Online, SnelStart, MoneyMonk en Excel."
                ),
                "overstappen",
            ),
            Feature(
                _("Auditfile voor je boekhouder"),
                _("Het bestand dat boekhoudpakketten van boekhouders inlezen."),
                "exporteren",
            ),
        ),
    ),
    Group(
        _("De app"),
        "app",
        _(
            "Een gewone app voor Mac en Windows, of op je eigen server. Dan werkt hij ook op "
            "je telefoon."
        ),
        (
            Feature(
                _("Mac en Windows, werkt zichzelf bij"),
                _("Downloaden, installeren, beginnen. Op Windows uit de Microsoft Store."),
                "desktop-app",
            ),
            Feature(
                _("Ook op een eigen server, en dan ook op je telefoon"),
                _("Met Docker, op een Raspberry Pi, een NAS of een VPS."),
                "docker",
            ),
            Feature(
                _("Op een tweede computer of server"),
                _(
                    "Een meekijker ziet de laatste stand en voegt onderweg toe. "
                    "Versleuteld, via je eigen cloud."
                ),
                "apparaten",
            ),
            Feature(
                _("Proberen met nepdata"),
                _("Een verzonnen administratie van negen jaar. Met één knop is hij weer leeg."),
                "beginnen",
            ),
            Feature(_("Nederlands en Engels"), _("De app en je facturen.")),
            Feature(
                _("AI-assistent koppelen"),
                _(
                    "ChatGPT, Claude of Gemini werkt met je administratie. Uitgeven of "
                    "mailen gebeurt pas als jij het goedkeurt."
                ),
                "ai-assistenten",
            ),
        ),
    ),
)

# The two big steps, shown large on Functies (the owner, 2026-12-01).
HIGHLIGHTS = (
    Feature(
        _("Meerdere administraties"),
        _(
            "Heb je meer dan één bedrijf, of houd je ook de boekhouding van je partner "
            "bij? Dan beheer je ze allemaal in één Huismus, elk met eigen nummers, btw "
            "en back-ups."
        ),
    ),
    Feature(
        _("Op al je apparaten"),
        _(
            "Een app voor je telefoon. En één administratie op je laptop, je telefoon en "
            "je andere computer, die tussen je apparaten meesynchroniseert. Versleuteld, "
            "dus niemand anders kan erin kijken."
        ),
    ),
)

# What still separates Huismus from a full bookkeeping package, in the order
# of the board.
COMING = (
    Feature(
        _("Bank- en kassaldo"),
        _("Het saldo in Huismus klopt met je bank en je kas, op elke dag."),
    ),
    Feature(
        _("Eigen vermogen"),
        _("Wat je in je zaak hebt zitten, over de jaren bijgehouden."),
    ),
    Feature(
        _("Jaarrekening: balans en winst-en-verliesrekening"),
        _("Je hele jaar op een rij: wat je bezit, wat je schuldig bent en wat je verdiende."),
    ),
    Feature(
        _("Overzicht voor je inkomstenbelasting"),
        _("De bedragen van je jaar, klaar om over te nemen."),
    ),
    Feature(
        _("Voor je accountant: kolommenbalans en grootboekkaart"),
        _("De overzichten waar een accountant mee werkt."),
    ),
    Feature(
        _("Overstappen midden in het jaar"),
        _("Begin met je beginstand en wat er nog openstaat."),
    ),
)

NEVER = (
    Feature(_("Salarissen")),
    Feature(_("Een webshop")),
    Feature(_("Belastingadvies")),
)


def counts() -> tuple[int, int]:
    """(how many work today, how many big steps are coming)."""
    now = sum(len(group.items) for group in FEATURES)
    return now, len(HIGHLIGHTS) + len(COMING)
