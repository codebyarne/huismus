# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Beginning on your phone (issue #74, step 6e;
docs/plannen/74-synchroniseren.md, "Stap 6e: het plan"): the app begins
without a main device. What you add stays on the phone, without a letter
and without a number, until you link it; then it gets its letter, the
answers of the welcome questions go first, and the main device fills in
its own welcome questions with them."""

import json
import uuid

import pytest

from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.devices import drafts, identity, intake, items, outbox
from huismus.devices.models import RoadItem
from huismus.devices.store import FolderStore
from huismus.documents.numbering import NumberingError, check_may_issue

pytestmark = pytest.mark.django_db


@pytest.fixture
def begun(data_dir, settings):
    settings.HUISMUS_MAKES_FILES = False
    identity.begin_here()


def _contact(name="Bakkerij Zoet"):
    contact = Contact.objects.create(company_name=name)
    outbox.add_contact(contact)
    return contact


def _letters() -> set[str]:
    return {outbox.load(entry)["letter"] for entry in outbox.entries()}


# -- Begun: a viewer without a letter -------------------------------------------------


def test_a_phone_that_began_is_a_viewer_without_a_letter(begun):
    assert identity.has_begun()
    assert identity.is_viewer()
    assert identity.this_device_letter() == identity.BEGUN


def test_it_begins_only_on_a_new_installation(data_dir):
    identity.become_viewer("B")
    with pytest.raises(identity.DeviceIdentityError):
        identity.begin_here()
    assert identity.this_device_letter() == "B"


def test_it_never_gives_a_number(begun):
    # Hard rule 3: no series without a letter, also not on the road.
    from huismus.devices.sync import issuing_on_the_road

    with issuing_on_the_road(), pytest.raises(NumberingError) as refused:
        check_may_issue()
    assert "Uitgeven kan zodra je computer je hoofdapparaat is." in str(refused.value)


def test_what_it_adds_stays_here_only(begun):
    contact = _contact()

    assert _letters() == {identity.BEGUN}
    assert outbox.states() == {str(contact.onderweg_id): outbox.ONLY_HERE}


# -- Linked ---------------------------------------------------------------------------


def test_linking_gives_its_letter_and_the_answers_go_first(begun):
    settings = Settings.load()
    settings.business_name = "Studio Mus"
    settings.kor_enabled = True
    settings.kor_text = "Vrijgesteld van btw (KOR)."
    settings.show_hours = True
    settings.save()
    _contact()

    outbox.link_begun("C")
    identity.become_viewer("C", begun=True)

    found = [outbox.load(entry) for entry in outbox.entries()]
    assert [item["kind"] for item in found] == [items.WELCOME, items.CONTACT]
    assert {item["letter"] for item in found} == {"C"}
    welcome = items.body(found[0])
    assert found[0]["seq"] == 0
    assert welcome["business_name"] == "Studio Mus"
    assert welcome["vat"] == "kor"
    assert welcome["show_hours"] is True
    assert identity.this_device_letter() == "C" and identity.was_begun()
    assert not identity.has_begun()


def test_weet_ik_nog_niet_goes_along(begun):
    outbox.set_answered_later(True)
    outbox.link_begun("B")

    welcome = outbox.load(outbox.entries()[0])
    assert items.body(welcome)["vat"] == "later"


def test_refused_it_is_begun_again_with_all_it_added(begun):
    _contact()
    outbox.link_begun("B")
    identity.become_viewer("B", begun=True)

    outbox.back_to_begun()
    identity.back_to_begun()

    assert identity.has_begun()
    assert [outbox.load(entry)["kind"] for entry in outbox.entries()] == [items.CONTACT]
    assert _letters() == {identity.BEGUN}


def test_an_item_without_its_letter_never_goes_to_the_cloud(begun, tmp_path, key):
    _contact()
    store = FolderStore(tmp_path / "cloud")

    assert outbox.upload(store, key, "B") == 0
    assert not list((tmp_path / "cloud").rglob("*.age"))


@pytest.fixture
def key():
    from huismus.devices.copy import new_identity

    return new_identity()


# -- On the main device ---------------------------------------------------------------


def _welcome(**fields):
    body = {
        "business_name": "Studio Mus",
        "vat": "kor",
        "show_quotes": True,
        "show_expenses": True,
        "show_hours": True,
        "show_mileage": False,
    }
    body.update(fields)
    return {
        "format": items.FORMAT,
        "id": str(uuid.uuid4()),
        "kind": items.WELCOME,
        "letter": "B",
        "seq": 0,
        "made_at": "2026-12-06T10:00:00+00:00",
        "migrations": items._migrations(),
        items.WELCOME: body,
        "files": [],
    }


def test_the_answers_fill_in_a_new_administration(data_dir):
    row = intake.take_in(_welcome())

    assert row.state == RoadItem.TAKEN
    settings = Settings.load()
    assert settings.business_name == "Studio Mus"
    assert settings.kor_enabled and settings.kor_text.strip()
    assert (settings.show_hours, settings.show_mileage) == (True, False)
    assert intake.welcome_from("B") == row


@pytest.mark.parametrize(("vat", "kor", "exempt"), [("yes", False, False), ("other", False, True)])
def test_the_answer_about_vat(data_dir, vat, kor, exempt):
    intake.take_in(_welcome(vat=vat))

    settings = Settings.load()
    assert (settings.kor_enabled, settings.vat_exempt) == (kor, exempt)


def test_an_administration_with_a_name_keeps_its_own_settings(data_dir):
    settings = Settings.load()
    settings.business_name = "Huismus thuis"
    settings.save()

    row = intake.take_in(_welcome())

    assert row.state == RoadItem.TAKEN
    settings = Settings.load()
    assert settings.business_name == "Huismus thuis"
    assert not settings.kor_enabled


def test_an_administration_with_data_but_no_name_keeps_its_settings(data_dir):
    Contact.objects.create(company_name="Klant van thuis")

    row = intake.take_in(_welcome())

    assert row.state == RoadItem.TAKEN and row.detail == ""
    assert Settings.load().business_name == ""


def test_an_unknown_vat_answer_leaves_the_setting(data_dir):
    settings = Settings.load()
    settings.kor_enabled = True
    settings.kor_text = "Vrijgesteld van btw (KOR)."
    settings.save()

    intake.take_in(_welcome(vat="iets"))

    assert Settings.load().kor_enabled


def test_the_answers_are_taken_in_once(data_dir):
    item = _welcome()
    intake.take_in(item)
    Settings.objects.update(business_name="")

    assert intake.take_in(item) is None
    assert Settings.load().business_name == ""


def test_a_welcome_item_is_summed_up_by_its_name():
    assert items.summary(_welcome()) == {"name": "Studio Mus", "later": False}


def test_the_identity_file_says_begun(begun, data_dir):
    assert json.loads((data_dir / identity.FILE_NAME).read_text()) == {"begun": True}


# -- Drafts go to the main device (the owner, 2026-12-06) -----------------------------


def _phone_draft(contact, kind="invoice"):
    from datetime import date

    from huismus.documents.models import Document, DocumentLine

    document = Document.objects.create(
        kind=kind,
        status="draft",
        issue_date=date(2026, 12, 1),
        contact=contact,
        onderweg_id=uuid.uuid4(),
    )
    DocumentLine.objects.create(
        document=document,
        description="Logo en huisstijl",
        quantity="5",
        unit="uur",
        unit_price_cents=13000,
        tax_rate_bp=2100,
    )
    return document


def test_a_draft_goes_along_after_its_customer(begun):
    contact = _contact()
    draft = _phone_draft(contact)

    outbox.link_begun("B")

    found = [outbox.load(entry) for entry in outbox.entries()]
    assert [item["kind"] for item in found] == [items.WELCOME, items.CONTACT, items.DRAFT]
    # Every one with its letter: a "?" would never reach the cloud (review 6e).
    assert _letters() == {"B"}
    body = items.body(found[2])
    assert found[2]["id"] == str(draft.onderweg_id)
    assert body["customer"] == {"item": str(contact.onderweg_id), "name": "Bakkerij Zoet"}
    assert body["lines"][0]["unit_price_cents"] == 13000
    assert "number" not in body


def test_refused_the_draft_stays_on_the_phone(begun):
    _phone_draft(_contact())
    outbox.link_begun("B")

    outbox.back_to_begun()

    assert [outbox.load(entry)["kind"] for entry in outbox.entries()] == [items.CONTACT]


def test_a_draft_that_went_along_is_not_kept_for_the_first_copy(begun):
    draft = _phone_draft(_contact())
    outbox.link_begun("B")
    identity.become_viewer("B", begun=True)

    drafts.keep_drafts()

    kept = json.loads((outbox.folder() / drafts.DRAFTS).read_text())
    assert str(draft.onderweg_id) not in {d["document"]["onderweg_id"] for d in kept}


def test_the_main_device_takes_the_draft_in_as_its_own(data_dir):
    from huismus.documents.models import Document

    contact_item = {
        "format": items.FORMAT,
        "id": str(uuid.uuid4()),
        "kind": items.CONTACT,
        "letter": "B",
        "seq": 1,
        "made_at": "2026-12-06T10:00:00+00:00",
        "migrations": items._migrations(),
        items.CONTACT: {"company_name": "Bakkerij Zoet"},
        "files": [],
    }
    assert intake.take_in(contact_item).state == RoadItem.TAKEN
    draft_id = str(uuid.uuid4())
    draft = {
        **contact_item,
        "id": draft_id,
        "kind": items.DRAFT,
        "seq": 2,
        items.DRAFT: {
            "document_kind": "invoice",
            "issue_date": "2026-12-01",
            "customer": {"item": contact_item["id"], "name": "Bakkerij Zoet"},
            "lines": [
                {
                    "position": 0,
                    "description": "Logo en huisstijl",
                    "quantity": "5",
                    "unit": "uur",
                    "unit_price_cents": 13000,
                    "tax_rate_bp": 2100,
                    "reverse_charge": False,
                    # By name (#550); an app from before it sends none.
                    "project": "huisstijl",
                }
            ],
        },
    }
    del draft[items.CONTACT]

    from huismus.expenses.models import Project

    huisstijl = Project.at_the_bottom("Huisstijl")
    row = intake.take_in(draft)

    assert row.state == RoadItem.TAKEN
    document = Document.objects.get(pk=row.document_id)
    assert document.lines.get().project == huisstijl
    assert (document.status, document.number, document.onderweg_id) == ("draft", "", None)
    assert document.contact.company_name == "Bakkerij Zoet"
    # One totals function (hard rule 4): 5 × € 130 + 21 %.
    assert (document.subtotal_cents, document.tax_cents, document.total_cents) == (
        65000,
        13650,
        78650,
    )
    assert intake.take_in(draft) is None
