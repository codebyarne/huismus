# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where the series per device shows (issue #74, design ronde-74-onderweg,
S3): the filter "Reeks" and the sentence under Facturen and Offertes, the
card "Reeksen per apparaat" on Facturen en nummering, and the refusal of a
number format that starts like a device's series. All of it only once a
device next to the main device ever existed."""

from datetime import date

import pytest
from django.urls import reverse
from django.utils import timezone

from huismus.business.models import Settings
from huismus.devices.identity import set_this_device_letter
from huismus.devices.letters import add_device
from huismus.devices.models import Device
from huismus.devices.series import series_rows
from huismus.documents.models import Document
from tests.business.test_next_number_field import _facturen as facturen_form
from tests.business.test_views import _login

pytestmark = pytest.mark.django_db

YEAR = timezone.localdate().year
SETTINGS_PAGE = reverse("business:topic", args=["facturen"])


@pytest.fixture(autouse=True)
def data_dir(settings, tmp_path):
    settings.DATA_DIR = tmp_path
    return tmp_path


@pytest.fixture
def client_in(client):
    _login(client)
    settings = Settings.load()
    settings.invoice_number_format = "{year}-{seq:03d}"
    settings.quote_number_format = "OFF-{year}-{seq:03d}"
    settings.save()
    return client


def _issued(kind, number, customer="Klant BV", day=None):
    status = "sent" if kind == "quote" else "issued"
    return Document.objects.create(
        kind=kind,
        status=status,
        number=number,
        issue_date=day or date(YEAR, 1, 10),
        contact_snapshot={"display_name": customer},
    )


def _two_series():
    _issued("invoice", f"{YEAR}-013", "Ooievaar Advies")
    _issued("invoice", f"{YEAR}-014", "Studio Noordwind")
    _issued("invoice", f"B-{YEAR}-003", "Café De Zwaluw")
    _issued("quote", f"OFF-{YEAR}-005", "Zuiderlicht")
    _issued("quote", f"B-OFF-{YEAR}-001", "Bakkerij Jansen")


def _numbers(response, key):
    return [row.number for row in response.context[key]]


# --- Facturen and Offertes --------------------------------------------------


def test_without_another_device_there_is_no_filter_and_no_sentence(client_in):
    _issued("invoice", f"{YEAR}-001")
    page = client_in.get(reverse("documents:list")).content.decode()
    assert 'name="reeks"' not in page
    assert "Nummers met een letter vooraan" not in page


def test_the_invoice_list_filters_on_a_device_s_series(client_in):
    add_device("iPad")
    add_device("iPhone")
    _two_series()
    url = reverse("documents:list")

    page = client_in.get(url).content.decode()
    assert 'name="reeks"' in page
    assert "Alle reeksen" in page
    assert "iPad (B)" in page
    assert (
        "Nummers met een letter vooraan komen van een ander apparaat: "
        "B van je iPad, C van je iPhone." in page
    )
    assert len(client_in.get(url).context["documents"]) == 3

    ipad = client_in.get(url, {"reeks": "B"})
    assert _numbers(ipad, "documents") == [f"B-{YEAR}-003"]
    main = client_in.get(url, {"reeks": "A"})
    assert sorted(_numbers(main, "documents")) == [f"{YEAR}-013", f"{YEAR}-014"]
    # The tabs count what the filter shows, and their links keep it.
    tabs = ipad.context["tabs"]
    assert tabs[0]["count"] == 1
    assert "reeks=B" in tabs[0]["url"]
    # Something that is no series shows every series.
    assert len(client_in.get(url, {"reeks": "Q"}).context["documents"]) == 3


def test_the_quote_list_filters_on_a_device_s_series(client_in):
    add_device("iPad")
    _two_series()
    url = reverse("quotes:list")

    ipad = client_in.get(url, {"reeks": "B"})
    assert [quote.number for quote, _hint in ipad.context["quotes"]] == [f"B-OFF-{YEAR}-001"]
    main = client_in.get(url, {"reeks": "A"})
    assert [quote.number for quote, _hint in main.context["quotes"]] == [f"OFF-{YEAR}-005"]
    assert "B van je iPad." in ipad.content.decode()


def test_an_unlinked_device_s_numbers_keep_their_series(client_in):
    # The data win: unlinking doesn't hide its series.
    ipad = add_device("iPad")
    ipad.unlinked_at = timezone.now()
    ipad.save()
    _two_series()
    response = client_in.get(reverse("documents:list"), {"reeks": "B"})
    assert _numbers(response, "documents") == [f"B-{YEAR}-003"]


def test_the_filter_works_in_english(client_in):
    add_device("iPad")
    _two_series()
    page = client_in.get(reverse("documents:list"), HTTP_ACCEPT_LANGUAGE="en").content.decode()
    assert "All series" in page
    assert "Numbers with a letter in front come from another device: B from your iPad." in page


# --- Instellingen › Facturen en nummering ----------------------------------


def test_the_card_is_only_there_with_another_device(client_in):
    page = client_in.get(SETTINGS_PAGE).content.decode()
    assert "Reeksen per apparaat" not in page

    add_device("iPad")
    page = client_in.get(SETTINGS_PAGE).content.decode()
    assert "Reeksen per apparaat" in page


def test_the_card_shows_each_device_s_series(client_in):
    add_device("iPad")
    add_device("iPhone")
    _two_series()

    response = client_in.get(SETTINGS_PAGE)
    rows = response.context["series_rows"]
    assert [(row.letter, row.name, row.is_this) for row in rows] == [
        ("A", "Huismus thuis", True),
        ("B", "iPad", False),
        ("C", "iPhone", False),
    ]
    page = response.content.decode()
    assert f"Zonder letter · volgende factuur {YEAR}-001 · offerte OFF-{YEAR}-001" in page
    assert f"Laatste factuur B-{YEAR}-003 · offerte B-OFF-{YEAR}-001" in page
    assert "Nog geen nummers" in page
    assert "(dit apparaat)" in page
    assert "Een letter wordt nooit opnieuw uitgedeeld" in page


def test_on_a_linked_device_the_card_shows_its_own_next_numbers(client_in):
    add_device("iPad")
    _two_series()
    set_this_device_letter("B")
    # A viewer has no Instellingen › Facturen of its own any more (step 4,
    # devices.viewer_routes): the rows themselves.
    rows = series_rows(Settings.load())
    assert [(row.letter, row.is_this) for row in rows] == [("A", False), ("B", True)]
    assert rows[0].line == f"Laatste factuur {YEAR}-014 · offerte OFF-{YEAR}-005"
    # Nothing issued by B itself in its sequence row yet.
    assert rows[1].line == f"Volgende factuur B-{YEAR}-001 · offerte B-OFF-{YEAR}-001"


def test_the_card_in_english(client_in):
    add_device("iPad")
    page = client_in.get(SETTINGS_PAGE, HTTP_ACCEPT_LANGUAGE="en").content.decode()
    assert "Series per device" in page
    assert "Huismus at home" in page
    assert "No numbers yet" in page
    assert f"No letter · next invoice {YEAR}-001 · quote OFF-{YEAR}-001" in page


def test_a_new_format_that_starts_like_a_device_s_series_is_refused(client_in):
    add_device("iPad")
    response = client_in.post(SETTINGS_PAGE, facturen_form(invoice_number_format="B-{seq:04d}"))
    assert response.status_code == 200
    page = response.content.decode()
    assert "Een nummer dat met B- begint, is van je iPad. Laat het formaat anders beginnen." in (
        page
    )
    assert Settings.load().invoice_number_format == "{year}-{seq:03d}"

    english = client_in.post(
        SETTINGS_PAGE,
        facturen_form(quote_number_format="B-OFF-{seq:04d}"),
        HTTP_ACCEPT_LANGUAGE="en",
    ).content.decode()
    assert "A number that starts with B- belongs to your iPad." in english


def test_a_format_of_a_letter_never_given_out_is_fine(client_in):
    add_device("iPad")
    response = client_in.post(SETTINGS_PAGE, facturen_form(invoice_number_format="C-{seq:04d}"))
    assert response.status_code == 302
    # And C is no longer a free letter: the format can make C-.
    assert add_device("iPhone").letter == "D"
    assert Device.objects.count() == 2


def test_the_last_number_is_the_one_made_last_not_the_highest_text(client_in):
    # Without leading zeros "B-2026-9" sorts after "B-2026-10" as text.
    settings = Settings.load()
    settings.invoice_number_format = "{year}-{seq}"
    settings.save()
    add_device("iPad")
    _issued("invoice", f"B-{YEAR}-9")
    _issued("invoice", f"B-{YEAR}-10")
    rows = client_in.get(SETTINGS_PAGE).context["series_rows"]
    assert rows[1].line == f"Laatste factuur B-{YEAR}-10"
