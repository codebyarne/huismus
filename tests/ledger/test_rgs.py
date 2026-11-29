# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The RGS code of an expense category (issue #397, part 2): the user's
choice from a closed list, else Huismus's suggestion from the name."""

import re
from pathlib import Path

import pytest
from lxml import etree

from huismus.core import xaf
from huismus.core.demo_history import CATEGORIES
from huismus.expenses.models import ExpenseCategory
from huismus.ledger import rgs
from huismus.ledger.accounts import KIND_BY_GROUP, Kind, category_account, chart, kind_of

pytestmark = pytest.mark.django_db

DOCS = Path(__file__).parents[2] / "docs" / "rgs.md"


NAMES = [
    # The demo history's categories (huismus/core/demo_history.py).
    ("Software", "WBedKanSof"),
    ("Hosting", "WBedVkkWeb"),
    ("Reiskosten", "WBedVkkRev"),
    ("Kantoor", "WBedKanKan"),
    ("Telefoon en internet", "WBedKanTef"),
    ("Hardware", "WBedKanKoa"),
    ("Opleiding en vakliteratuur", "WBedKanVak"),
    # The messy demo's, and Moneybird's own (tests/fixtures/moneybird-example-data).
    ("Representatie, relatiegeschenken en zakelijke etentjes met klanten", "WBedVkkRel"),
    ("Ongecategoriseerde uitgaven", "WBedAlkOal"),
    # Names people use.
    ("Telefoonkosten", "WBedKanTef"),
    ("Abonnementen", "WBedKanSof"),
    ("Treinreizen", "WBedVkkRev"),
    ("Autoverzekering", "WBedAutAsa"),
    ("Bedrijfsverzekeringen", "WBedAssOva"),
    ("Smartphone", "WBedKanTef"),
    ("Telefoonabonnement", "WBedKanTef"),
    ("Softwareabonnement", "WBedKanSof"),
    ("Parkeerkosten", "WBedAutPar"),
    ("Gastcollege", "WBedAlkOal"),
    ("Automobielkosten", "WBedAutOak"),
    ("Reizen", "WBedVkkRev"),
    ("OV", "WBedVkkRev"),
    ("Overige kosten", "WBedAlkOal"),
    ("Brandstof", "WBedAutBra"),
    ("Auto", "WBedAutOak"),
    ("Automatisering", "WBedKanKoa"),
    ("Marketing", "WBedVkkRea"),
    ("Website en domein", "WBedVkkWeb"),
    ("Lunch met klanten", "WBedVkkRep"),
    ("Eten", "WBedVkkRep"),
    ("Etentjes", "WBedAlkOal"),
    ("Postzegels", "WBedKanPor"),
    ("Post", "WBedKanPor"),
    ("Boeken", "WBedKanVak"),
    ("Boekhouder", "WBedAeaAea"),
    ("Accountant", "WBedAeaAea"),
    ("Juridisch advies", "WBedAeaAej"),
    ("Bedrijfsaansprakelijkheidsverzekering", "WBedAssBea"),
    ("Aansprakelijkheidsverzekering", "WBedAssBea"),
    ("Verzekeringen", "WBedAssOva"),
    ("Cursussen", "WBedOvpOpk"),
    ("Bankkosten", "WBedAdlBan"),
    ("Huur werkplek", "WBedHuiBeh"),
    ("Gas en licht", "WBedHuiGwe"),
    ("Gasten", "WBedAlkOal"),
    ("Lidmaatschap vakbond", "WBedKanCea"),
    ("Inkoop", "WKprInh"),
    ("Onderaannemers", "WKprKuw"),
    # English names.
    ("Phone", "WBedKanTef"),
    ("Travel", "WBedVkkRev"),
    ("Train tickets", "WBedVkkRev"),
    ("Training", "WBedOvpOpk"),
    ("Car", "WBedAutOak"),
    ("Office supplies", "WBedKanKan"),
    ("Insurance", "WBedAssOva"),
    ("Liability insurance", "WBedAssBea"),
    ("Rent", "WBedHuiBeh"),
    ("Materials", "WKprInh"),
    ("", "WBedAlkOal"),
]


@pytest.mark.parametrize("name, code", NAMES)
def test_huismus_suggests_a_code_from_the_name(name, code):
    assert rgs.suggest(name) == code


def test_every_demo_category_is_in_the_list_above():
    assert set(CATEGORIES) <= {name for name, _code in NAMES}


def test_every_code_huismus_gives_has_a_kind():
    for code in rgs.COST_CODES:
        assert kind_of(code) in (Kind.COSTS, Kind.COST_OF_SALES), code
    for code, _words in rgs.RULES:
        assert code in rgs.COST_CODES


def test_the_codes_are_those_in_rgs_3_8_for_an_eenmanszaak():
    """docs/rgs.md, section 6, copies the sheet; the code copies the docs."""
    section = DOCS.read_text().split("## 6.")[1]
    rows = dict(re.findall(r"^\| (W\w+) \| ([^|]+?) \| \d+ \|$", section, re.M))

    assert rows == rgs.COST_CODES
    rules = re.findall(r"^\| ([^|]+?) \| (W\w+) \|$", section, re.M)
    assert [(code, words) for words, code in rules] == rgs.RULES
    assert {code[:4] for code in rows} <= set(KIND_BY_GROUP)


def test_a_category_of_its_own_keeps_its_code():
    category = ExpenseCategory.objects.create(name="Telefoon", rgs_code="WBedKanCea")

    assert rgs.code_of(category) == "WBedKanCea"


def test_without_a_code_of_its_own_the_suggestion_follows_the_name():
    category = ExpenseCategory.objects.create(name="Telefoon")
    assert rgs.code_of(category) == "WBedKanTef"

    category.name = "Reizen"

    assert rgs.code_of(category) == "WBedVkkRev"


def test_the_choices_start_with_the_suggestion_then_go_by_description():
    choices = rgs.choices("Telefoon")

    assert choices[0] == ("", "Voorstel van Huismus: Telefoonkosten")
    assert ("WBedKanTef", "Telefoonkosten · WBedKanTef") in choices
    descriptions = [label for _code, label in choices[1:]]
    assert descriptions == sorted(descriptions, key=str.lower)
    assert len(choices) == len(rgs.COST_CODES) + 1


def test_the_chart_and_the_auditfile_carry_the_code():
    phone = ExpenseCategory.objects.create(name="Telefoon")
    own = ExpenseCategory.objects.create(name="Diversen", rgs_code="WBedKanCea")

    by_number = {account.number: account for account in chart()}
    assert by_number[category_account(phone)].rgs == "WBedKanTef"
    assert by_number[category_account(own)].rgs == "WBedKanCea"

    root = etree.fromstring(xaf.auditfile(2025))
    ns = {"x": xaf.NAMESPACE}
    codes = {
        account.findtext("x:accID", namespaces=ns): account.findtext("x:RGScode", namespaces=ns)
        for account in root.iterfind(".//x:ledgerAccount", ns)
    }
    assert codes[category_account(phone)] == "WBedKanTef"
    assert codes[category_account(own)] == "WBedKanCea"
