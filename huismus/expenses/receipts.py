# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Validates an uploaded receipt file — a scanned or photographed
bonnetje, usually a PDF or a photo. Checked the same way huismus/business/logo.py
checks a logo: by actually parsing the claimed format, not by trusting
the extension or the browser-supplied content-type.

Deliberately not shared with huismus/business/logo.py despite the overlap
(Pillow's verify() block especially): huismus/business/logo.py lives in the
`business` app and expenses shouldn't depend on it for something this
small, and the two validators differ in every accepted format (PDF and
no SVG here, no PDF and SVG there) and size limit. A shared helper would
need parameters for both, which is more machinery than two ~20-line
validators justify.

A HEIC photo (what an iPhone takes) is accepted too, and stored as a JPG
(stored_receipt): browsers don't show HEIC, and everything after this
(viewing, the export, the AI assistant) then sees an ordinary photo.
Choices in huismus-intern/besluiten.md, 2026-11-05, "HEIC-foto's".
"""

import hashlib
from io import BytesIO
from pathlib import PurePath

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.utils.translation import gettext_lazy as _
from PIL import Image, ImageOps, UnidentifiedImageError

from huismus.core import abilities
from huismus.imports.ubl import UblReadError, parse_root

# Lets Pillow open HEIC/HEIF, everywhere in the process: also where a logo
# is checked (huismus/business/logo.py), which refuses it because it is
# none of the formats a logo may be. Pillow's limit on pixels applies to a
# HEIC as to any image. Huismus only reads them, it never writes one. Not in
# the app for iPhone and iPad: it has no pillow-heif and reads no HEIC
# (core/abilities.py).
if abilities.makes_files():
    import pillow_heif

    pillow_heif.register_heif_opener()

MAX_RECEIPT_BYTES = 10 * 1024 * 1024  # scans/photos run bigger than a logo
HEIF_EXTENSIONS = {"heic", "heif"}
RASTER_FORMATS = {"png": "PNG", "jpg": "JPEG", "jpeg": "JPEG"} | {
    extension: "HEIF" for extension in HEIF_EXTENSIONS
}
# A HEIC becomes a JPG of at most this many pixels on the long side: an
# iPhone's ordinary 12 MP photo keeps its size, a 24 or 48 MP one shrinks
# and stays readable.
# A photo's long side and its JPG quality, as app.js's photo-first upload.
PHOTO_LONG_SIDE = 2000
JPEG_QUALITY = 80


def sha256_of(uploaded_file) -> str:
    digest = hashlib.sha256()
    for chunk in uploaded_file.chunks():
        digest.update(chunk)
    uploaded_file.seek(0)
    return digest.hexdigest()


def validate_receipt(uploaded_file):
    """Raises ValidationError if the file isn't actually what its
    extension claims."""
    if uploaded_file.size > MAX_RECEIPT_BYTES:
        raise ValidationError(
            _("Dit bonnetje is groter dan %(max_mb)s MB. Kies een kleiner bestand."),
            params={"max_mb": MAX_RECEIPT_BYTES // (1024 * 1024)},
        )

    extension = uploaded_file.name.rsplit(".", 1)[-1].lower() if "." in uploaded_file.name else ""
    if not abilities.makes_files() and (extension == "xml" or extension in HEIF_EXTENSIONS):
        # The app for iPhone and iPad reads no HEIC (pillow-heif) and no
        # e-invoice (lxml); its photo picker gives a JPG (issue #74, step 6b).
        raise ValidationError(_("Kies een PDF-, PNG- of JPG-bestand."))
    data = uploaded_file.read()
    uploaded_file.seek(0)

    if extension == "pdf":
        if not data.startswith(b"%PDF-"):
            raise ValidationError(_("Huismus kan deze PDF niet openen. Kies een ander bestand."))
        return

    if extension == "xml":
        # An e-invoice (issue #378). Only well-formed XML, parsed without
        # entities (defusedxml); whether Huismus can fill an expense from
        # it is decided later (expenses.einvoice): if not, it is an
        # ordinary receipt.
        try:
            parse_root(data)
        except UblReadError as exc:
            raise ValidationError(
                _("Huismus kan dit xml-bestand niet openen. Kies een ander bestand.")
            ) from exc
        return

    expected_format = RASTER_FORMATS.get(extension)
    if expected_format is None:
        raise ValidationError(_("Kies een PDF-, PNG-, JPG-, HEIC- of XML-bestand."))

    try:
        image = Image.open(BytesIO(data))
        image.verify()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValidationError(
            _("Huismus kan deze afbeelding niet openen. Kies een ander bestand.")
        ) from exc

    # An iPhone's HDR photo is a JPG with a second picture in it (its gain
    # map); Pillow calls that MPO, every browser shows it as a JPG (owner,
    # TestFlight 2026-12-18).
    if {"MPO": "JPEG"}.get(image.format, image.format) != expected_format:
        raise ValidationError(
            _(
                "De naam eindigt op .%(extension)s, maar het bestand is iets anders. "
                "Kies een ander bestand."
            ),
            params={"extension": extension},
        )


def _extension(name: str) -> str:
    return PurePath(name).suffix.lower().lstrip(".")


def stored_receipt(uploaded_file):
    """The file Huismus keeps for a receipt that passed validate_receipt.
    A photo is kept at most PHOTO_LONG_SIDE pixels on its long side: a
    phone's photo of a receipt is 3 to 5 MB, and at 2000 pixels it still
    reads well (owner, 2026-12-18; the same size as the photo-first upload
    in app.js). So a HEIC always becomes a JPG, and a JPG bigger than that
    a smaller one; both upright and without their metadata (such as where
    the photo was taken). A smaller JPG, a PNG (often a screenshot) and a
    PDF are kept as they are. With the same versions of Pillow and
    pillow-heif the same photo gives the same JPG, so fetching it twice is
    seen as the same receipt; after an update of either, it may come in
    twice. Nothing is lost then, so that is accepted
    (huismus-intern/besluiten.md, "HEIC-foto's", point 2)."""
    extension = _extension(uploaded_file.name)
    if extension not in HEIF_EXTENSIONS and extension not in ("jpg", "jpeg"):
        return uploaded_file
    data = uploaded_file.read()
    uploaded_file.seek(0)
    try:
        with Image.open(BytesIO(data)) as photo:
            if extension not in HEIF_EXTENSIONS and max(photo.size) <= PHOTO_LONG_SIDE:
                return uploaded_file
            # A big JPG is unpacked at 1/2, 1/4 or 1/8, never below the size
            # that is kept: 13,000 x 13,000 pixels took 2 GB (#560).
            photo.draft(photo.mode, (PHOTO_LONG_SIDE, PHOTO_LONG_SIDE))
            image = ImageOps.exif_transpose(photo)
            icc_profile = photo.info.get("icc_profile")
            image = image.convert("RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValidationError(
            _("Huismus kan deze afbeelding niet openen. Kies een ander bestand.")
        ) from exc
    image.thumbnail((PHOTO_LONG_SIDE, PHOTO_LONG_SIDE))
    out = BytesIO()
    image.save(out, format="JPEG", quality=JPEG_QUALITY, icc_profile=icc_profile)
    if extension in HEIF_EXTENSIONS:
        return ContentFile(out.getvalue(), name=f"{PurePath(uploaded_file.name).stem}.jpg")
    if out.tell() >= len(data):
        return uploaded_file
    return ContentFile(out.getvalue(), name=uploaded_file.name)
