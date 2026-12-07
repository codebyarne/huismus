# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The e-invoice is written with the standard library (documents.ubl.to_bytes),
so the app for iPhone and iPad, without lxml, makes it too (issue #74, step
6f). It must be the file lxml wrote before, byte for byte: the same tree,
written by lxml, for each kind of invoice (product-owner agent 2026-12-07, 1).
This test stays as long as lxml is in the project."""

from datetime import date

import pytest
from lxml import etree

from huismus.documents import ubl
from huismus.documents.drafts import create_credit_note
from huismus.documents.issuing import issue
from huismus.documents.models import Document
from tests.documents.test_ubl import PDF, _contact, _issued, _line, _settings

pytestmark = pytest.mark.django_db


def _with_lxml(root: ubl.Element) -> bytes:
    """The tree as lxml wrote it before step 6f: ElementMaker with these
    namespaces, tostring with a declaration, UTF-8 and pretty_print."""
    namespaces = {"cac": ubl.CAC, "cbc": ubl.CBC}
    default = root.attrib["xmlns"]

    def name(tag: str) -> str:
        prefix, _, local = tag.rpartition(":")
        return f"{{{namespaces[prefix] if prefix else default}}}{local}"

    def build(element, parent):
        made = etree.SubElement(parent, name(element.tag))
        fill(element, made)

    def fill(element, made):
        for key, value in element.attrib.items():
            if not key.startswith("xmlns"):
                made.set(key, value)
        if element.text is not None:
            made.text = element.text
        for child in element.children:
            build(child, made)

    tree = etree.Element(name(root.tag), nsmap={None: default, **namespaces})
    fill(root, tree)
    return etree.tostring(tree, xml_declaration=True, encoding="UTF-8", pretty_print=True)


def _both(document, monkeypatch) -> tuple[bytes, bytes]:
    trees = []
    original = ubl.to_bytes

    def keep(root):
        trees.append(root)
        return original(root)

    monkeypatch.setattr(ubl, "to_bytes", keep)
    ours = ubl.render_ubl(document, pdf=PDF)
    return ours, _with_lxml(trees[0])


def _messy_name() -> str:
    # demo/messy.py's extremes: HTML and an ampersand in a name, quotes.
    return 'Bakkerij <b>"De Zon"</b> & Zn\'s'


def _invoices():
    """Each kind the PO agent named, made in the test database."""
    _settings()
    yield "met btw", _issued(_line(10000), _line(2550, 900, quantity="3", unit="uur"))
    yield "0% en btw verlegd", _issued(_line(10000, 0), _line(5000, 0, reverse=True))
    yield (
        "verlegd naar de EU",
        _issued(
            _line(10000, 0, reverse=True),
            contact=_contact(
                country="BE",
                city="Antwerpen",
                postal_code="2000",
                kvk_number="",
                vat_number="BE0123456789",
            ),
            delivery_date=date(2026, 11, 2),
        ),
    )
    invoice = _issued(_line(10000), _line(5000, 900))
    yield "met een korting", _issued(_line(10000), _line(-1500, quantity="-1"))
    credit_note = create_credit_note(Document.objects.with_payment_totals().get(pk=invoice.pk))
    yield "creditnota", issue(credit_note)
    lines = [
        _line(123_456_789 + n, 2100, quantity="1.5", text=f"Regel {n}\nmet & en <tekens>")
        for n in range(40)
    ]
    yield "40 regels, miljoenen", _issued(*lines, contact=_contact(company_name=_messy_name()))
    _settings(kor_enabled=True)
    yield "KOR", _issued(_line(10000, 0))
    _settings(kor_enabled=False, vat_exempt=True)
    yield "geen btw", _issued(_line(10000, 0))


def test_the_e_invoice_is_the_file_lxml_wrote_byte_for_byte(monkeypatch):
    for name, document in _invoices():
        assert ubl.problem(document) is None, name
        ours, lxmls = _both(document, monkeypatch)
        assert ours == lxmls, name


def test_what_xml_cannot_hold_is_refused_as_lxml_does():
    with pytest.raises(ValueError):
        ubl.to_bytes(ubl.Element("cbc:Name", "een \x07 bel"))


def test_an_attribute_escapes_as_lxml_does():
    element = ubl.Element("cbc:ID", "x", schemeID='a"b<c>&\n\td')
    tree = etree.Element("ID")
    tree.text = "x"
    tree.set("schemeID", 'a"b<c>&\n\td')
    attribute = etree.tostring(tree).decode().split(" ", 1)[1].split(">")[0]
    assert f"<cbc:ID {attribute}>x</cbc:ID>" in ubl.to_bytes(element).decode()
