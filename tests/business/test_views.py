# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
from io import BytesIO
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from huismus.business.models import Settings
from huismus.business.topics import business_is_complete

pytestmark = pytest.mark.django_db


SVG = b'<svg xmlns="http://www.w3.org/2000/svg" width="4" height="2"><path d="M0 0h4"/></svg>'


def _login(client):
    get_user_model().objects.create_user(username="freelancer", password="s3cret-pass")
    client.login(username="freelancer", password="s3cret-pass")


def _valid_form_data(**overrides):
    data = {
        "business_name": "Voorbeeld BV",
        "legal_form": "",
        "address_line1": "Hoofdstraat 1",
        "address_line2": "",
        "postal_code": "1234 AB",
        "city": "Amsterdam",
        "country": "NL",
        "kvk_number": "12345678",
        "vat_number": "",
        "iban": "NL91ABNA0417164300",
        "bic": "",
        "email": "info@example.invalid",
        "phone": "",
        "website": "",
        "kor_enabled": "",
        "kor_text": "",
        "kor_limit_cents": "20000.00",
        "kor_warning_percent": "80",
        "default_payment_terms_days": "14",
        "invoice_number_format": "{year}-{seq:04d}",
        "quote_number_format": "OFF-{year}-{seq:04d}",
        # On, like the model default: {year} in the formats needs it.
        "number_reset_yearly": "on",
        "default_footer_text": "",
        "default_language": "nl",
        "currency": "EUR",
        # A select: the page always sends one of its options.
        "smtp_security": "starttls",
    }
    data.update(overrides)
    return data


def _png_upload(name="logo.png"):
    from django.core.files.uploadedfile import SimpleUploadedFile

    buffer = BytesIO()
    Image.new("RGB", (4, 4), color="green").save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


def test_settings_page_requires_login(client):
    response = client.get(reverse("business:overview"))
    assert response.status_code == 302
    assert response.url.startswith(reverse("login"))


def test_get_shows_form_with_a_blank_settings_row(client):
    _login(client)

    response = client.get(reverse("business:overview"))

    assert response.status_code == 200
    assert Settings.objects.count() == 1


def test_post_saves_valid_settings(client):
    _login(client)

    response = client.post(
        reverse("business:topic", args=["bedrijf"]), data=_valid_form_data(), follow=True
    )

    assert response.status_code == 200
    assert Settings.objects.get().business_name == "Voorbeeld BV"


def test_post_rejects_invalid_iban_and_does_not_save(client):
    _login(client)

    response = client.post(
        reverse("business:topic", args=["bedrijf"]), data=_valid_form_data(iban="NL00INVALID000000")
    )

    assert response.status_code == 200
    assert not Settings.objects.filter(business_name="Voorbeeld BV").exists()


def test_post_with_logo_saves_it_and_shows_preview(client):
    _login(client)

    response = client.post(
        reverse("business:topic", args=["huisstijl"]),
        data=_valid_form_data(logo=_png_upload()),
        follow=True,
    )

    assert response.status_code == 200
    settings = Settings.objects.get()
    assert settings.logo.name.endswith(".png")
    assert settings.logo.storage.exists(settings.logo.name)


def test_uploading_a_new_logo_deletes_the_old_one(client):
    _login(client)
    client.post(
        reverse("business:topic", args=["huisstijl"]), data=_valid_form_data(logo=_png_upload())
    )
    first_logo_name = Settings.objects.get().logo.name
    storage = Settings.objects.get().logo.storage

    client.post(
        reverse("business:topic", args=["huisstijl"]),
        data=_valid_form_data(
            logo=SimpleUploadedFile("second.svg", SVG, content_type="image/svg+xml")
        ),
    )

    assert not storage.exists(first_logo_name)
    # The new one is there (2026-12-30: clearing up the old file emptied it).
    logo = Settings.objects.get().logo
    assert logo.name.endswith(".svg")
    assert b"<svg" in logo.read()


def test_uploading_a_logo_of_the_same_type_keeps_the_new_one(client):
    # Same address in the storage as the old one, so clearing up must not
    # take the new file along.
    _login(client)
    page = reverse("business:topic", args=["huisstijl"])
    client.post(page, data=_valid_form_data(logo=_png_upload()))
    client.post(page, data=_valid_form_data(logo=_png_upload("second.png")))

    logo = Settings.objects.get().logo
    assert logo.name == "logo/logo.png"
    assert logo.storage.exists(logo.name)


def test_ticking_remove_logo_deletes_the_file_and_clears_the_field(client):
    _login(client)
    client.post(
        reverse("business:topic", args=["huisstijl"]), data=_valid_form_data(logo=_png_upload())
    )
    logo_name = Settings.objects.get().logo.name
    storage = Settings.objects.get().logo.storage

    client.post(
        reverse("business:topic", args=["huisstijl"]), data=_valid_form_data(**{"logo-clear": "on"})
    )

    assert not Settings.objects.get().logo
    assert not storage.exists(logo_name)


def test_saving_without_touching_the_logo_keeps_it(client):
    _login(client)
    client.post(
        reverse("business:topic", args=["huisstijl"]), data=_valid_form_data(logo=_png_upload())
    )
    logo_name = Settings.objects.get().logo.name

    client.post(reverse("business:topic", args=["huisstijl"]), data=_valid_form_data())

    assert Settings.objects.get().logo.name == logo_name


# --- KOR text suggestion ---


def test_empty_kor_text_is_prefilled_with_a_suggestion(client):
    _login(client)

    response = client.get(reverse("business:topic", args=["kor"]))

    assert "kleineondernemersregeling" in response.context["form"]["kor_text"].value()


def test_saved_kor_text_is_not_overwritten_by_the_suggestion(client):
    _login(client)
    client.post(reverse("business:topic", args=["kor"]), _valid_form_data(kor_text="Eigen tekst"))

    response = client.get(reverse("business:topic", args=["kor"]))

    assert response.context["form"]["kor_text"].value() == "Eigen tekst"


# --- Number formats (M8): caught on the settings page, not at the first issue. ---


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("invoice_number_format", "{jaar}-{seq:04d}"),  # unknown placeholder
        ("invoice_number_format", "{year}-"),  # no sequence number at all
        ("quote_number_format", "OFF-{seq:04"),  # broken brace
    ],
)
def test_broken_number_format_is_rejected(client, field, value):
    _login(client)
    response = client.post(
        reverse("business:topic", args=["facturen"]), _valid_form_data(**{field: value})
    )
    assert response.status_code == 200
    assert response.context["form"].errors[field]


def test_year_in_format_requires_yearly_reset(client):
    _login(client)
    data = _valid_form_data(invoice_number_format="{year}-{seq:04d}")
    data.pop("number_reset_yearly", None)  # unchecked checkbox
    response = client.post(reverse("business:topic", args=["facturen"]), data)
    assert response.status_code == 200
    assert response.context["form"].errors["invoice_number_format"]


def test_settings_page_previews_the_next_numbers(client):
    _login(client)
    client.post(reverse("business:topic", args=["facturen"]), _valid_form_data())
    response = client.get(reverse("business:topic", args=["facturen"]))
    year = timezone.localdate().year
    assert response.context["next_invoice_number"] == f"{year}-0001"


def test_a_format_with_the_customer_number_is_accepted_and_previewed(client):
    _login(client)
    data = _valid_form_data(
        invoice_number_format="{customer}{seq:04d}", quote_number_format="{customer}{seq:04d}"
    )

    client.post(reverse("business:topic", args=["facturen"]), data)
    response = client.get(reverse("business:topic", args=["facturen"]))

    assert response.context["next_invoice_number"] == "[klantnummer]0001"


def test_kor_limit_is_typed_in_euros_and_stored_in_cents(client):
    _login(client)

    client.post(
        reverse("business:topic", args=["kor"]),
        data=_valid_form_data(kor_limit_cents="25000.50", kor_warning_percent="90"),
    )

    settings = Settings.objects.get()
    assert (settings.kor_limit_cents, settings.kor_warning_percent) == (2_500_050, 90)


@pytest.mark.parametrize(
    "overrides",
    [
        {"kor_limit_cents": "0"},
        {"kor_limit_cents": ""},
        {"kor_warning_percent": "0"},
        {"kor_warning_percent": "101"},
        {"kor_warning_percent": ""},
    ],
)
def test_kor_limit_and_percentage_are_required_and_in_range(client, overrides):
    _login(client)

    response = client.post(
        reverse("business:topic", args=["kor"]), data=_valid_form_data(**overrides)
    )

    assert response.status_code == 200
    assert response.context["form"].errors
    settings = Settings.load()
    assert (settings.kor_limit_cents, settings.kor_warning_percent) == (2_000_000, 80)


def test_a_rejected_number_format_never_previews_a_number_with_none(client):
    # Found by hand (BUGS-BY-HAND.md, 2026-11-01): the preview came from the
    # settings the rejected form had already changed, "None-0001".
    _login(client)
    client.post(reverse("business:topic", args=["facturen"]), _valid_form_data())
    data = _valid_form_data()
    data.pop("number_reset_yearly")  # unchecked, with {year} still in the formats
    response = client.post(reverse("business:topic", args=["facturen"]), data)
    page = response.content.decode()
    assert response.context["form"].errors["invoice_number_format"]
    assert "None" not in page
    # The preview is that of the saved settings.
    assert f"{timezone.localdate().year}-0001" in page


def test_the_vat_page_asks_one_question_with_three_answers(client):
    _login(client)
    page = client.get(reverse("business:topic", args=["kor"])).content.decode()
    assert "Reken je btw op je facturen?" in page
    for answer in ("Ja", "Nee, ik gebruik de KOR", "Nee, om een andere reden"):
        assert f">{answer}<" in page
    for card in ('data-group="btw-kor"', 'data-group="btw-anders"', 'data-group="btw-ja"'):
        assert card in page


def test_choosing_no_vat_for_another_reason_saves_it_and_says_what_it_means(client):
    _login(client)
    settings = Settings.load()
    settings.kor_enabled = True
    settings.kor_text = "KOR-tekst."
    settings.save()
    response = client.post(
        reverse("business:topic", args=["kor"]),
        {
            "vat_choice": "anders",
            "kor_text": "KOR-tekst.",
            "exempt_text": "",
            "kor_limit_cents": "20.000,00",
            "kor_warning_percent": "80",
            "reverse_charge_text": "",
        },
        follow=True,
    )
    settings = Settings.load()
    assert (settings.kor_enabled, settings.vat_exempt) == (False, True)
    # An empty text may be saved: issuing is what needs it.
    assert settings.exempt_text == ""
    assert settings.kor_text == "KOR-tekst."
    assert "Facturen die je al uitgaf, blijven zoals ze zijn." in response.content.decode()


def test_saving_without_changing_the_choice_just_says_saved(client):
    _login(client)
    response = client.post(
        reverse("business:topic", args=["kor"]),
        {
            "vat_choice": "ja",
            "kor_text": "",
            "exempt_text": "",
            "kor_limit_cents": "20.000,00",
            "kor_warning_percent": "80",
            "reverse_charge_text": "",
        },
        follow=True,
    )
    assert "Instellingen opgeslagen." in response.content.decode()


def _vat_post(choice, **extra):
    data = {
        "vat_choice": choice,
        "kor_text": "",
        "exempt_text": "Vrijgesteld van btw.",
        "kor_limit_cents": "20.000,00",
        "kor_warning_percent": "80",
        "reverse_charge_text": "",
        "eigen-TOTAL_FORMS": "1",
        "eigen-INITIAL_FORMS": "0",
        "eigen-MIN_NUM_FORMS": "0",
        "eigen-MAX_NUM_FORMS": "1000",
        "eigen-0-id": "",
        "eigen-0-year": "",
        "eigen-0-percent": "",
    }
    data.update(extra)
    return data


def test_partly_exempt_work_is_an_answer_of_its_own(client):
    """#282: "Deels" charges VAT, with exempt work next to it."""
    _login(client)
    page = client.get(reverse("business:topic", args=["kor"])).content.decode()
    assert "Deels, ik heb ook vrijgesteld werk" in page
    assert 'data-shows-group="btw-ja btw-deels btw-vrij"' in page
    client.post(reverse("business:topic", args=["kor"]), _vat_post("deels"))
    settings = Settings.load()
    assert (settings.vat_mixed, settings.kor_enabled, settings.vat_exempt) == (True, False, False)
    assert settings.exempt_text == "Vrijgesteld van btw."
    client.post(reverse("business:topic", args=["kor"]), _vat_post("ja"))
    assert Settings.load().vat_mixed is False


def test_an_own_percentage_per_year_is_saved_in_basis_points(client):
    from huismus.expenses.models import VatDeductionPercentage

    _login(client)
    response = client.post(
        reverse("business:topic", args=["kor"]),
        _vat_post("deels", **{"eigen-0-year": "2026", "eigen-0-percent": "40,25"}),
    )
    assert response.status_code == 302
    saved = VatDeductionPercentage.objects.get()
    assert (saved.year, saved.percent_bp) == (2026, 4025)
    page = client.get(reverse("business:topic", args=["kor"])).content.decode()
    assert 'value="40,25"' in page
    # Removing the year.
    client.post(
        reverse("business:topic", args=["kor"]),
        _vat_post(
            "deels",
            **{
                "eigen-TOTAL_FORMS": "2",
                "eigen-INITIAL_FORMS": "1",
                "eigen-0-id": str(saved.pk),
                "eigen-0-year": "2026",
                "eigen-0-percent": "40,25",
                "eigen-0-DELETE": "on",
                "eigen-1-id": "",
                "eigen-1-year": "",
                "eigen-1-percent": "",
            },
        ),
    )
    assert not VatDeductionPercentage.objects.exists()


def test_an_own_percentage_above_100_is_refused(client):
    from huismus.expenses.models import VatDeductionPercentage

    _login(client)
    response = client.post(
        reverse("business:topic", args=["kor"]),
        _vat_post("deels", **{"eigen-0-year": "2026", "eigen-0-percent": "120"}),
    )
    assert response.status_code == 200
    assert not VatDeductionPercentage.objects.exists()
    assert Settings.load().vat_mixed is False


def test_a_business_without_a_kvk_number_can_save_and_is_complete(client):
    """Registered for VAT but not with the KvK: the number is only asked of
    who has one (docs/invoice-requirements.md)."""
    _login(client)
    url = reverse("business:topic", args=["bedrijf"])

    assert "Laat leeg als je niet bent ingeschreven bij de KvK." in client.get(url).content.decode()
    response = client.post(url, _valid_form_data(kvk_number="", vat_number="NL000099998B57"))

    assert response.status_code == 302
    settings = Settings.load()
    assert (settings.business_name, settings.kvk_number) == ("Voorbeeld BV", "")
    assert business_is_complete(settings)


def test_a_kvk_number_you_do_fill_in_is_still_checked(client):
    _login(client)
    url = reverse("business:topic", args=["bedrijf"])

    response = client.post(url, _valid_form_data(kvk_number="N.v.t."))

    assert response.status_code == 200
    assert "Een KvK-nummer bestaat uit 8 cijfers." in response.content.decode()


def test_no_form_deletes_a_file_through_its_field():
    # FieldFile.delete() also empties the field on the instance the form is
    # filling, and so the file just chosen (BUGS-BY-HAND.md, 2026-12-30).
    package = Path(__file__).resolve().parents[2] / "huismus"
    wrong = [str(p) for p in package.rglob("forms.py") if ".delete(save=False)" in p.read_text()]
    assert wrong == []
