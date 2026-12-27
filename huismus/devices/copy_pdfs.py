# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The PDFs in the copy, for a viewer that makes none (issue #74, step 6b;
docs/plannen/74-synchroniseren.md, "Stap 6b"; product-owner agent
2026-12-03, A and the requirements of 6b).

Huismus makes the PDF of an issued document from its snapshots at every
click (documents.pdf.render_pdf): it isn't in the administration, so not
in the copy either. The app for iPhone and iPad can't make one
(core.abilities). It says so in its "laatst gezien" file in the cloud
(devices.pairing.say_seen); while such a viewer is linked, the main device
puts the PDF of each issued document and sent quote here, in
DATA_DIR/devices-pdf/, and the copy takes them along as it takes receipts
(devices.copy.write). "devices" at the start: never in a backup
(core.backup), as they are made again from the snapshots.

One per version of a document: the name holds a hash of what the PDF
depends on (its updated_at changes with anything that changes it: an
issued document only by "Toch bewerken" and issuing again), and the
current logo for a snapshot without one: either makes a new one, and the
old one goes. At most PER_ROUND
per round, newest first, so a round stays short on a Pi; a document made
on the road or that a viewer asked to mail comes first and doesn't count
(requirement 5): the Pdf button then comes with "Gemaild".
"""

import hashlib
import json
import logging
import re
from pathlib import Path

from django.conf import settings
from django.db.models import Q

from huismus.core.private_files import write_owner_only

logger = logging.getLogger("huismus.devices")

FOLDER = "devices-pdf"
# name_for() makes these, and only these come in from a copy (devices.copy).
NAME = re.compile(r"\d{1,12}-[0-9a-f]{20}\.pdf")
VIEWERS_FILE = "devices-zonder-pdf.json"
PER_ROUND = 25
PDF_STATUSES = ("issued", "sent", "accepted", "declined", "expired")


def folder() -> Path:
    return Path(settings.DATA_DIR) / FOLDER


def name_for(document) -> str:
    """The file name of this version of the document's PDF."""
    from huismus.business.letterhead import of_document as letterhead_of
    from huismus.documents.pdf import logo_of

    logo = ""
    if not (document.business_snapshot or {}).get("logo_base64"):
        # Without a logo of its own, the PDF shows the current one
        # (SPEC.md invariant 4).
        logo = hashlib.sha256(str(logo_of(document).get("logo_base64", "")).encode()).hexdigest()
    parts = [document.kind, document.number, document.status, document.updated_at.isoformat(), logo]
    # A letterhead that was gone and is back makes another PDF.
    letterhead = letterhead_of(document)
    if letterhead:
        parts.append(f"{letterhead.sha256} {bool(letterhead.path)}")
    digest = hashlib.sha256("\n".join(parts).encode()).hexdigest()[:20]
    return f"{document.pk}-{digest}.pdf"


def find(document) -> Path | None:
    """This version's PDF from the copy, on a viewer; None while the main
    device hasn't made it yet."""
    path = folder() / name_for(document)
    return path if path.is_file() else None


def files() -> dict[str, Path]:
    """The PDFs as the copy names them: path below DATA_DIR -> file."""
    base = Path(settings.DATA_DIR)
    if not folder().is_dir():
        return {}
    return {
        path.relative_to(base).as_posix(): path
        for path in sorted(folder().glob("*.pdf"))
        if path.is_file() and not path.is_symlink()
    }


# -- The main device -------------------------------------------------------------------


def viewers_without_pdf() -> set[str]:
    try:
        data = json.loads((Path(settings.DATA_DIR) / VIEWERS_FILE).read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return set()
    if not isinstance(data, list):
        return set()
    return {letter for letter in data if isinstance(letter, str)}


def remember_viewers(letters: set[str]) -> None:
    write_owner_only(Path(settings.DATA_DIR) / VIEWERS_FILE, json.dumps(sorted(letters)))


def _documents():
    from huismus.documents.models import Document

    # One with its original PDF (imported, or from the road with one) has
    # that one in the copy already.
    return Document.objects.filter(status__in=PDF_STATUSES).exclude(
        attachments__kind="original_pdf"
    )


def make_missing(*, per_round: int = PER_ROUND, render=None) -> int:
    """The PDFs a viewer without one still lacks; removes those of an
    older version. Nothing while no such viewer is linked, and then the
    folder goes (requirement 6). Returns how many were made."""
    from huismus.documents.pdf import render_pdf

    from .models import MAIN_LETTER, Device

    render = render or render_pdf
    linked = set(
        Device.objects.exclude(letter=MAIN_LETTER)
        .filter(unlinked_at=None)
        .values_list("letter", flat=True)
    )
    if not viewers_without_pdf() & linked:
        if folder().is_dir():
            for path in folder().glob("*.pdf"):
                path.unlink(missing_ok=True)
        return 0
    folder().mkdir(exist_ok=True)
    present = {path.name for path in folder().glob("*.pdf")}
    documents = list(_documents().distinct().order_by("-issue_date", "-pk"))
    wanted = {name_for(document): document for document in documents}
    for name in present - set(wanted):
        (folder() / name).unlink(missing_ok=True)
    missing = [(name, document) for name, document in wanted.items() if name not in present]
    first = {
        pk
        for pk in _documents()
        .filter(Q(onderweg_id__isnull=False) | Q(emails__onderweg_id__isnull=False))
        .values_list("pk", flat=True)
    }
    urgent = [entry for entry in missing if entry[1].pk in first]
    rest = [entry for entry in missing if entry[1].pk not in first][:per_round]
    made = 0
    for name, document in urgent + rest:
        try:
            content = render(document)
        except Exception:
            # One that fails doesn't stop the others; the viewer shows the
            # sentence of stand 2 for it, and the next round tries again.
            logger.exception("Pdf van %s voor de kopie maken mislukt", document.number)
            continue
        write_owner_only(folder() / name, content)
        made += 1
    return made
