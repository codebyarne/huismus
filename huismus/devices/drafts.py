# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Drafts made on a viewer (issue #74, step 5c), split from devices.outbox.

A copy of the main device replaces the viewer's database, drafts and all.
keep_drafts() saves this device's own drafts in the outbox's folder just
before (devices.apply), and restore_drafts() puts them back after
(outbox.after_copy), with their ids: lift_ids() makes sure a document made
here never gets an id a copy uses. They are this device's only: never in
the cloud, a copy or a backup.
"""

import json
import logging

from django.db import transaction

from . import identity, items, outbox

logger = logging.getLogger("huismus.devices")

DRAFTS = "concepten.json"
# Drafts that couldn't be put back after a copy: kept for the next one.
DRAFTS_LEFT = "concepten-niet-terug.json"
# Drafts whose customer is gone on the main device (product-owner agent
# 2026-12-03): the editor says so.
CUSTOMER_GONE = "klant-weg.json"
# Ids from here up are this viewer's own (lift_ids): a copy's rows have
# lower ones, so a draft keeps its id, and the editor its address, when a
# copy comes in.
OWN_IDS = 1_000_000_000
OWN_ID_TABLES = ("documents_document", "documents_documentline")


def _draft_values(instance, skip=()) -> dict:
    from django.core.serializers.json import DjangoJSONEncoder

    values = {}
    for field in instance._meta.concrete_fields:
        if field.primary_key or field.name in skip or field.is_relation:
            continue
        values[field.name] = getattr(instance, field.attname)
    return json.loads(json.dumps(values, cls=DjangoJSONEncoder))


def keep_drafts() -> None:
    """Before a copy replaces the database (devices.apply, behind its gate):
    every draft made here, with its lines, its customer and its id. They
    are this device's only ("Alleen op dit apparaat"): never in the cloud,
    a copy or a backup. A draft that couldn't be put back last time stays."""
    from .items import customer_ref
    from .road_documents import own_drafts

    if not identity.is_viewer():
        return
    kept = []
    outbox.settle()
    sent = {
        entry["id"] for entry in outbox.entries() if outbox.load(entry).get("kind") == items.DRAFT
    }
    for document in own_drafts().select_related("contact"):
        if str(document.onderweg_id) in sent:
            # Gone to the main device when this phone was linked (step 6e).
            continue
        kept.append(
            {
                "pk": document.pk,
                "document": _draft_values(document),
                "customer": customer_ref(document.contact) if document.contact else None,
                "lines": [
                    {
                        "pk": line.pk,
                        "line": _draft_values(line),
                        # A relation, so not in the values: by name (#550).
                        "project": line.project.name if line.project else "",
                    }
                    for line in document.lines.select_related("project").order_by(
                        "position", "pk"
                    )
                ],
            }
        )
    here = {draft["document"]["onderweg_id"] for draft in kept}
    for draft in outbox._read_json(outbox.folder() / DRAFTS_LEFT, []):
        if draft["document"]["onderweg_id"] not in here:
            kept.append(draft)
    outbox._write_json(outbox.folder() / DRAFTS, kept)


def restore_drafts() -> None:
    """After a copy (after_copy): the drafts made here back, with their ids.
    One whose customer is gone on the main device stays, without a
    customer (product-owner agent 2026-12-03); an archived one stays
    chosen."""
    left, customer_gone = [], set(outbox._read_json(outbox.folder() / CUSTOMER_GONE, []))
    for draft in outbox._read_json(outbox.folder() / DRAFTS, []):
        try:
            if _restore_draft_without_customer(draft):
                customer_gone.add(draft["document"]["onderweg_id"])
        except Exception:
            logger.exception("Concept terugzetten mislukt")
            left.append(draft)
    outbox._write_json(outbox.folder() / DRAFTS_LEFT, left)
    outbox._write_json(outbox.folder() / CUSTOMER_GONE, sorted(customer_gone))


def _restore_draft_without_customer(draft: dict) -> bool:
    """One draft back. True when it had a customer who is gone here."""
    from huismus.contacts.models import Contact
    from huismus.documents.models import Document, DocumentLine
    from huismus.expenses.models import Project

    from .road_forms import customer_of_the_road

    values = dict(draft["document"])
    if Document.objects.filter(onderweg_id=values["onderweg_id"]).exists():
        return False
    ref = draft.get("customer")
    contact = None
    if ref:
        if "item" in ref:
            contact = customer_of_the_road(ref)
        else:
            contact = Contact.objects.filter(pk=ref.get("id")).first()
    pk = draft["pk"] if not Document.objects.filter(pk=draft["pk"]).exists() else None
    with transaction.atomic():
        document = Document(pk=pk, contact=contact)
        _set_values(document, values)
        document.save()
        for entry in draft["lines"]:
            line_pk = entry["pk"]
            if DocumentLine.objects.filter(pk=line_pk).exists():
                line_pk = None
            line = DocumentLine(pk=line_pk, document=document)
            _set_values(line, entry["line"])
            line.project = Project.named(entry.get("project") or "")
            line.save()
    return bool(ref) and contact is None


def _set_values(instance, values: dict) -> None:
    for field in instance._meta.concrete_fields:
        if field.name in values and not field.primary_key and not field.is_relation:
            setattr(instance, field.attname, field.to_python(values[field.name]))


def customer_gone(document) -> bool:
    """The editor's "De klant van dit concept bestaat niet meer op je
    hoofdapparaat.": a draft of this device that lost its customer."""
    return (
        document.contact_id is None
        and document.onderweg_id is not None
        and str(document.onderweg_id) in outbox._read_json(outbox.folder() / CUSTOMER_GONE, [])
    )


def drafts_here() -> int:
    """How many drafts are on this device only (K08, K10)."""
    from .road_documents import own_drafts

    return own_drafts().count()


def lift_ids() -> None:
    """New rows of a document or line made here get ids from OWN_IDS up
    (SQLite's AUTOINCREMENT counter), never one a copy uses."""
    from django.db import connection

    with connection.cursor() as cursor:
        for table in OWN_ID_TABLES:
            cursor.execute("SELECT seq FROM sqlite_sequence WHERE name = %s", [table])
            row = cursor.fetchone()
            if row is None:
                cursor.execute(
                    "INSERT INTO sqlite_sequence (name, seq) VALUES (%s, %s)", [table, OWN_IDS]
                )
            elif row[0] < OWN_IDS:
                cursor.execute(
                    "UPDATE sqlite_sequence SET seq = %s WHERE name = %s", [OWN_IDS, table]
                )
