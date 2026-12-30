# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from huismus.contacts.models import Contact, ContactPerson

pytestmark = pytest.mark.django_db


def _login(client):
    get_user_model().objects.create_user(username="freelancer", password="s3cret-pass")
    client.login(username="freelancer", password="s3cret-pass")


def test_list_requires_login(client):
    response = client.get(reverse("contacts:list"))
    assert response.status_code == 302
    assert response.url.startswith(reverse("login"))


def test_list_shows_only_active_contacts_by_default(client):
    _login(client)
    Contact.objects.create(company_name="Actief BV")
    Contact.objects.create(company_name="Archief BV", archived=True)

    response = client.get(reverse("contacts:list"))

    assert b"Actief BV" in response.content
    assert b"Archief BV" not in response.content


def test_list_with_archived_param_shows_archived_contacts(client):
    _login(client)
    Contact.objects.create(company_name="Actief BV")
    Contact.objects.create(company_name="Archief BV", archived=True)

    response = client.get(reverse("contacts:list"), {"archived": "1"})

    assert b"Archief BV" in response.content
    assert b"Actief BV" not in response.content


def test_search_filters_by_company_name(client):
    _login(client)
    Contact.objects.create(company_name="Bakkerij Jansen")
    Contact.objects.create(company_name="Slagerij De Vries")

    response = client.get(reverse("contacts:list"), {"q": "Jansen"})

    assert b"Bakkerij Jansen" in response.content
    assert b"Slagerij De Vries" not in response.content


def test_search_filters_by_person_name(client):
    _login(client)
    Contact.objects.create(first_name="Jan", last_name="Jansen")
    Contact.objects.create(first_name="Piet", last_name="Pietersen")

    response = client.get(reverse("contacts:list"), {"q": "Piet"})

    assert b"Piet Pietersen" in response.content
    assert b"Jan Jansen" not in response.content


def test_boosted_navigation_gets_the_full_page(client):
    # hx-boost (M8) sends HX-Request on every link click. The list must still
    # answer with the whole page; the live search picks out the table itself
    # with hx-select.
    _login(client)
    Contact.objects.create(company_name="Voorbeeld BV")

    response = client.get(reverse("contacts:list"), HTTP_HX_REQUEST="true", HTTP_HX_BOOSTED="true")

    assert b"<html" in response.content
    assert b'id="contacten-tabel"' in response.content
    assert b"Voorbeeld BV" in response.content


def test_search_also_matches_the_city(client):
    _login(client)
    Contact.objects.create(company_name="Bakkerij De Korrel", city="Utrecht")
    Contact.objects.create(company_name="Studio Noordwind", city="Groningen")

    response = client.get(reverse("contacts:list"), {"q": "utrecht"})

    assert b"Bakkerij De Korrel" in response.content
    assert b"Studio Noordwind" not in response.content


def test_tabs_count_active_and_archived_contacts(client):
    _login(client)
    Contact.objects.create(company_name="Actief BV")
    Contact.objects.create(company_name="Ook actief BV")
    Contact.objects.create(company_name="Oud BV", archived=True)

    response = client.get(reverse("contacts:list"))

    assert response.context["active_count"] == 2
    assert response.context["archived_count"] == 1


def test_create_with_valid_data_redirects_to_edit(client):
    _login(client)

    response = client.post(reverse("contacts:create"), data={"company_name": "Nieuw BV"})

    contact = Contact.objects.get()
    assert response.status_code == 302
    assert response.url == reverse("contacts:edit", kwargs={"pk": contact.pk})
    assert contact.company_name == "Nieuw BV"


def test_create_without_a_name_shows_validation_error(client):
    _login(client)

    response = client.post(reverse("contacts:create"), data={"city": "Amsterdam"})

    assert response.status_code == 200
    assert Contact.objects.count() == 0


def test_edit_updates_the_contact(client):
    _login(client)
    contact = Contact.objects.create(company_name="Oude naam")

    response = client.post(
        reverse("contacts:edit", kwargs={"pk": contact.pk}),
        data={
            "company_name": "Nieuwe naam",
            **_empty_formset_management_data(),
        },
    )

    assert response.status_code == 302
    contact.refresh_from_db()
    assert contact.company_name == "Nieuwe naam"


def test_edit_can_add_a_contact_person(client):
    _login(client)
    contact = Contact.objects.create(company_name="Voorbeeld BV")

    response = client.post(
        reverse("contacts:edit", kwargs={"pk": contact.pk}),
        data={
            "company_name": "Voorbeeld BV",
            "persons-TOTAL_FORMS": "1",
            "persons-INITIAL_FORMS": "0",
            "persons-MIN_NUM_FORMS": "0",
            "persons-MAX_NUM_FORMS": "1000",
            "persons-0-name": "Jan Jansen",
            "persons-0-email": "",
            "persons-0-phone": "",
            "persons-0-department": "",
        },
    )

    assert response.status_code == 302
    assert ContactPerson.objects.filter(contact=contact, name="Jan Jansen").exists()


def test_archive_toggle_flips_the_flag(client):
    _login(client)
    contact = Contact.objects.create(company_name="Voorbeeld BV")

    response = client.post(reverse("contacts:archive_toggle", kwargs={"pk": contact.pk}))

    assert response.status_code == 302
    contact.refresh_from_db()
    assert contact.archived is True

    client.post(reverse("contacts:archive_toggle", kwargs={"pk": contact.pk}))
    contact.refresh_from_db()
    assert contact.archived is False


def _empty_formset_management_data():
    return {
        "persons-TOTAL_FORMS": "0",
        "persons-INITIAL_FORMS": "0",
        "persons-MIN_NUM_FORMS": "0",
        "persons-MAX_NUM_FORMS": "1000",
    }


def test_contact_page_lists_documents_and_net_invoiced_amount(client):
    from huismus.business.models import Settings
    from huismus.documents.issuing import issue
    from huismus.documents.models import Document, DocumentLine

    _login(client)
    settings = Settings.load()
    settings.business_name = "Voorbeeld BV"
    settings.address_line1 = "Hoofdstraat 1"
    settings.postal_code = "1234 AB"
    settings.city = "Amsterdam"
    settings.kvk_number = "12345678"
    settings.iban = "NL91ABNA0417164300"
    settings.email = "info@example.invalid"
    settings.save()
    contact = Contact.objects.create(company_name="Uitgeverij Kiezel")

    def _issued(kind, cents, related=None):
        document = Document.objects.create(
            kind=kind, status="draft", contact=contact, related_document=related
        )
        DocumentLine.objects.create(
            document=document, description="Werk", quantity="1", unit_price_cents=cents
        )
        return issue(document)

    invoice = _issued("invoice", 240000)
    _issued("credit_note", 40000, related=invoice)
    Document.objects.create(kind="quote", status="draft", contact=contact)

    response = client.get(reverse("contacts:edit", args=[contact.pk]))

    assert len(response.context["documents"]) == 3
    assert response.context["invoiced_cents"] == 240000 - 40000
    assert 'data-formset-empty="persons"' in response.content.decode()


def _new_contact_data():
    return {"company_name": "Studio Noordwind", "country": "NL", **_empty_formset_management_data()}


def test_new_contact_from_a_new_invoice_returns_with_the_contact_chosen(client):
    _login(client)
    response = client.post(reverse("contacts:create") + "?terug=factuur", _new_contact_data())
    contact = Contact.objects.get()
    assert response.url == f"{reverse('documents:create')}?contact={contact.pk}"


def test_new_contact_from_a_draft_sets_it_on_the_draft(client):
    from huismus.documents.models import Document

    _login(client)
    draft = Document.objects.create(kind="invoice", status="draft")
    response = client.post(reverse("contacts:create") + f"?terug={draft.pk}", _new_contact_data())
    draft.refresh_from_db()
    assert draft.contact == Contact.objects.get()
    assert response.url == reverse("documents:edit", args=[draft.pk])


def test_new_invoice_opens_with_the_contact_from_the_way_back(client):
    # The last leg of ?terug=factuur: documents:create?contact=<pk> shows
    # that customer chosen, with the address.
    _login(client)
    contact = Contact.objects.create(company_name="Studio Noordwind", city="Groningen")

    response = client.get(reverse("documents:create"), {"contact": contact.pk})

    assert response.context["contact"] == contact
    assert "Groningen" in response.content.decode()


def _contact_post(**overrides):
    return {
        "company_name": "Nieuwe Klant BV",
        "country": "NL",
        **overrides,
    }


def test_a_new_contact_gets_the_next_customer_number(client):
    _login(client)
    Contact.objects.create(company_name="Oud", customer_number="41")
    Contact.objects.create(company_name="Zonder nummer")
    Contact.objects.create(company_name="Met letters", customer_number="K-99")

    client.post(reverse("contacts:create"), _contact_post())

    assert Contact.objects.get(company_name="Nieuwe Klant BV").customer_number == "42"


def test_the_first_contact_is_number_one(client):
    _login(client)

    client.post(reverse("contacts:create"), _contact_post())

    assert Contact.objects.get().customer_number == "1"


def test_a_customer_number_typed_by_the_user_is_kept(client):
    _login(client)

    client.post(reverse("contacts:create"), _contact_post(customer_number="K-7"))

    assert Contact.objects.get().customer_number == "K-7"


def test_the_form_for_a_new_contact_shows_the_next_customer_number(client):
    _login(client)
    Contact.objects.create(company_name="Oud", customer_number="41")

    form = client.get(reverse("contacts:create")).context["form"]

    assert form["customer_number"].value() == "42"


def test_a_shown_number_that_was_taken_meanwhile_becomes_the_next_one(client):
    # A second tab or the back button: the form still shows 42.
    _login(client)
    Contact.objects.create(company_name="Intussen", customer_number="42")

    client.post(
        reverse("contacts:create"), _contact_post(customer_number="42", suggested_number="42")
    )

    assert Contact.objects.get(company_name="Nieuwe Klant BV").customer_number == "43"


def test_a_number_typed_over_the_shown_one_is_kept(client):
    _login(client)

    client.post(
        reverse("contacts:create"), _contact_post(customer_number="K-7", suggested_number="1")
    )

    assert Contact.objects.get().customer_number == "K-7"


def test_the_form_of_an_existing_contact_without_a_number_stays_empty(client):
    _login(client)
    contact = Contact.objects.create(company_name="Oud BV")

    response = client.get(reverse("contacts:edit", args=[contact.pk]))

    assert response.context["form"]["customer_number"].value() == ""
    assert 'name="suggested_number"' not in response.content.decode()


def test_saving_an_existing_contact_does_not_hand_out_a_number(client):
    _login(client)
    contact = Contact.objects.create(company_name="Oud BV")

    client.post(reverse("contacts:edit", args=[contact.pk]), _contact_post(company_name="Oud BV"))

    assert Contact.objects.get().customer_number == ""


def _fold_is_open(response):
    return '<details class="fold" id="meer-gegevens" open>' in response.content.decode()


def test_more_fields_of_a_new_contact_start_folded(client):
    _login(client)

    response = client.get(reverse("contacts:create"))

    assert 'id="meer-gegevens"' in response.content.decode()
    assert not _fold_is_open(response)


def test_every_field_of_the_form_is_on_the_page(client):
    # A field left out of the template would be emptied on saving.
    _login(client)
    response = client.get(reverse("contacts:create"))
    html = response.content.decode()

    assert [n for n in response.context["form"].fields if f'name="{n}"' not in html] == []


@pytest.mark.parametrize(
    ("fields", "is_open"),
    [({"customer_number": "7", "email": "a@example.invalid"}, False), ({"vat_number": "X"}, True)],
)
def test_more_fields_open_when_one_is_filled_in(client, fields, is_open):
    _login(client)
    contact = Contact.objects.create(company_name="Oud BV", **fields)

    response = client.get(reverse("contacts:edit", args=[contact.pk]))

    assert _fold_is_open(response) is is_open


def test_more_fields_open_on_an_error_in_them(client):
    _login(client)

    response = client.post(reverse("contacts:create"), _contact_post(kvk_number="12"))

    assert response.context["form"]["kvk_number"].errors
    assert _fold_is_open(response)


def _in_view(client):
    return client.get(reverse("contacts:create")).context["form"].in_view


def test_a_field_most_recent_customers_have_is_in_view(client):
    _login(client)
    for n in range(2):
        Contact.objects.create(company_name=f"Klant {n}", phone="06", customer_number=str(n))
    assert _in_view(client) == set()  # two customers are no habit yet

    Contact.objects.create(company_name="Klant 3", phone="06", customer_number="3")
    assert _in_view(client) == {"phone"}

    for n in range(3):
        Contact.objects.create(company_name=f"Zonder {n}")
    assert _in_view(client) == set()  # half is not most


def test_only_the_last_ten_active_customers_count(client):
    _login(client)
    for n in range(10):
        Contact.objects.create(company_name=f"Oud {n}", iban="NL91ABNA0417164300")
    for n in range(6):
        Contact.objects.create(company_name=f"Nieuw {n}", vat_number="NL1")
    Contact.objects.create(company_name="Weg", iban="NL91ABNA0417164300", archived=True)

    assert _in_view(client) == {"vat_number"}


def test_every_field_is_on_the_page_once_also_when_all_are_in_use(client):
    _login(client)
    for n in range(3):
        Contact.objects.create(
            company_name=f"Klant {n}",
            customer_number=str(n),
            attention="Inkoop",
            address_line2="Unit 2",
            kvk_number="12345678",
            vat_number="NL1",
            birth_date="1985-03-14",
            quote_email="a@example.invalid",
            delivery_method="post",
            iban="NL91ABNA0417164300",
            payment_terms_days=14,
            phone="06",
            notes="Let op",
        )

    response = client.get(reverse("contacts:create"))
    html = response.content.decode()

    assert [n for n in response.context["form"].fields if html.count(f' name="{n}"') != 1] == []
    fold = html.index('id="meer-gegevens"')
    assert html.index(' name="notes"') < fold < html.index(' name="customer_number"')
