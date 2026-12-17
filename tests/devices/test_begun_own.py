# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Your own input on a phone that began (issue #515; design
docs/design/ronde-515-eigen-invoer/; the owner and the product-owner agent
2026-12-17): what you added there you change and delete, until you link a
computer. Its item changes with it: same number in the order, same id, the
new content; deleted, the item goes."""

from datetime import date
from decimal import Decimal

import pytest

from huismus.contacts.models import Contact
from huismus.devices import identity, items, outbox
from huismus.hours.models import TimeEntry
from huismus.mileage.models import Trip

pytestmark = pytest.mark.django_db


@pytest.fixture
def begun(data_dir, settings):
    settings.HUISMUS_MAKES_FILES = False
    identity.begin_here()


def _item(made) -> dict:
    (entry,) = [e for e in outbox.entries() if e["id"] == str(made.onderweg_id)]
    return outbox.load(entry)


def _contact(name="Bakkerij Zoet"):
    contact = Contact.objects.create(company_name=name)
    outbox.add_contact(contact)
    return contact


def test_only_here_is_its_own_item(begun):
    contact = _contact()
    other = Contact.objects.create(company_name="Zonder item")

    assert outbox.only_here(contact)
    assert not outbox.only_here(other)


def test_a_changed_customer_keeps_its_place_and_id(begun):
    contact = _contact()
    before = _item(contact)

    contact.company_name = "Bakkerij Zoet en Zout"
    contact.save()
    outbox.rewrite(contact)

    after = _item(contact)
    assert (after["seq"], after["id"], after["letter"]) == (
        before["seq"],
        before["id"],
        identity.BEGUN,
    )
    assert items.body(after)["company_name"] == "Bakkerij Zoet en Zout"
    assert len(outbox.entries()) == 1


def test_changed_hours_and_trip(begun):
    contact = _contact()
    entry = TimeEntry.objects.create(
        date=date(2026, 12, 11), contact=contact, hours=Decimal("2"), rate_cents=8500
    )
    outbox.add_hours(entry)
    trip = Trip.objects.create(
        date=date(2026, 12, 10), origin="Utrecht", destination="Zeist", distance_km=Decimal("12")
    )
    outbox.add_trip(trip)

    entry.hours = Decimal("3.5")
    entry.save()
    outbox.rewrite(entry)
    trip.destination = "Amersfoort"
    trip.save()
    outbox.rewrite(trip)

    assert items.body(_item(entry))["hours"] == "3.50"
    assert items.body(_item(trip))["destination"] == "Amersfoort"


def test_deleted_its_item_goes(begun):
    contact = _contact()
    keep = _contact("Studio Veldkamp")

    outbox.withdraw(contact)

    assert [entry["id"] for entry in outbox.entries()] == [str(keep.onderweg_id)]


def test_linking_takes_the_changed_version_along(begun):
    contact = _contact()
    contact.company_name = "Nieuwe naam"
    contact.save()
    outbox.rewrite(contact)

    outbox.link_begun("C")

    assert items.body(_item(contact))["company_name"] == "Nieuwe naam"


def test_once_linking_began_nothing_changes(begun):
    # The product-owner agent, 2026-12-17: changing stops as soon as
    # link_begun has given the items their letter, under the same lock.
    contact = _contact()
    outbox.link_begun("C")

    assert not outbox.only_here(contact)
    with pytest.raises(outbox.NotOnlyHere):
        outbox.rewrite(contact)
    with pytest.raises(outbox.NotOnlyHere):
        outbox.withdraw(contact)
    assert _item(contact)["letter"] == "C"


def test_refused_link_it_changes_again(begun):
    contact = _contact()
    outbox.link_begun("C")
    identity.become_viewer("C", begun=True)
    outbox.back_to_begun()
    identity.back_to_begun()

    assert outbox.only_here(contact)
    outbox.withdraw(contact)
    assert outbox.entries() == []


def test_a_linked_viewer_never_changes_its_items(data_dir):
    identity.become_viewer("B")
    contact = _contact()

    assert not outbox.only_here(contact)
    with pytest.raises(outbox.NotOnlyHere):
        outbox.rewrite(contact)
