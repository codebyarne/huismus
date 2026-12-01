# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""An e-invoice is never handed to an AI: not to the user's AI service
(expenses.reading) and not to an AI assistant (assistants.tools), #378."""

import pytest
from django.core.files.base import ContentFile

from huismus.assistants import receipts
from huismus.assistants.tools.base import ToolError
from huismus.assistants.tools.expenses import list_receipts, read_receipt
from huismus.core.models import Attachment
from huismus.expenses import reading

pytestmark = pytest.mark.django_db


def _xml_in_tray():
    return Attachment.objects.create(
        file=ContentFile(b"<Invoice/>", name="factuur.xml"), kind="receipt"
    )


def test_the_assistant_neither_lists_nor_reads_an_xml():
    receipt = _xml_in_tray()
    assert list_receipts({})["receipts"] == []
    with pytest.raises(ToolError):
        read_receipt({"id": receipt.pk})


def test_reading_never_sends_an_xml():
    receipt = _xml_in_tray()
    assert not reading.receipts_to_read().exists()
    with pytest.raises(receipts.Unreadable):
        receipts.read(receipt)
