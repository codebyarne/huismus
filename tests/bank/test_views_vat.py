# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bank → Btw (issue #110): a waiting or skipped line is VAT paid to or
received from the Belastingdienst, undone from Geboekt."""

import pytest

from huismus.bank.models import BankTransaction
from huismus.business.models import Settings

from .test_reading import _camt, _read
from .test_views import PAGE, _settings, client  # noqa: F401
from .test_views_private import _debit_camt

pytestmark = pytest.mark.django_db

State = BankTransaction.State


@pytest.mark.parametrize(
    ("statement", "message", "label"),
    [
        (
            _debit_camt(),
            "Geboekt als betaalde btw.",
            "Btw betaald",
        ),
        (
            _camt(("5.00", "Belastingdienst", "x")),
            "Geboekt als btw die je terugkreeg.",
            "Btw teruggekregen",
        ),
    ],
)
def test_a_line_becomes_vat_and_can_be_undone(client, statement, message, label):  # noqa: F811
    _read(statement)
    line = BankTransaction.objects.get()
    assert f'action="/bank/{line.pk}/btw/"' in client.get(PAGE).content.decode()

    page = client.post(f"/bank/{line.pk}/btw/", {"terug": PAGE}, follow=True).content.decode()

    line.refresh_from_db()
    assert line.state == State.VAT
    assert message in page
    assert label in page.split('id="geboekt"')[1]

    client.post(f"/bank/{line.pk}/terugdraaien/", {"terug": PAGE})
    line.refresh_from_db()
    assert line.state == State.OPEN


def test_a_skipped_line_can_be_vat(client):  # noqa: F811
    _read(_debit_camt())
    line = BankTransaction.objects.get()
    client.post(f"/bank/{line.pk}/overslaan/", {"terug": PAGE})
    assert f"/bank/{line.pk}/btw/" in client.get("/bank/overgeslagen/").content.decode()
    client.post(f"/bank/{line.pk}/btw/", {"terug": PAGE})
    line.refresh_from_db()
    assert line.state == State.VAT


def test_twice_says_it_was_done_already(client):  # noqa: F811
    _read(_debit_camt())
    line = BankTransaction.objects.get()
    client.post(f"/bank/{line.pk}/btw/", {"terug": PAGE})
    page = client.post(f"/bank/{line.pk}/btw/", {"terug": PAGE}, follow=True)
    assert "Deze regel was al verwerkt." in page.content.decode()


def test_no_button_for_who_never_charged_vat(client):  # noqa: F811
    settings = Settings.load()
    settings.kor_enabled = True
    settings.save()
    _read(_debit_camt())
    assert "/btw/" not in client.get(PAGE).content.decode()
