# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
from io import BytesIO

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from huismus.expenses import receipts
from huismus.expenses.receipts import MAX_RECEIPT_BYTES, stored_receipt, validate_receipt


def _png_bytes():
    buffer = BytesIO()
    Image.new("RGB", (4, 4), color="red").save(buffer, format="PNG")
    return buffer.getvalue()


def _jpeg_bytes():
    buffer = BytesIO()
    Image.new("RGB", (4, 4), color="blue").save(buffer, format="JPEG")
    return buffer.getvalue()


def test_accepts_valid_pdf():
    upload = SimpleUploadedFile("bon.pdf", b"%PDF-1.4 rest of file", content_type="application/pdf")
    validate_receipt(upload)  # must not raise


def test_accepts_valid_png():
    upload = SimpleUploadedFile("bon.png", _png_bytes(), content_type="image/png")
    validate_receipt(upload)  # must not raise


def test_accepts_valid_jpg():
    upload = SimpleUploadedFile("bon.jpg", _jpeg_bytes(), content_type="image/jpeg")
    validate_receipt(upload)  # must not raise


def test_rejects_content_that_does_not_match_extension():
    upload = SimpleUploadedFile("bon.png", _jpeg_bytes(), content_type="image/png")
    with pytest.raises(ValidationError):
        validate_receipt(upload)


def test_rejects_garbage_claiming_to_be_a_pdf():
    upload = SimpleUploadedFile("bon.pdf", b"not a pdf", content_type="application/pdf")
    with pytest.raises(ValidationError):
        validate_receipt(upload)


def test_rejects_garbage_claiming_to_be_an_image():
    upload = SimpleUploadedFile("bon.png", b"not an image", content_type="image/png")
    with pytest.raises(ValidationError):
        validate_receipt(upload)


def test_rejects_unsupported_extension():
    upload = SimpleUploadedFile("bon.gif", _png_bytes(), content_type="image/gif")
    with pytest.raises(ValidationError):
        validate_receipt(upload)


def test_rejects_oversized_file():
    oversized = b"%PDF-1.4" + b"0" * MAX_RECEIPT_BYTES
    upload = SimpleUploadedFile("bon.pdf", oversized, content_type="application/pdf")
    with pytest.raises(ValidationError):
        validate_receipt(upload)


# -- HEIC photos from an iPhone (huismus-intern/besluiten.md, 2026-11-05) ------


def _heic_bytes(size=(40, 20), color="green", orientation=None, gps=False):
    exif = Image.Exif()
    if orientation:
        exif[0x0112] = orientation
    if gps:
        exif[0x8825] = {2: (52.0, 1.0, 1.0)}
    buffer = BytesIO()
    Image.new("RGB", size, color=color).save(buffer, format="HEIF", exif=exif.tobytes())
    return buffer.getvalue()


@pytest.mark.parametrize("name", ["IMG_2041.HEIC", "bon.heif"])
def test_accepts_a_heic_photo(name):
    validate_receipt(SimpleUploadedFile(name, _heic_bytes()))  # must not raise


def test_rejects_a_jpg_named_heic():
    with pytest.raises(ValidationError, match="De naam eindigt op .heic"):
        validate_receipt(SimpleUploadedFile("bon.heic", _jpeg_bytes()))


def test_rejects_garbage_named_heic():
    with pytest.raises(ValidationError):
        validate_receipt(SimpleUploadedFile("bon.heic", b"....ftypheic en verder niets"))


def test_the_unsupported_type_names_heic():
    with pytest.raises(ValidationError) as caught:
        validate_receipt(SimpleUploadedFile("bon.docx", b"PK"))
    assert caught.value.messages == ["Kies een PDF-, PNG-, JPG-, HEIC- of XML-bestand."]


def test_rejects_a_heic_of_too_many_pixels(monkeypatch):
    data = _heic_bytes(size=(200, 100))
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 1000)
    with pytest.raises(ValidationError):
        validate_receipt(SimpleUploadedFile("bon.heic", data))


def test_a_heic_photo_is_stored_as_a_jpg_with_the_same_name():
    stored = stored_receipt(SimpleUploadedFile("IMG_2041.HEIC", _heic_bytes()))

    assert stored.name == "IMG_2041.jpg"
    assert Image.open(BytesIO(stored.read())).format == "JPEG"


def test_the_jpg_is_upright_and_carries_no_location():
    stored = stored_receipt(
        SimpleUploadedFile("bon.heic", _heic_bytes(size=(40, 20), orientation=6, gps=True))
    )

    image = Image.open(BytesIO(stored.read()))
    assert image.size == (20, 40)
    assert dict(image.getexif()) == {}


def test_a_heic_photo_becomes_at_most_2000_pixels():
    stored = stored_receipt(SimpleUploadedFile("bon.heic", _heic_bytes(size=(4032, 3024))))

    assert Image.open(BytesIO(stored.read())).size == (2000, 1500)


def _photo_bytes(size=(4032, 3024), orientation=None, gps=False):
    """A photo as a phone takes it: big, with noise so JPEG can't squeeze
    it to nothing, and with the camera's EXIF."""
    exif = Image.Exif()
    if orientation:
        exif[0x0112] = orientation
    if gps:
        exif[0x8825] = {2: (52.0, 1.0, 1.0)}
    buffer = BytesIO()
    Image.effect_noise(size, 60).convert("RGB").save(
        buffer, format="JPEG", quality=95, exif=exif.tobytes()
    )
    return buffer.getvalue()


def test_a_big_jpg_photo_is_stored_smaller():
    """A phone's photo of a receipt is 3 to 5 MB; at 2000 pixels it still
    reads well (owner, 2026-12-18)."""
    data = _photo_bytes()
    stored = stored_receipt(SimpleUploadedFile("IMG_0001.jpeg", data))

    assert stored.name == "IMG_0001.jpeg"
    assert Image.open(BytesIO(stored.read())).size == (2000, 1500)
    assert stored.size < len(data) / 2


def test_the_smaller_jpg_is_upright_and_carries_no_location():
    stored = stored_receipt(
        SimpleUploadedFile("bon.jpg", _photo_bytes(size=(4000, 2400), orientation=6, gps=True))
    )

    image = Image.open(BytesIO(stored.read()))
    assert image.size == (1200, 2000)
    assert dict(image.getexif()) == {}


def test_a_jpg_of_at_most_2000_pixels_is_stored_as_it_is():
    upload = SimpleUploadedFile("bon.jpg", _photo_bytes(size=(2000, 1200)))

    assert stored_receipt(upload) is upload


def test_the_same_jpg_gives_the_same_smaller_jpg_every_time():
    data = _photo_bytes(size=(2400, 1800))

    first = stored_receipt(SimpleUploadedFile("a.jpg", data)).read()
    second = stored_receipt(SimpleUploadedFile("b.jpg", data)).read()

    assert first == second


def test_the_same_heic_gives_the_same_jpg_every_time():
    data = _heic_bytes(size=(300, 200))

    first = stored_receipt(SimpleUploadedFile("a.heic", data)).read()
    second = stored_receipt(SimpleUploadedFile("b.heic", data)).read()

    assert first == second


def test_other_receipts_are_stored_as_they_are():
    upload = SimpleUploadedFile("bon.png", _png_bytes())

    assert stored_receipt(upload) is upload


def test_an_xml_is_a_receipt_when_it_is_xml():
    validate_receipt(SimpleUploadedFile("factuur.xml", b"<Invoice/>"))


def test_a_broken_xml_is_refused():
    with pytest.raises(ValidationError) as caught:
        validate_receipt(SimpleUploadedFile("factuur.xml", b"<niet af"))
    assert caught.value.messages == [
        "Huismus kan dit xml-bestand niet openen. Kies een ander bestand."
    ]


def test_an_xml_bomb_is_refused():
    bomb = b'<!DOCTYPE x [<!ENTITY a "a">]><x>&a;</x>'
    with pytest.raises(ValidationError):
        validate_receipt(SimpleUploadedFile("factuur.xml", bomb))


def _mpo_bytes(size=(40, 30)) -> bytes:
    """A JPG with a second picture behind it, as an iPhone's HDR photo with
    its gain map: Pillow calls that MPO, a browser shows it as a JPG."""
    out = BytesIO()
    first = Image.new("RGB", size, "red")
    first.save(out, format="MPO", save_all=True, append_images=[Image.new("RGB", (20, 15))])
    return out.getvalue()


@pytest.mark.parametrize("name", ["IMG_0001.jpeg", "IMG_0001.jpg"])
def test_accepts_an_iphone_photo_with_a_second_picture_in_it(name):
    # From the photo library on a real iPhone (owner, TestFlight 2026-12-18):
    # "De naam eindigt op .jpeg, maar het bestand is iets anders."
    validate_receipt(SimpleUploadedFile(name, _mpo_bytes()))  # must not raise


def test_a_big_iphone_photo_with_a_second_picture_is_stored_as_a_smaller_jpg():
    stored = stored_receipt(SimpleUploadedFile("IMG_0001.jpeg", _mpo_bytes((4032, 3024))))
    with Image.open(BytesIO(stored.read())) as image:
        assert (image.format, image.size) == ("JPEG", (2000, 1500))


def test_a_huge_jpg_is_never_unpacked_whole(monkeypatch):
    """13,000 x 13,000 pixels took 2 GB (#560). What is kept stays the same
    size and upright."""
    unpacked = []
    transpose = receipts.ImageOps.exif_transpose

    def spy(photo):
        photo.load()
        unpacked.append(photo.size)
        return transpose(photo)

    monkeypatch.setattr(receipts.ImageOps, "exif_transpose", spy)
    data = _photo_bytes(size=(8400, 4800), orientation=6)

    stored = stored_receipt(SimpleUploadedFile("bon.jpg", data))

    assert unpacked == [(4200, 2400)]
    assert Image.open(BytesIO(stored.read())).size == (1143, 2000)
