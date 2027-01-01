# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Adding on the road, part b (issue #74, step 5b): a customer, hours and a
trip made on a viewer become items; the main device takes them over
through their own forms, a new customer before what uses it
(docs/plannen/74-synchroniseren.md, "Stap 5", 5b; product-owner agent
2026-12-02)."""

import json
import uuid
from datetime import date
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone

from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.devices import intake, items, outbox, sync
from huismus.devices.models import Device, RoadItem
from huismus.devices.store import FolderStore
from huismus.hours.models import TimeEntry
from huismus.mileage.models import Trip
from tests.business.test_views import _login
from tests.devices.test_onderweg import key, on_viewer  # noqa: F401 (fixtures)

pytestmark = pytest.mark.django_db


def _envelope(kind, body, *, seq=1, letter="B"):
    return {
        "format": items.FORMAT,
        "id": str(uuid.uuid4()),
        "kind": kind,
        "letter": letter,
        "seq": seq,
        "made_at": "2026-11-30T14:05:00+00:00",
        "migrations": items._migrations(),
        kind: body,
        "files": [],
    }


def _contact_item(seq=1, **fields):
    body = {
        "company_name": "Bakkerij Jansen",
        "city": "Utrecht",
        "country": "NL",
        "customer_number": "",
    }
    body.update(fields)
    return _envelope(items.CONTACT, body, seq=seq)


def _hours_item(customer, seq=2, **fields):
    body = {
        "date": "2026-12-01",
        "customer": customer,
        "description": "Ontwerp",
        "hours": "1.50",
        "rate_cents": 9000,
    }
    body.update(fields)
    return _envelope(items.HOURS, body, seq=seq)


def _trip_item(seq=1, **fields):
    body = {
        "date": "2026-12-01",
        "origin": "Utrecht",
        "destination": "Amersfoort",
        "purpose": "Klant bezoeken",
        "distance_km": "23.0",
    }
    body.update(fields)
    return _envelope(items.TRIP, body, seq=seq)


def _of_road(item):
    return {"item": item["id"], "name": "Bakkerij Jansen"}


# -- Taking over on the main device ---------------------------------------------------


def test_a_customer_of_the_road_gets_his_number_here(data_dir):
    Contact.objects.create(company_name="Café De Zwaluw", customer_number="7")
    item = _contact_item()

    row = intake.take_in(item)

    contact = Contact.objects.get(onderweg_id=item["id"])
    assert row.state == RoadItem.TAKEN and row.contact == contact
    assert (contact.company_name, contact.city, contact.customer_number) == (
        "Bakkerij Jansen",
        "Utrecht",
        "8",
    )
    assert intake.take_in(item) is None  # once


def test_a_date_of_birth_travels_with_a_new_customer(data_dir):
    contact = Contact.objects.create(last_name="de Wit", birth_date=date(1985, 3, 14))
    item = items.contact_item(contact, letter="B", seq=1, item_id=str(uuid.uuid4()))
    contact.delete()

    intake.take_in(json.loads(json.dumps(item)))

    assert Contact.objects.get().birth_date == date(1985, 3, 14)


def test_a_typed_customer_number_stays(data_dir):
    item = _contact_item(customer_number="K-12")

    intake.take_in(item)

    assert Contact.objects.get(onderweg_id=item["id"]).customer_number == "K-12"


def test_the_customer_comes_before_his_hours_and_the_hours_find_him(data_dir):
    customer = _contact_item()
    hours = _hours_item(_of_road(customer))

    intake.take_in(customer)
    row = intake.take_in(hours)

    entry = TimeEntry.objects.get(onderweg_id=hours["id"])
    assert row.time_entry == entry
    assert entry.contact == Contact.objects.get(onderweg_id=customer["id"])
    assert (entry.date, entry.hours, entry.rate_cents) == (date(2026, 12, 1), Decimal("1.50"), 9000)
    assert entry.amount_cents == 13500


def test_hours_of_a_customer_of_the_main_device(data_dir):
    customer = Contact.objects.create(company_name="Café De Zwaluw")
    item = _hours_item({"id": customer.pk, "name": "Café De Zwaluw"}, rate_cents=None)

    intake.take_in(item)

    entry = TimeEntry.objects.get(onderweg_id=item["id"])
    assert entry.contact == customer and entry.rate_cents is None


@pytest.mark.parametrize("kor", [False, True])
def test_the_rate_of_the_road_is_right_to_the_cent_with_and_without_the_kor(data_dir, kor):
    settings = Settings.load()
    settings.kor_enabled = kor
    settings.save()
    customer = Contact.objects.create(company_name="Café De Zwaluw")
    item = _hours_item({"id": customer.pk, "name": "x"}, hours="0.33", rate_cents=8751)

    intake.take_in(item)

    entry = TimeEntry.objects.get()
    assert (entry.rate_cents, entry.amount_cents) == (8751, 2888)


def test_a_rate_that_is_no_number_waits_instead_of_failing(data_dir):
    customer = Contact.objects.create(company_name="Café De Zwaluw")

    row = intake.take_in(_hours_item({"id": customer.pk, "name": "x"}, rate_cents="veel"))

    assert (row.state, row.reason) == (RoadItem.WAITING, intake.FORM)


def test_an_archived_customer_still_takes_the_hours(data_dir):
    customer = Contact.objects.create(company_name="Café De Zwaluw", archived=True)

    row = intake.take_in(_hours_item({"id": customer.pk, "name": "Café De Zwaluw"}))

    assert row.state == RoadItem.TAKEN and row.time_entry.contact == customer
    customer.refresh_from_db()
    assert customer.archived


def test_hours_of_a_customer_gone_here_wait_with_his_name(data_dir):
    row = intake.take_in(_hours_item({"id": 999, "name": "Café De Zwaluw"}))

    assert (row.state, row.reason) == (RoadItem.WAITING, intake.CUSTOMER_GONE)
    assert "De klant Café De Zwaluw bestaat hier niet meer" in intake.reason_sentence(row)


def test_hours_wait_for_a_customer_that_waits_and_follow_him_by_themselves(data_dir):
    customer = _contact_item(postal_code="12")  # the form refuses it
    hours = _hours_item(_of_road(customer))
    waiting_customer = intake.take_in(customer)
    row = intake.take_in(hours)

    assert waiting_customer.reason == intake.FORM
    assert (row.state, row.reason) == (RoadItem.WAITING, intake.CUSTOMER_WAITING)
    assert "De klant Bakkerij Jansen is nog niet overgenomen" in intake.reason_sentence(row)
    assert not intake.may_take_over(row)  # the customer above has Overnemen

    contact = Contact.objects.create(company_name="Bakkerij Jansen", onderweg_id=customer["id"])
    intake.take_over(waiting_customer, contact)
    intake.retry_waiting()

    entry = TimeEntry.objects.get(onderweg_id=hours["id"])
    assert entry.contact == contact
    assert RoadItem.objects.get(item_id=hours["id"]).state == RoadItem.TAKEN


def test_hours_with_an_unreadable_customer_never_get_any_customer(data_dir):
    Contact.objects.create(company_name="Café De Zwaluw")  # without onderweg_id

    row = intake.take_in(_hours_item({"item": "kapot", "name": "Bakkerij Jansen"}))

    assert (row.state, row.reason) == (RoadItem.WAITING, intake.CUSTOMER_GONE)
    assert not TimeEntry.objects.exists()


def test_hours_whose_customer_is_not_in_yet_wait_for_nothing(data_dir):
    """Its customer's item couldn't be read this round: the next one."""
    hours = _hours_item({"item": str(uuid.uuid4()), "name": "Bakkerij Jansen"})

    assert intake.take_in(hours) is None
    assert not RoadItem.objects.exists() and not TimeEntry.objects.exists()


def test_a_trip_of_the_road_is_taken_over(data_dir):
    item = _trip_item()

    row = intake.take_in(item)

    trip = Trip.objects.get(onderweg_id=item["id"])
    assert row.trip == trip
    assert (trip.origin, trip.destination, trip.distance_km) == ("Utrecht", "Amersfoort", 23)
    assert intake.take_in(item) is None


def test_a_trip_the_form_refuses_waits_with_its_message(data_dir):
    row = intake.take_in(_trip_item(purpose=""))

    assert (row.state, row.reason) == (RoadItem.WAITING, intake.FORM)
    assert "Vul het doel van de rit in." in row.detail


def test_in_one_round_the_customer_goes_first(data_dir, tmp_path, key):  # noqa: F811
    store = FolderStore(tmp_path / "Apparaten")
    Device.objects.create(letter="B", name="iPad")
    customer = _contact_item(seq=1)
    hours = _hours_item(_of_road(customer), seq=2)
    for item in (hours, customer):
        store.put(items.Name(item["seq"], item["id"]).path("B"), items.seal(key, item))

    assert intake.take_in_store(store, key) == 2
    assert TimeEntry.objects.get().contact.company_name == "Bakkerij Jansen"


def test_a_kept_file_takes_the_customer_before_his_hours(data_dir, key):  # noqa: F811
    customer = _contact_item(seq=1)
    hours = _hours_item(_of_road(customer), seq=2)

    assert intake.take_in_bundle(key, items.bundle(key, "B", [hours, customer]), "B") == 2
    assert TimeEntry.objects.get().contact.onderweg_id == uuid.UUID(customer["id"])


# -- The outbox of a viewer -------------------------------------------------------------


def test_on_a_viewer_a_customer_hours_and_a_trip_become_items_in_order(on_viewer, key):  # noqa: F811
    from huismus.contacts.forms import ContactForm

    assert not ContactForm(hand_out_number=False)["customer_number"].value()  # shows none
    form = ContactForm({"company_name": "Bakkerij Jansen", "country": "NL"}, hand_out_number=False)
    assert form.is_valid()
    contact = form.save()
    assert contact.customer_number == ""  # the main device gives it
    customer = outbox.add_contact(contact)
    entry = TimeEntry.objects.create(
        date=date(2026, 12, 1), contact=contact, hours=Decimal("1.5"), rate_cents=9000
    )
    hours = outbox.add_hours(entry)
    trip = outbox.add_trip(
        Trip.objects.create(
            date=date(2026, 12, 1),
            origin="Utrecht",
            destination="Amersfoort",
            purpose="Klant",
            distance_km=Decimal("23"),
        )
    )

    assert [customer["seq"], hours["seq"], trip["seq"]] == [1, 2, 3]
    assert hours[items.HOURS]["customer"] == {"item": customer["id"], "name": "Bakkerij Jansen"}
    assert hours[items.HOURS]["hours"] == "1.50"
    assert outbox.states() == {
        customer["id"]: outbox.NOT_IN_CLOUD,
        hours["id"]: outbox.NOT_IN_CLOUD,
        trip["id"]: outbox.NOT_IN_CLOUD,
    }


def test_hours_for_a_customer_of_the_copy_point_to_his_number(on_viewer):  # noqa: F811
    contact = Contact.objects.create(company_name="Café De Zwaluw")
    entry = TimeEntry.objects.create(date=date(2026, 12, 1), contact=contact, hours=Decimal("2"))

    item = outbox.add_hours(entry)

    assert item[items.HOURS]["customer"] == {"id": contact.pk, "name": "Café De Zwaluw"}


def test_after_a_copy_the_customer_comes_back_before_his_hours(on_viewer, key):  # noqa: F811
    contact = Contact.objects.create(company_name="Bakkerij Jansen")
    customer = outbox.add_contact(contact)
    hours = outbox.add_hours(
        TimeEntry.objects.create(date=date(2026, 12, 1), contact=contact, hours=Decimal("1.5"))
    )
    trip = outbox.add_trip(
        Trip.objects.create(
            date=date(2026, 12, 1),
            origin="A",
            destination="B",
            purpose="C",
            distance_km=Decimal("4.5"),
        )
    )
    # The new copy: the main device's database, without any of these.
    TimeEntry.objects.all().delete()
    Trip.objects.all().delete()
    Contact.objects.all().delete()

    outbox.after_copy()

    back = Contact.objects.get(onderweg_id=customer["id"])
    assert back.company_name == "Bakkerij Jansen" and back.customer_number == ""
    assert TimeEntry.objects.get(onderweg_id=hours["id"]).contact == back
    assert Trip.objects.get(onderweg_id=trip["id"]).distance_km == Decimal("4.5")


# -- Pages --------------------------------------------------------------------------------


@pytest.fixture
def quiet(monkeypatch):
    monkeypatch.setattr(sync, "run_in_background", lambda work: None)


def test_a_viewer_adds_a_customer_with_the_ordinary_form(client, on_viewer, quiet):  # noqa: F811
    _login(client)
    page = client.get(reverse("contacts:create")).content.decode()
    assert "Laat je het leeg, dan krijgt deze klant zijn klantnummer op je hoofdapparaat." in page

    response = client.post(
        reverse("contacts:create"),
        {"company_name": "Bakkerij Jansen", "country": "NL"},
        follow=True,
    )

    assert response.redirect_chain[-1][0] == reverse("contacts:list")
    assert "Nog niet in je cloud" in response.content.decode()
    contact = Contact.objects.get(company_name="Bakkerij Jansen")
    assert contact.customer_number == "" and contact.onderweg_id
    edit = client.get(reverse("contacts:edit", args=[contact.pk])).content.decode()
    assert "Nog niet in je cloud" in edit and "Wijzigen doe je op je hoofdapparaat" in edit


def test_a_viewer_adds_hours_and_a_trip_with_the_quick_forms(client, on_viewer, quiet):  # noqa: F811
    _login(client)
    # The lists open on this year and month.
    today = timezone.localdate()
    contact = Contact.objects.create(company_name="Café De Zwaluw")
    hours_page = client.get(reverse("hours:list")).content.decode()
    assert 'id="uren-toevoegen"' in hours_page and "Factuur maken" not in hours_page

    client.post(
        reverse("hours:list"),
        {"date": today.isoformat(), "contact": contact.pk, "hours": "1,5", "rate_cents": "90,00"},
    )
    client.post(
        reverse("mileage:list"),
        {
            "date": today.isoformat(),
            "origin": "Utrecht",
            "destination": "Amersfoort",
            "purpose": "Klant",
            "distance_km": "23",
        },
    )

    entry, trip = TimeEntry.objects.get(), Trip.objects.get()
    assert entry.onderweg_id and trip.onderweg_id
    assert len(outbox.entries()) == 2
    month = f"?maand={today:%Y-%m}"
    assert "Nog niet in je cloud" in client.get(reverse("hours:list") + month).content.decode()
    assert "Nog niet in je cloud" in client.get(reverse("mileage:list")).content.decode()
    assert (
        "Nog niet in je cloud"
        in client.get(reverse("hours:edit", args=[entry.pk])).content.decode()
    )
    assert (
        "Nog niet in je cloud"
        in client.get(reverse("mileage:edit", args=[trip.pk])).content.decode()
    )


def test_offline_the_viewer_says_a_customer_goes_later(client, on_viewer, quiet):  # noqa: F811
    from huismus.devices import state as device_state

    state = device_state.load()
    state.offline = True
    device_state.save(state)
    _login(client)

    response = client.post(
        reverse("contacts:create"),
        {"company_name": "Bakkerij Jansen", "country": "NL"},
        follow=True,
    )

    assert "Klant bewaard. Hij gaat mee zodra je online bent." in response.content.decode()


def test_the_main_device_shows_each_kind_and_takes_it_over_by_hand(client, data_dir):
    _login(client)
    Device.objects.create(letter="B", name="iPad")
    customer = _contact_item(postal_code="12")
    hours = _hours_item(_of_road(customer))
    trip = _trip_item(seq=3, purpose="")
    for item in (customer, hours, trip):
        intake.take_in(item)

    index = client.get(reverse("devices:index")).content.decode()
    assert "Klant Bakkerij Jansen" in index
    assert "Uren Bakkerij Jansen · 1,5 uur" in index
    assert "Utrecht" in index and "23 km" in index
    hours_url = reverse("devices:take_over", args=[hours["id"]])
    assert hours_url not in index  # waits for the customer above

    form = client.get(reverse("devices:take_over", args=[customer["id"]])).content.decode()
    assert "Van je iPad" in form and "Bakkerij Jansen" in form
    response = client.post(
        reverse("devices:take_over", args=[customer["id"]]),
        {"company_name": "Bakkerij Jansen", "country": "NL", "postal_code": "1234 AB"},
    )

    contact = Contact.objects.get(onderweg_id=customer["id"])
    assert response.url == reverse("contacts:edit", args=[contact.pk])
    assert contact.customer_number == "1"
    assert TimeEntry.objects.get(onderweg_id=hours["id"]).contact == contact  # followed

    response = client.post(
        reverse("devices:take_over", args=[trip["id"]]),
        {
            "date": "2026-12-01",
            "origin": "Utrecht",
            "destination": "Amersfoort",
            "purpose": "Klant bezoeken",
            "distance_km": "23",
        },
    )
    made = Trip.objects.get(onderweg_id=trip["id"])
    assert response.url == reverse("mileage:edit", args=[made.pk])
    page = client.get(reverse("devices:device", args=["B"])).content.decode()
    assert "Klant Bakkerij Jansen" in page and "Uren Bakkerij Jansen" in page
    assert reverse("hours:edit", args=[TimeEntry.objects.get().pk]) in page
    assert RoadItem.objects.filter(state=RoadItem.WAITING).count() == 0
