# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Importing is something the main device does (issue #74): imported
numbers continue the main device's series, which only the main device
draws from (hard rule 3). A linked device refuses an import, on the page
and in the import itself."""

import pytest
from django.db import transaction
from django.urls import reverse

from huismus.contacts.models import Contact
from huismus.devices.identity import set_this_device_letter
from huismus.documents.models import Document, NumberSequence
from huismus.imports.commit import ImportOnLinkedDevice, continue_numbering
from huismus.imports.pipeline import run_import
from tests.imports.test_views import FIXTURES, _dry_run, _login, _uploaded_zip

pytestmark = pytest.mark.django_db

REFUSAL = "Importeren doe je op je hoofdapparaat."
# Since step 4 a viewer's server refuses the import pages before the view
# (devices.middleware, devices.viewer_routes: MAIN_ONLY).
PAGE_REFUSAL = "Dit doe je op je hoofdapparaat"


def _linked_with_a_copy():
    from huismus.devices import state as device_state

    set_this_device_letter("B")
    device_state.update(first_done=True, main_name="Huismus thuis")


@pytest.fixture(autouse=True)
def data_dir(settings, tmp_path):
    settings.DATA_DIR = tmp_path
    return tmp_path


def test_an_import_on_a_linked_device_is_refused_and_writes_nothing():
    set_this_device_letter("B")
    with pytest.raises(ImportOnLinkedDevice):
        run_import(FIXTURES / "lindeboom_communicatie_2019", commit=True)
    assert not Contact.objects.exists()
    assert not Document.objects.exists()


def test_continuing_the_numbering_on_a_linked_device_is_refused():
    from huismus.business.models import Settings

    set_this_device_letter("B")
    with pytest.raises(ImportOnLinkedDevice), transaction.atomic():
        continue_numbering(
            "invoice",
            "{year}-{seq:04d}",
            [(None, "2026-0042", "")],
            Settings.load(),
            label="facturen",
        )
    assert not NumberSequence.objects.exists()


def test_the_import_page_on_a_linked_device_says_where_to_import(client):
    _login(client)
    _linked_with_a_copy()
    response = client.get(reverse("imports:upload"), follow=True)
    assert PAGE_REFUSAL in response.content.decode()
    assert 'name="files"' not in response.content.decode()

    response = client.post(reverse("imports:upload"), {"files": _uploaded_zip()}, follow=True)
    assert response.status_code == 403
    assert PAGE_REFUSAL in response.content.decode()
    assert not Contact.objects.exists()


def test_a_dry_run_from_before_cannot_be_committed_on_a_linked_device(client):
    _login(client)
    data = _dry_run(client)
    _linked_with_a_copy()
    response = client.post(reverse("imports:commit"), data, follow=True)
    assert PAGE_REFUSAL in response.content.decode()
    assert not Contact.objects.exists()


def test_the_refusal_in_english(client):
    _login(client)
    _linked_with_a_copy()
    response = client.get(reverse("imports:upload"), follow=True, HTTP_ACCEPT_LANGUAGE="en")
    assert "Do this on your main device" in response.content.decode()
