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


# -- The pages (design E01 to E08) ----------------------------------------------------

from django.core.files.uploadedfile import SimpleUploadedFile  # noqa: E402
from django.urls import reverse  # noqa: E402

from huismus.expenses.models import Expense  # noqa: E402
from tests.devices.test_begun_views import ANSWERS  # noqa: E402
from tests.devices.test_begun_views import app as app  # noqa: E402, F401 (fixture)


def _png(name="bon.png"):
    from io import BytesIO

    from PIL import Image

    buffer = BytesIO()
    Image.new("RGB", (4, 4), color="red").save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


@pytest.fixture(params=["kor", "ja"], ids=["kor", "btw"])
def phone(app, request):
    """A phone that began, with the KOR and charging VAT (product-owner
    agent 2026-12-17: the same form and checks as adding)."""
    answers = {**ANSWERS, "vat": request.param}
    answers["shows"] = [*ANSWERS["shows"], "show_expenses", "show_mileage"]
    response = app.post(reverse("devices:begin"), answers)
    assert response.url == reverse("home")
    app.kor = request.param == "kor"
    return app


def _expense_data(kor: bool, **changed) -> dict:
    data = {
        "date": "2026-12-12",
        "supplier": "Drukkerij Inkt",
        "lines-TOTAL_FORMS": "1",
        "lines-INITIAL_FORMS": "0",
        "lines-MIN_NUM_FORMS": "1",
        "lines-MAX_NUM_FORMS": "1000",
        "lines-0-description": "Visitekaartjes",
        "lines-0-amount_cents": "48,40",
        "lines-0-vat_info_cents": "8,40",
    }
    if not kor:
        data["lines-0-vat_rate"] = "21"
    data.update(changed)
    return data


def _add_expense(phone) -> Expense:
    data = _expense_data(phone.kor)
    data["receipt-file"] = _png()
    phone.post(reverse("expenses:create"), data)
    return Expense.objects.get()


def _edit_data(expense, kor: bool, **changed) -> dict:
    line = expense.lines.get()
    return _expense_data(kor, **{"lines-INITIAL_FORMS": "1", "lines-0-id": str(line.pk), **changed})


def test_your_expense_opens_as_a_form(phone):
    expense = _add_expense(phone)

    page = phone.get(reverse("expenses:edit", args=[expense.pk])).content.decode()

    assert "Alleen op dit apparaat" in page
    assert "Wijzigen doe je op je hoofdapparaat" not in page
    assert "<fieldset disabled" not in page
    assert 'id="uitgave-form"' in page and 'method="post"' in page
    assert reverse("expenses:delete", args=[expense.pk]) in page
    assert reverse("expenses:receipt_upload", args=[expense.pk]) in page
    # Verwerken and reading an e-invoice stay the main device's.
    assert "e-factuur (XML)" not in page


def test_saving_changes_the_row_and_its_item(phone):
    expense = _add_expense(phone)

    response = phone.post(
        reverse("expenses:edit", args=[expense.pk]),
        _edit_data(
            expense, phone.kor, supplier="Drukkerij Letter", **{"lines-0-amount_cents": "50,00"}
        ),
        follow=True,
    )

    assert "Uitgave opgeslagen." in response.content.decode()
    expense.refresh_from_db()
    assert (expense.supplier, expense.amount_cents) == ("Drukkerij Letter", 5000)
    item = _item(expense)
    body = item[items.EXPENSE]
    assert body["supplier"] == "Drukkerij Letter"
    assert body["lines"][0]["amount_cents"] == 5000
    assert body["lines"][0]["vat_rate"] == ("" if phone.kor else "21")
    assert len(items.files_of(item)) == 1


def test_without_the_kor_the_vat_rate_is_needed(phone):
    if phone.kor:
        pytest.skip("met de KOR is er geen btw-tarief")
    expense = _add_expense(phone)
    data = _edit_data(expense, False)
    del data["lines-0-vat_rate"]

    response = phone.post(reverse("expenses:edit", args=[expense.pk]), data)

    assert response.status_code == 200
    assert items.EXPENSE in _item(expense)
    assert _item(expense)[items.EXPENSE]["lines"][0]["vat_rate"] == "21"


def test_a_receipt_taken_away_goes_out_of_its_item(phone):
    expense = _add_expense(phone)
    attachment = expense.attachments.get()

    phone.post(reverse("expenses:receipt_delete", args=[expense.pk, attachment.pk]))
    assert items.files_of(_item(expense)) == []

    phone.post(reverse("expenses:receipt_upload", args=[expense.pk]), {"file": _png("nieuw.png")})
    assert [name for name, _ in items.files_of(_item(expense))] == ["nieuw.png"]


def test_deleting_takes_the_item_and_receipts(phone):
    expense = _add_expense(phone)

    response = phone.post(reverse("expenses:delete", args=[expense.pk]), follow=True)

    assert "Uitgave verwijderd." in response.content.decode()
    assert not Expense.objects.exists()
    assert outbox.entries() == []


def _add_contact(phone, name="Studio Veldkamp") -> Contact:
    phone.post(reverse("contacts:create"), {"company_name": name, "persons-TOTAL_FORMS": "0"})
    return Contact.objects.get(company_name=name)


def test_every_row_opens_to_change_never_with_an_empty_name(phone):
    # The product-owner agent, 2026-12-17: "Wijzigen doe je op je
    # hoofdapparaat, ." never on a phone that began.
    contact = _add_contact(phone)
    phone.post(
        reverse("hours:list"),
        {"date": "2026-12-11", "contact": contact.pk, "hours": "2", "rate_cents": "85,00"},
    )
    phone.post(
        reverse("mileage:list"),
        {
            "date": "2026-12-10",
            "origin": "Utrecht",
            "destination": "Zeist",
            "purpose": "Overleg",
            "distance_km": "12",
        },
    )
    expense = _add_expense(phone)
    pages = [
        reverse("expenses:edit", args=[expense.pk]),
        reverse("contacts:edit", args=[contact.pk]),
        reverse("hours:edit", args=[TimeEntry.objects.get().pk]),
        reverse("mileage:edit", args=[Trip.objects.get().pk]),
    ]
    for url in pages:
        page = phone.get(url).content.decode()
        assert "Wijzigen doe je op je hoofdapparaat" not in page, url
        assert "<fieldset disabled" not in page, url
        assert "Alleen op dit apparaat" in page, url
        # The customer is on the hours: the sentence instead of the button.
        assert "Verwijderen…" in page or "Verwijder die eerst." in page, url


def test_hours_and_trip_change_and_go(phone):
    contact = _add_contact(phone)
    phone.post(
        reverse("hours:list"),
        {"date": "2026-12-11", "contact": contact.pk, "hours": "2", "rate_cents": "85,00"},
    )
    phone.post(
        reverse("mileage:list"),
        {
            "date": "2026-12-10",
            "origin": "Utrecht",
            "destination": "Zeist",
            "purpose": "Overleg",
            "distance_km": "12",
        },
    )
    entry, trip = TimeEntry.objects.get(), Trip.objects.get()

    phone.post(
        reverse("hours:edit", args=[entry.pk]),
        {"date": "2026-12-11", "contact": contact.pk, "hours": "3,5", "rate_cents": "85,00"},
    )
    phone.post(
        reverse("mileage:edit", args=[trip.pk]),
        {
            "date": "2026-12-10",
            "origin": "Utrecht",
            "destination": "Amersfoort",
            "purpose": "Overleg",
            "distance_km": "24",
        },
    )
    assert items.body(_item(entry))["hours"] == "3.50"
    assert items.body(_item(trip))["destination"] == "Amersfoort"

    phone.post(reverse("hours:delete", args=[entry.pk]))
    phone.post(reverse("mileage:delete", args=[trip.pk]))
    assert not TimeEntry.objects.exists() and not Trip.objects.exists()
    assert [entry["id"] for entry in outbox.entries()] == [str(contact.onderweg_id)]


def test_a_customer_changes_and_goes_when_nothing_uses_him(phone):
    contact = _add_contact(phone)
    page = phone.get(reverse("contacts:edit", args=[contact.pk])).content.decode()
    assert "Er staan nog geen uren of concepten op." in page
    assert "Archiveren" not in page

    data = {"company_name": "Studio Veld", "persons-TOTAL_FORMS": "0", "persons-INITIAL_FORMS": "0"}
    phone.post(reverse("contacts:edit", args=[contact.pk]), data)
    assert items.body(_item(contact))["company_name"] == "Studio Veld"

    assert phone.get(reverse("contacts:delete", args=[contact.pk])).status_code == 302
    response = phone.post(reverse("contacts:delete", args=[contact.pk]), follow=True)
    assert "Klant verwijderd." in response.content.decode()
    assert not Contact.objects.exists() and outbox.entries() == []


def test_a_customer_on_hours_stays(phone):
    contact = _add_contact(phone)
    phone.post(
        reverse("hours:list"),
        {"date": "2026-12-11", "contact": contact.pk, "hours": "2", "rate_cents": "85,00"},
    )

    page = phone.get(reverse("contacts:edit", args=[contact.pk])).content.decode()
    assert "Deze klant staat op uren of een concept. Verwijder die eerst." in page
    assert reverse("contacts:delete", args=[contact.pk]) not in page

    # The server says no as well, not only the page.
    response = phone.post(reverse("contacts:delete", args=[contact.pk]), follow=True)
    assert "Verwijder die eerst." in response.content.decode()
    assert Contact.objects.filter(pk=contact.pk).exists()


def test_deleting_a_customer_is_not_there_at_home(client, data_dir):
    from tests.business.test_views import _login

    _login(client)
    contact = Contact.objects.create(company_name="Thuis")

    assert client.post(reverse("contacts:delete", args=[contact.pk])).status_code == 404
    assert (
        reverse("contacts:delete", args=[contact.pk])
        not in client.get(reverse("contacts:edit", args=[contact.pk])).content.decode()
    )


def test_once_linked_it_reads_only_again(phone):
    expense = _add_expense(phone)
    outbox.link_begun("C")
    identity.become_viewer("C", begun=True)

    response = phone.post(
        reverse("expenses:edit", args=[expense.pk]), _edit_data(expense, phone.kor, supplier="X")
    )

    assert response.status_code in (302, 403)
    expense.refresh_from_db()
    assert expense.supplier == "Drukkerij Inkt"
    assert _item(expense)[items.EXPENSE]["supplier"] == "Drukkerij Inkt"


def test_a_change_after_linking_began_is_refused(begun):
    # review-invarianten: linking between the middleware's check and the
    # view's change. The view asks changing_here, which refuses.
    contact = _contact()
    assert outbox.changing_here(contact)

    outbox.link_begun("C")

    with pytest.raises(outbox.NotOnlyHere):
        outbox.changing_here(contact)


def test_on_a_main_device_nothing_changes_along(data_dir):
    contact = Contact.objects.create(company_name="Thuis")

    assert outbox.changing_here(contact) is False


def test_hours_on_a_draft_stay_as_at_home(phone):
    # Product-owner agent 2026-12-17: the rule of the main device, no new one.
    from tests.devices.test_begun import _phone_draft

    contact = _add_contact(phone)
    phone.post(
        reverse("hours:list"),
        {"date": "2026-12-11", "contact": contact.pk, "hours": "2", "rate_cents": "85,00"},
    )
    entry = TimeEntry.objects.get()
    entry.invoice = _phone_draft(contact)
    entry.save()

    page = phone.get(reverse("hours:edit", args=[entry.pk])).content.decode()
    assert "Deze uren staan op een conceptfactuur." in page
    assert "Wijzigen doe je op je hoofdapparaat" not in page
    phone.post(
        reverse("hours:edit", args=[entry.pk]),
        {"date": "2026-12-11", "contact": contact.pk, "hours": "9", "rate_cents": "85,00"},
    )
    phone.post(reverse("hours:delete", args=[entry.pk]))
    entry.refresh_from_db()
    assert entry.hours == Decimal("2")
    assert items.body(_item(entry))["hours"] == "2.00"
