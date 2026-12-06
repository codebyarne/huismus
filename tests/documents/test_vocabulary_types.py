# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The kinds and statuses as types (documents.models) say the same as the
lists the model validates against."""

from typing import get_args

from huismus.documents.models import (
    ALLOWED_STATUSES_BY_KIND,
    DOCUMENT_KIND_CHOICES,
    STATUS_CHOICES,
    DocumentKind,
    IssuableStatus,
    Kind,
    QuoteStatus,
    Status,
)


def test_the_types_match_what_the_model_allows():
    assert set(get_args(DocumentKind)) == {kind for kind, _label in DOCUMENT_KIND_CHOICES}
    assert set(get_args(QuoteStatus)) == ALLOWED_STATUSES_BY_KIND["quote"]
    assert set(get_args(IssuableStatus)) == ALLOWED_STATUSES_BY_KIND["invoice"]
    assert set(get_args(IssuableStatus)) == ALLOWED_STATUSES_BY_KIND["credit_note"]


def test_the_choices_keep_the_stored_values_and_labels():
    # The database holds these strings; the TextChoices must never change them.
    assert [value for value, _label in DOCUMENT_KIND_CHOICES] == [
        "quote",
        "invoice",
        "credit_note",
    ]
    assert [value for value, _label in STATUS_CHOICES] == [
        "draft",
        "sent",
        "accepted",
        "declined",
        "expired",
        "issued",
    ]
    assert Kind.INVOICE == "invoice" and Status.ISSUED == "issued"
