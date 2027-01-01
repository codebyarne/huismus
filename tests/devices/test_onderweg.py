# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Adding on the road (issue #74, step 5a; huismus/devices/items.py,
outbox.py, intake.py): an expense made on a viewer becomes an item, goes to
the cloud, and the main device takes it over through the same form and
checks as Opslaan, or keeps it waiting with the reason (design O01 to O08,
H15, K08b; product-owner agent 2026-12-02)."""

import base64
import uuid
from datetime import date, datetime

import pytest
from django.urls import reverse
from django.utils import timezone

from huismus.business.models import Settings
from huismus.contacts.models import Contact
from huismus.core.models import Attachment
from huismus.devices import identity, intake, items, outbox, sync
from huismus.devices import state as device_state
from huismus.devices.models import Device, RoadItem
from huismus.devices.store import FOLDER, FolderStore
from huismus.expenses.lines import ExpenseLineInput, create_expense
from huismus.expenses.models import Expense, ExpenseCategory, ExpenseLine
from huismus.reports.filing import file_return
from huismus.reports.periods import Period
from huismus.reports.vat_return import compute_vat_return as vat_return
from tests.business.test_views import _login

pytestmark = pytest.mark.django_db

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


@pytest.fixture
def key():
    from huismus.devices.copy import new_identity

    return new_identity()


def _item(*, seq=1, letter="B", lines=None, files=None, **expense):
    return {
        "format": items.FORMAT,
        "id": str(uuid.uuid4()),
        "kind": items.EXPENSE,
        "letter": letter,
        "seq": seq,
        "made_at": "2026-11-30T14:05:00+00:00",
        "migrations": items._migrations(),
        items.EXPENSE: {
            "date": "2026-12-01",
            "supplier": "NS",
            "description": "Trein naar klant Utrecht",
            "paid_privately": False,
            "lines": lines
            if lines is not None
            else [
                {
                    "description": "Retour Amsterdam–Utrecht",
                    "amount_cents": 2340,
                    "vat_info_cents": 193,
                    "vat_rate": "9",
                    "category": "Reiskosten",
                    "new_category": False,
                }
            ],
            **expense,
        },
        "files": files
        if files is not None
        else [{"name": "bon.png", "data": base64.b64encode(PNG).decode()}],
    }


@pytest.fixture
def categories():
    return ExpenseCategory.objects.create(name="Reiskosten")


# -- Taking over on the main device -------------------------------------------------


def test_an_expense_of_the_road_is_taken_over_as_saved_gross_with_its_receipt(data_dir, categories):
    item = _item()

    row = intake.take_in(item)

    assert row.state == RoadItem.TAKEN
    expense = Expense.objects.get(onderweg_id=item["id"])
    assert row.expense == expense
    assert (expense.supplier, expense.date) == ("NS", date(2026, 12, 1))
    assert (expense.amount_cents, expense.vat_info_cents) == (2340, 193)  # gross, hard rule 7
    line = expense.lines.get()
    assert (line.vat_rate, line.category) == ("9", categories)
    assert not expense.needs_review  # typed by the user (PO 2026-12-02, 4)
    receipt = expense.attachments.get()
    assert receipt.kind == "receipt" and receipt.file.read() == PNG


def test_which_work_comes_along_from_the_road(data_dir, categories):
    """With exempt work next to it (#282) the line keeps its choice; an item
    from a phone from before it is work with VAT."""
    settings = Settings.load()
    settings.vat_mixed = True
    settings.save()
    line = _item()[items.EXPENSE]["lines"][0]
    intake.take_in(_item(lines=[{**line, "used_for": "both"}]))
    intake.take_in(_item(seq=2, lines=[line]))

    assert sorted(ExpenseLine.objects.values_list("used_for", flat=True)) == ["both", "taxed"]


def test_an_item_is_taken_in_once(data_dir, categories):
    item = _item()
    intake.take_in(item)

    assert intake.take_in(item) is None
    assert Expense.objects.count() == 1 and RoadItem.objects.count() == 1


def test_once_also_when_only_the_expense_is_left(data_dir, categories):
    """A backup from before the RoadItem: the expense's id is enough."""
    item = _item()
    intake.take_in(item)
    RoadItem.objects.all().delete()

    assert intake.take_in(item) is None
    assert Expense.objects.count() == 1


def test_without_the_kor_the_vat_of_the_road_is_in_the_vat_return(data_dir, categories):
    intake.take_in(_item())

    report = vat_return(Period.parse("2026-Q4", today=date(2026, 12, 2)))

    assert report.input_vat_cents == 193


def test_with_the_kor_it_counts_nowhere_and_needs_no_vat(data_dir, categories):
    settings = Settings.load()
    settings.kor_enabled = True
    settings.save()
    lines = [
        {
            "description": "",
            "amount_cents": 1240,
            "vat_info_cents": None,
            "vat_rate": "",
            "category": "Reiskosten",
            "new_category": False,
        }
    ]

    row = intake.take_in(_item(lines=lines))

    assert row.state == RoadItem.TAKEN
    assert row.expense.amount_cents == 1240
    report = vat_return(Period.parse("2026-Q4", today=date(2026, 12, 2)))
    assert report.input_vat_cents == 0


def test_without_the_kor_missing_vat_waits_with_the_forms_own_message(data_dir, categories):
    lines = [
        {
            "description": "",
            "amount_cents": 1240,
            "vat_info_cents": None,
            "vat_rate": "",
            "category": "Reiskosten",
            "new_category": False,
        }
    ]

    row = intake.take_in(_item(lines=lines))

    assert row.state == RoadItem.WAITING and row.reason == intake.FORM
    assert "Vul het btw-bedrag in" in row.detail
    assert not Expense.objects.exists()
    assert row.file.read() == PNG  # the receipt waits with it


def test_a_category_gone_here_waits_with_its_name(data_dir):
    row = intake.take_in(_item())

    assert row.reason == intake.CATEGORY and row.detail == "Reiskosten"
    assert "De categorie Reiskosten bestaat hier niet meer" in intake.reason_sentence(row)
    assert not Expense.objects.exists()


def test_a_category_made_on_the_road_is_made_here_too(data_dir):
    item = _item()
    item[items.EXPENSE]["lines"][0]["new_category"] = True

    assert intake.take_in(item).state == RoadItem.TAKEN
    assert Expense.objects.get().lines.get().category.name == "Reiskosten"


def test_a_vat_period_already_filed_waits(data_dir, categories):
    file_return(Period.parse("2026-Q4", today=date(2027, 1, 5)), now=timezone.now())

    row = intake.take_in(_item())

    assert row.reason == intake.FILED
    assert not Expense.objects.exists()


def test_an_item_of_a_newer_huismus_waits_until_this_one_knows_it(
    data_dir, categories, monkeypatch
):
    item = _item()
    item["migrations"] = {"expenses": "9999_later"}

    row = intake.take_in(item)

    assert row.reason == intake.NEWER
    assert "nieuwere versie" in intake.reason_sentence(row)
    # Updated: the next round takes it over.
    RoadItem.objects.filter(pk=row.pk).update(data={**row.data, "migrations": items._migrations()})
    intake.retry_waiting()
    assert Expense.objects.get().onderweg_id == uuid.UUID(item["id"])
    assert Expense.objects.get().attachments.get().file.read() == PNG


def test_a_file_that_is_no_receipt_waits_with_the_reason(data_dir, categories):
    row = intake.take_in(_item(files=[{"name": "bon.png", "data": "bm9n"}]))

    assert row.reason == intake.FORM and row.detail


# -- The store ----------------------------------------------------------------------


def test_the_main_device_reads_each_viewers_items_in_order(data_dir, tmp_path, key, categories):
    store = FolderStore(tmp_path / "Apparaten")
    Device.objects.create(letter="B", name="iPad")
    Device.objects.create(letter="C", name="iPhone", unlinked_at=timezone.now())
    first, second = _item(seq=1, supplier="Eerste"), _item(seq=2, supplier="Tweede")
    third = _item(seq=1, letter="C", supplier="Van C")
    for item in (second, first, third):
        name = items.Name(item["seq"], item["id"])
        store.put(name.path(item["letter"]), items.seal(key, item))
    store.put("B/uit/000003-" + str(uuid.uuid4()) + ".age", b"half")  # half synced
    store.put("B/uit/rommel.txt", b"x")

    assert intake.take_in_store(store, key) == 3

    names = list(Expense.objects.order_by("pk").values_list("supplier", flat=True))
    assert names == ["Eerste", "Tweede", "Van C"]  # also of an unlinked viewer
    assert intake.take_in_store(store, key) == 0


def test_an_item_under_another_letter_is_not_taken(data_dir, tmp_path, key, categories):
    store = FolderStore(tmp_path / "Apparaten")
    Device.objects.create(letter="B", name="iPad")
    item = _item(letter="C")
    store.put(items.Name(1, item["id"]).path("B"), items.seal(key, item))

    assert intake.take_in_store(store, key) == 0


# -- The file of K08b --------------------------------------------------------------


def test_a_kept_file_is_read_in_once(data_dir, key, categories):
    first, second = _item(seq=1), _item(seq=2, supplier="Albert Heijn")
    data = items.bundle(key, "B", [first, second])

    assert intake.take_in_bundle(key, data, "B") == 2
    assert intake.take_in_bundle(key, data, "B") == 0
    with pytest.raises(items.ItemError):
        intake.take_in_bundle(key, data, "C")
    from huismus.devices.copy import new_identity

    with pytest.raises(items.ItemError):
        intake.take_in_bundle(new_identity(), data, "B")


# -- The outbox of a viewer ------------------------------------------------------


@pytest.fixture
def on_viewer(data_dir, tmp_path, key):
    identity.become_viewer("B")
    device_state.save(
        device_state.State(
            place=FOLDER,
            folder=str(tmp_path / "Apparaten"),
            first_done=True,
            identity=key,
            main_name="Huismus thuis",
        )
    )
    return FolderStore(tmp_path / "Apparaten")


def _expense_here(category=None) -> Expense:
    expense = create_expense(
        [ExpenseLineInput("Retour", 2340, 193, category, "9")],
        date=date(2026, 12, 1),
        supplier="NS",
    )
    Attachment.objects.create(expense=expense, file=_file(), kind="receipt")
    return expense


def _file():
    from django.core.files.base import ContentFile

    return ContentFile(PNG, name="bon.png")


def test_an_expense_on_a_viewer_waits_for_the_cloud_then_for_the_main_device(on_viewer, key):
    expense = _expense_here()

    item = outbox.add_expense(expense)

    assert expense.onderweg_id == uuid.UUID(item["id"])
    assert outbox.states() == {item["id"]: outbox.NOT_IN_CLOUD}
    assert not outbox.may_empty()
    assert outbox.upload(on_viewer, key, "B") == 1
    assert outbox.states() == {item["id"]: outbox.NOT_ON_MAIN}
    assert outbox.may_empty()
    stored = items.open_sealed(key, on_viewer.get(items.Name(1, item["id"]).path("B"), 10**7))
    assert stored == item
    assert items.files_of(stored) == [("bon.png", PNG)]
    assert outbox.upload(on_viewer, key, "B") == 0  # once


def test_a_category_not_in_the_copy_goes_as_a_new_one(on_viewer):
    outbox._write_json(outbox.folder() / "categorieen.json", ["reiskosten"])
    known = ExpenseCategory.objects.create(name="Reiskosten")
    made_here = ExpenseCategory.objects.create(name="Parkeren")

    first = outbox.add_expense(_expense_here(known))
    second = outbox.add_expense(_expense_here(made_here))

    assert first[items.EXPENSE]["lines"][0]["new_category"] is False
    assert second[items.EXPENSE]["lines"][0]["new_category"] is True


def test_after_a_copy_an_item_not_taken_comes_back_and_a_taken_one_goes(on_viewer, key):
    waits, taken = _expense_here(), _expense_here()
    waiting_item, taken_item = outbox.add_expense(waits), outbox.add_expense(taken)
    outbox.upload(on_viewer, key, "B")
    # The new copy: the main device's database, which has neither expense
    # of this device, but knows what it took over.
    Attachment.objects.all().delete()
    Expense.objects.all().delete()
    RoadItem.objects.create(
        item_id=taken_item["id"],
        letter="B",
        seq=2,
        kind="expense",
        made_at=timezone.now(),
        state=RoadItem.TAKEN,
    )

    outbox.after_copy()

    back = Expense.objects.get()
    assert back.onderweg_id == uuid.UUID(waiting_item["id"])
    assert back.attachments.get().file.read() == PNG
    assert [entry["id"] for entry in outbox.entries()] == [waiting_item["id"]]
    taken_path = items.Name(2, taken_item["id"]).path("B")
    assert on_viewer.names("B/uit") == sorted(
        [items.Name(1, waiting_item["id"]).path("B").split("/")[-1], taken_path.split("/")[-1]]
    )
    outbox.upload(on_viewer, key, "B")  # the next round cleans up the store
    assert on_viewer.names("B/uit") == [items.Name(1, waiting_item["id"]).path("B").split("/")[-1]]


def test_what_the_main_device_could_not_take_says_so_on_the_viewer(on_viewer, key):
    item = outbox.add_expense(_expense_here())
    outbox.upload(on_viewer, key, "B")
    RoadItem.objects.create(
        item_id=item["id"],
        letter="B",
        seq=1,
        kind="expense",
        made_at=timezone.now(),
        state=RoadItem.WAITING,
        reason=intake.CATEGORY,
    )

    assert outbox.states() == {item["id"]: outbox.WAITING}


def test_keeping_as_a_file_lets_this_device_be_emptied(on_viewer, key):
    item = outbox.add_expense(_expense_here())
    assert not outbox.may_empty()

    data = outbox.bundle(key)
    outbox.mark_kept()

    assert outbox.may_empty()
    assert items.open_bundle(key, data) == ("B", [item])


# -- The whole way: viewer, cloud, main device, copy back ---------------------------


@pytest.mark.django_db(transaction=True)
def test_from_the_road_to_the_main_device_and_back(data_dir, tmp_path, with_code, quick_code):
    from huismus.devices import pairing
    from tests.devices.conftest import RECOVERY_CODE

    cloud = tmp_path / "Dropbox" / "Apparaten"
    cloud.parent.mkdir()
    store = FolderStore(cloud)
    sync.turn_on(FOLDER, str(cloud))
    ExpenseCategory.objects.create(name="Reiskosten")
    sync.main_round()
    pairing.claim(store, pairing.new_code(store, "Huismus thuis").code, RECOVERY_CODE, "iPad")
    sync.main_round()  # adds B
    main_state = device_state.load()

    identity.become_viewer("B")
    device_state.save(device_state.State(place=FOLDER, folder=str(cloud), installation="ipad"))
    assert sync.viewer_round() is True
    expense = _expense_here(ExpenseCategory.objects.get())
    item = outbox.add_expense(expense)
    sync.viewer_round()
    assert outbox.states() == {item["id"]: outbox.NOT_ON_MAIN}
    viewer_state = device_state.load()

    # The main device: the database as it was there (without this expense).
    identity.set_this_device_letter("A")
    device_state.save(main_state)
    Attachment.objects.all().delete()
    Expense.objects.all().delete()
    assert sync.main_round() is True
    taken = Expense.objects.get(onderweg_id=item["id"])
    assert taken.amount_cents == 2340

    identity.become_viewer("B")
    device_state.save(viewer_state)
    assert sync.viewer_round() is True
    assert outbox.entries() == []
    assert Expense.objects.get().onderweg_id == uuid.UUID(item["id"])
    assert outbox.states() == {}


# -- Pages ----------------------------------------------------------------------------


def test_a_viewer_adds_an_expense_with_the_ordinary_form(client, on_viewer, monkeypatch):
    _login(client)
    ExpenseCategory.objects.create(name="Reiskosten")
    monkeypatch.setattr(sync, "run_in_background", lambda work: None)

    response = client.post(
        reverse("expenses:create"),
        {
            "date": date.today().isoformat(),  # the list shows this year
            "supplier": "NS",
            "description": "",
            "lines-TOTAL_FORMS": "1",
            "lines-INITIAL_FORMS": "0",
            "lines-MIN_NUM_FORMS": "1",
            "lines-MAX_NUM_FORMS": "1000",
            "lines-0-description": "Retour",
            "lines-0-amount_cents": "23,40",
            "lines-0-vat_info_cents": "1,93",
            "lines-0-vat_rate": "9",
            "lines-0-category": str(ExpenseCategory.objects.get().pk),
        },
        follow=True,
    )

    assert response.redirect_chain[-1][0] == reverse("expenses:list")
    page = response.content.decode()
    assert "Nog niet in je cloud" in page
    assert len(outbox.entries()) == 1
    # Its own page reads only, with its state.
    edit = client.get(reverse("expenses:edit", args=[Expense.objects.get().pk])).content.decode()
    assert "Nog niet in je cloud" in edit and "Wijzigen doe je op je hoofdapparaat" in edit


def test_offline_the_viewer_says_it_goes_later(client, on_viewer, monkeypatch):
    _login(client)
    device_state.update(offline=True)
    monkeypatch.setattr(sync, "run_in_background", lambda work: None)
    data = {
        "date": "2026-12-01",
        "supplier": "NS",
        "lines-TOTAL_FORMS": "1",
        "lines-INITIAL_FORMS": "0",
        "lines-MIN_NUM_FORMS": "1",
        "lines-MAX_NUM_FORMS": "1000",
        "lines-0-amount_cents": "23,40",
        "lines-0-vat_info_cents": "1,93",
        "lines-0-vat_rate": "9",
    }

    response = client.post(reverse("expenses:create"), data, follow=True)

    assert "Uitgave bewaard. Hij gaat mee zodra je online bent." in response.content.decode()


def test_adding_a_line_without_js_on_a_viewer_saves_nothing_yet(client, on_viewer, monkeypatch):
    _login(client)
    data = {
        "date": "2026-12-01",
        "supplier": "NS",
        "regel_toevoegen": "1",
        "lines-TOTAL_FORMS": "1",
        "lines-INITIAL_FORMS": "0",
        "lines-MIN_NUM_FORMS": "1",
        "lines-MAX_NUM_FORMS": "1000",
        "lines-0-amount_cents": "23,40",
        "lines-0-vat_info_cents": "1,93",
        "lines-0-vat_rate": "9",
    }

    response = client.post(reverse("expenses:create"), data)

    assert response.status_code == 200
    assert 'name="lines-1-amount_cents"' in response.content.decode()
    assert not Expense.objects.exists() and outbox.entries() == []


def test_the_main_device_shows_what_waits_and_takes_it_over_by_hand(client, data_dir):
    _login(client)
    Contact.objects.create(company_name="Café De Zwaluw")  # not the welcome
    Device.objects.create(letter="B", name="iPad")
    item = _item(supplier="Shell Utrecht")
    row = intake.take_in(item)  # Reiskosten doesn't exist here

    home = client.get(reverse("home")).content.decode()
    assert "1 ding van je iPad is niet overgenomen." in home
    index = client.get(reverse("devices:index")).content.decode()
    assert "Niet overgenomen" in index and "Shell Utrecht" in index
    assert "De categorie Reiskosten bestaat hier niet meer" in index

    form = client.get(reverse("devices:take_over", args=[row.item_id])).content.decode()
    assert "Van je iPad" in form and "bon.png" in form
    post = {
        "date": "2026-12-01",
        "supplier": "Shell Utrecht",
        "lines-TOTAL_FORMS": "1",
        "lines-INITIAL_FORMS": "0",
        "lines-MIN_NUM_FORMS": "1",
        "lines-MAX_NUM_FORMS": "1000",
        "lines-0-amount_cents": "23,40",
        "lines-0-vat_info_cents": "1,93",
        "lines-0-vat_rate": "9",
        "lines-0-new_category": "Brandstof",
    }
    response = client.post(reverse("devices:take_over", args=[row.item_id]), post)

    expense = Expense.objects.get(onderweg_id=item["id"])
    assert response.url == reverse("expenses:edit", args=[expense.pk])
    assert expense.attachments.get().file.read() == PNG
    row.refresh_from_db()
    assert row.state == RoadItem.TAKEN and row.expense == expense and not row.file
    assert "niet overgenomen" not in client.get(reverse("home")).content.decode()
    page = client.get(reverse("devices:device", args=["B"])).content.decode()
    assert "Deze week overgenomen" in page and "Shell Utrecht" in page


def test_the_main_device_reads_in_a_kept_file(client, data_dir, key, categories):
    _login(client)
    Device.objects.create(letter="B", name="iPad")
    device_state.save(device_state.State(identity=key))
    from django.core.files.uploadedfile import SimpleUploadedFile

    data = items.bundle(key, "B", [_item()])
    upload = SimpleUploadedFile("huismus-onderweg-B.age", data)
    response = client.post(
        reverse("devices:read_file", args=["B"]), {"bestand": upload}, follow=True
    )

    assert "1 ding ingelezen." in response.content.decode()
    assert Expense.objects.count() == 1
    other = SimpleUploadedFile("x.age", items.bundle(key, "C", [_item(letter="C")]))
    response = client.post(
        reverse("devices:read_file", args=["B"]), {"bestand": other}, follow=True
    )
    assert "Dit bestand is van een ander apparaat." in response.content.decode()


def test_unlinked_without_the_cloud_keeps_it_as_a_file_first(client, on_viewer, key, tmp_path):
    _login(client)
    outbox.add_expense(_expense_here())
    device_state.update(unlinked=True, folder=str(tmp_path / "weg" / "Apparaten"))

    page = client.get(reverse("devices:unlinked")).content.decode()

    assert "1 ding staat nog niet in je cloud." in page and "Bewaren als bestand" in page
    assert 'commandfor="opnieuw"' not in page  # not while something isn't in the cloud
    refused = client.post(reverse("devices:relink"), follow=True).content.decode()
    assert "Bewaar eerst als bestand" in refused
    kept = client.get(reverse("devices:keep_file"))
    assert kept["Content-Disposition"].startswith('attachment; filename="huismus-onderweg-B-')
    assert items.open_bundle(key, kept.content)[0] == "B"
    assert outbox.may_empty()


def test_unlinked_with_the_cloud_says_it_is_there(client, on_viewer, key):
    _login(client)
    outbox.add_expense(_expense_here())
    device_state.update(unlinked=True)

    page = client.get(reverse("devices:unlinked")).content.decode()

    assert "Wat je hier deed, staat in je cloud. Je hoofdapparaat neemt het nog over." in page
    assert outbox.not_in_cloud() == 0


def test_made_at_is_kept(data_dir, categories):
    row = intake.take_in(_item())
    assert row.made_at == datetime.fromisoformat("2026-11-30T14:05:00+00:00")


def test_before_a_copy_said_which_categories_there_are_none_counts_as_new(on_viewer):
    """Safer to wait on the main device than to make a category there."""
    made_here = ExpenseCategory.objects.create(name="Parkeren")

    item = outbox.add_expense(_expense_here(made_here))

    assert item[items.EXPENSE]["lines"][0]["new_category"] is False


def test_unlinked_a_backup_back_waits_until_nothing_is_lost(client, on_viewer, key):
    _login(client)
    outbox.add_expense(_expense_here())
    device_state.update(unlinked=True, folder="/nergens/Apparaten")

    response = client.get(reverse("business:backups_restore"))

    assert response.url == reverse("devices:unlinked")
    outbox.mark_kept()
    assert client.get(reverse("business:backups_restore")).status_code == 200


def test_an_unlinked_viewer_still_sends_what_it_added(on_viewer, key, with_code, quick_code):
    item = outbox.add_expense(_expense_here())
    device_state.update(unlinked=True)

    sync.viewer_round()

    assert on_viewer.names("B/uit") == [items.Name(1, item["id"]).path("B").split("/")[-1]]


def test_unlinking_itself_sends_first(client, on_viewer, key):
    _login(client)
    item = outbox.add_expense(_expense_here())

    client.post(reverse("devices:unlink_self"))

    assert on_viewer.names("B/uit") == [items.Name(1, item["id"]).path("B").split("/")[-1]]
    assert device_state.load().unlinked


def test_an_e_invoice_is_refused_on_a_viewer(client, on_viewer):
    from django.core.files.uploadedfile import SimpleUploadedFile

    _login(client)
    xml = SimpleUploadedFile("factuur.xml", b"<Invoice/>", content_type="application/xml")

    response = client.post(
        reverse("expenses:create"),
        {
            "date": "2026-12-01",
            "lines-TOTAL_FORMS": "1",
            "lines-INITIAL_FORMS": "0",
            "lines-MIN_NUM_FORMS": "1",
            "lines-MAX_NUM_FORMS": "1000",
            "receipt-file": xml,
        },
    )

    assert "Een e-factuur lees je in op je hoofdapparaat." in response.content.decode()
    assert not Expense.objects.exists() and not Attachment.objects.exists()


@pytest.mark.django_db(transaction=True)
def test_turning_off_takes_over_what_is_in_the_cloud_first(
    data_dir, tmp_path, with_code, quick_code, categories
):
    cloud = tmp_path / "Dropbox" / "Apparaten"
    cloud.parent.mkdir()
    store = FolderStore(cloud)
    sync.turn_on(FOLDER, str(cloud))
    sync.main_round()
    Device.objects.create(letter="B", name="iPad")
    item = _item()
    store.put(items.Name(1, item["id"]).path("B"), items.seal(device_state.load().identity, item))

    sync.turn_off()

    assert Expense.objects.get().onderweg_id == uuid.UUID(item["id"])
    assert not device_state.load().is_on


def test_a_viewer_is_not_told_it_can_read_in_an_e_invoice(client, on_viewer):
    """A viewer refuses an e-invoice and has no Verwerken, so Nieuwe uitgave
    doesn't offer either (seen on the iPad in the simulator, #74 6d-3)."""
    _login(client)

    page = client.get(reverse("expenses:create")).content.decode()

    assert "of kies een bestand · JPG, PNG, HEIC of PDF" in page
    assert "e-factuur (XML)" not in page
    assert "Verwerken" not in page.split('id="uitgave-form"')[1].split("</form>")[0]


def test_in_the_app_the_receipt_is_a_jpg_png_or_pdf(client, on_viewer, settings):
    """The app for iPhone and iPad takes no HEIC or XML as a file (6b)."""
    settings.HUISMUS_MAKES_FILES = False
    _login(client)

    page = client.get(reverse("expenses:create")).content.decode()

    assert "of kies een bestand · JPG, PNG of PDF" in page
    assert "HEIC" not in page.split('id="uitgave-form"')[1].split("</form>")[0]


def test_the_project_comes_along_from_the_road(data_dir, categories):
    """#234: by name, as the category; one the main device doesn't have, or
    an item from a phone from before it, leaves the line without."""
    from huismus.expenses.models import Project

    workshops = Project.at_the_bottom("Workshops")
    line = _item()[items.EXPENSE]["lines"][0]
    intake.take_in(_item(lines=[{**line, "project": "workshops"}]))
    intake.take_in(_item(seq=2, lines=[{**line, "project": "Molenpad"}]))
    intake.take_in(_item(seq=3, lines=[line]))

    assert [line.project for line in ExpenseLine.objects.order_by("pk")] == [workshops, None, None]
    assert Project.objects.count() == 1


def test_an_expense_on_the_road_names_its_project(data_dir, categories):
    from huismus.expenses.lines import ExpenseLineInput, create_expense
    from huismus.expenses.models import Project

    workshops = Project.at_the_bottom("Workshops")
    expense = create_expense(
        [ExpenseLineInput("Zaal", 1210, None, categories, project=workshops)],
        date=date(2026, 12, 1),
    )

    item = items.expense_item(
        expense, letter="B", seq=1, item_id=str(uuid.uuid4()), files=[], known_categories=None
    )

    assert item[items.EXPENSE]["lines"][0]["project"] == "Workshops"
