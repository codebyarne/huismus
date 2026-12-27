# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
# ruff: noqa: F811 (the fixtures of test_mailing)
"""The user's terms and conditions with a mailed quote (SPEC.md M55): chosen
in Instellingen › Mailen, a tick per mail, and kept as they went out."""

import hashlib

import pytest
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from huismus.business import terms
from huismus.business.models import Settings
from huismus.documents.models import EmailLog
from tests.documents.test_mailing import (  # noqa: F401
    _as_stored,
    _invoice,
    _mail_url,
    _post,
    _quote,
    business_settings,
    client_in,
)

pytestmark = pytest.mark.django_db

PDF = b"%PDF-1.4 voorwaarden 2027"
NEWER = b"%PDF-1.4 voorwaarden 2028"
PAGE = "/instellingen/mailen/"


@pytest.fixture(autouse=True)
def data_dir(settings, tmp_path):
    settings.DATA_DIR = settings.MEDIA_ROOT = tmp_path
    from huismus.business import smtp

    smtp.set_password("test-app-password-not-real")
    return tmp_path


def _save(client, content=None, name="Voorwaarden 2027.pdf", **data):
    """Instellingen › Mailen, saved with the mail settings as they are."""
    fields = {
        "smtp_provider": "gmail",
        "smtp_username": "voorbeeld@example.invalid",
        "smtp_password": "",
        "smtp_security": "starttls",
        **data,
    }
    if content is not None:
        fields["terms"] = SimpleUploadedFile(name, content, "application/pdf")
    return client.post(PAGE, fields)


def _files(data_dir) -> set[bytes]:
    folder = data_dir / terms.FOLDER
    return {path.read_bytes() for path in folder.iterdir()} if folder.exists() else set()


# --- Instellingen › Mailen ---


def test_a_chosen_pdf_is_kept_under_its_content_with_its_own_name(client_in, data_dir):
    assert _save(client_in, PDF).status_code == 302

    kept = terms.current()
    assert (kept.name, kept.sha256) == ("Voorwaarden 2027.pdf", hashlib.sha256(PDF).hexdigest())
    assert _files(data_dir) == {PDF}
    page = client_in.get(PAGE).content.decode()
    assert "Voorwaarden 2027.pdf" in page and kept.url in page
    assert b"".join(client_in.get(kept.url).streaming_content) == PDF


def test_the_pdf_needs_a_login(client_in, client):
    _save(client_in, PDF)
    url = terms.current().url
    client_in.logout()
    assert client_in.get(url).status_code == 302


def test_saving_the_page_without_a_file_leaves_the_terms(client_in, data_dir):
    _save(client_in, PDF)
    _save(client_in)
    assert terms.current().name == "Voorwaarden 2027.pdf" and _files(data_dir) == {PDF}


def test_another_topic_leaves_the_terms(client_in, data_dir):
    _save(client_in, PDF)
    client_in.post("/instellingen/huisstijl/", {"default_footer_text": "Tot ziens"})
    assert Settings.load().default_footer_text == "Tot ziens"
    assert terms.current() and _files(data_dir) == {PDF}


@pytest.mark.parametrize(
    ("name", "content", "message"),
    [
        ("Voorwaarden.pdf", b"<html>", "Dit is geen pdf. Kies een pdf."),
        ("Voorwaarden.pdf", b"", "Dit is geen pdf. Kies een pdf."),
        ("voorwaarden.html", PDF, "Dit is geen pdf. Kies een pdf."),
        (
            "Voorwaarden.pdf",
            PDF + b" " * terms.MAX_BYTES,
            "Deze pdf is groter dan 10 MB. Kies een kleiner bestand.",
        ),
    ],
)
def test_a_wrong_file_is_refused_and_the_old_one_stays(client_in, data_dir, name, content, message):
    _save(client_in, NEWER, name="Oud.pdf")
    response = _save(client_in, content, name=name, terms_clear="on")

    page = response.content.decode()
    assert response.status_code == 200 and message in page
    assert 'aria-describedby="id_terms-fout"' in page and "Oud.pdf" in page
    assert terms.current().name == "Oud.pdf" and _files(data_dir) == {NEWER}


def test_replacing_or_removing_drops_a_file_no_customer_got(client_in, data_dir):
    _save(client_in, PDF)
    # A new file wins from "Verwijderen".
    _save(client_in, NEWER, terms_clear="on")
    assert _files(data_dir) == {NEWER}
    _save(client_in, terms_clear="on")
    assert terms.current() is None and _files(data_dir) == set()


def test_the_same_file_again_is_no_second_one(client_in, data_dir):
    _save(client_in, PDF)
    _save(client_in, PDF, name="Andere naam.pdf")
    assert terms.current().name == "Andere naam.pdf" and _files(data_dir) == {PDF}


def test_the_card_is_there_with_quotes_in_view_or_terms(client_in):
    card = 'id="voorwaarden"'
    Settings.objects.update(smtp_provider="", show_quotes=True)
    assert card in client_in.get(PAGE).content.decode()
    Settings.objects.update(show_quotes=False)
    assert card not in client_in.get(PAGE).content.decode()
    Settings.objects.update(terms_name="Weg.pdf", terms_sha256="0" * 64)
    page = client_in.get(PAGE).content.decode()
    assert card in page and "Deze pdf staat niet meer in Huismus. Kies hem opnieuw." in page


# --- Mailing a quote ---


def test_a_quote_goes_out_with_the_terms_and_the_log_says_which(client_in):
    _save(client_in, PDF)
    quote = _quote()
    before = _as_stored(quote)
    page = client_in.get(_mail_url(quote)).content.decode()
    assert "Ook je algemene voorwaarden meesturen (Voorwaarden 2027.pdf)" in page
    assert 'name="terms" id="id_terms" checked' in page.replace(' class=""', "")

    assert _post(client_in, quote, terms="on").status_code == 302

    [message] = mail.outbox
    assert message.attachments[1][:2] == ("Voorwaarden 2027.pdf", PDF)
    log = EmailLog.objects.get()
    assert terms.Terms(log.terms_name, log.terms_sha256) == terms.current()
    assert _as_stored(quote) == before


def test_without_the_tick_nothing_extra_goes_along(client_in):
    _save(client_in, PDF)
    quote = _quote()
    _post(client_in, quote)
    assert len(mail.outbox[0].attachments) == 1
    assert EmailLog.objects.get().terms_name == ""
    page = client_in.get(reverse("quotes:edit", args=[quote.pk])).content.decode()
    assert "Voorwaarden 2027.pdf" not in page


def test_no_tick_without_terms_or_for_an_invoice(client_in):
    assert "id_terms" not in client_in.get(_mail_url(_quote())).content.decode()
    _save(client_in, PDF)
    invoice = _invoice()
    assert "id_terms" not in client_in.get(_mail_url(invoice)).content.decode()
    _post(client_in, invoice, terms="on")
    assert all(a[1] != PDF for a in mail.outbox[0].attachments)


def test_when_the_file_is_gone_nothing_is_sent_and_the_form_stays(client_in, data_dir):
    _save(client_in, PDF)
    terms.current().path.unlink()
    quote = _quote()

    page = _post(client_in, quote, subject="Mijn onderwerp", terms="on").content.decode()

    assert not mail.outbox
    assert "Je algemene voorwaarden staan niet meer in Huismus." in page
    assert "of haal het vinkje weg" in page
    assert "Mijn onderwerp" in page and "checked" in page.split('id="id_terms"')[1].split(">")[0]
    assert not EmailLog.objects.get().succeeded
    timeline = client_in.get(reverse("quotes:edit", args=[quote.pk])).content.decode()
    assert "staan niet meer in Huismus" in timeline and "TermsGoneError" not in timeline
    # Without the tick it goes.
    assert _post(client_in, quote).status_code == 302 and len(mail.outbox) == 1


def test_a_failed_mail_keeps_the_tick_as_it_was(client_in, monkeypatch):
    _save(client_in, PDF)

    def refuse(self, messages):
        raise ConnectionRefusedError("nee")

    monkeypatch.setattr("django.core.mail.backends.locmem.EmailBackend.send_messages", refuse)
    page = _post(client_in, _quote()).content.decode()
    assert "checked" not in page.split('id="id_terms"')[1].split(">")[0]


# --- What a customer got ---


def test_the_timeline_opens_the_pdf_that_went_out_also_after_replacing(client_in, data_dir):
    _save(client_in, PDF)
    quote = _quote()
    _post(client_in, quote, terms="on")
    sent = terms.current()

    _save(client_in, NEWER, name="Voorwaarden 2028.pdf")

    assert _files(data_dir) == {PDF, NEWER}
    page = client_in.get(reverse("quotes:edit", args=[quote.pk])).content.decode()
    # Saved under the user's own name, not the sha256.
    assert 'filename="Voorwaarden 2027.pdf"' in client_in.get(sent.url)["Content-Disposition"]
    assert sent.url in page and "Voorwaarden 2027.pdf</a>" in page
    # Gone after all: only the name.
    sent.path.unlink()
    page = client_in.get(reverse("quotes:edit", args=[quote.pk])).content.decode()
    assert "Voorwaarden 2027.pdf" in page and "Voorwaarden 2027.pdf</a>" not in page


def test_a_failed_mail_doesnt_keep_the_file(client_in, data_dir, monkeypatch):
    _save(client_in, PDF)

    def refuse(self, messages):
        raise ConnectionRefusedError("nee")

    monkeypatch.setattr("django.core.mail.backends.locmem.EmailBackend.send_messages", refuse)
    _post(client_in, _quote(), terms="on")
    _save(client_in, terms_clear="on")
    assert _files(data_dir) == set()


@pytest.mark.parametrize("sha", ["../db", "../../etc/passwd", "", "0" * 63 + "/", "A" * 64])
def test_a_strange_sha256_from_another_device_is_never_a_path(sha):
    strange = terms.Terms("x.pdf", sha)
    assert strange.path is None and strange.url == ""
    with pytest.raises(terms.TermsGoneError):
        strange.read()


def test_a_very_long_name_fits(client_in):
    _save(client_in, PDF, name="v" * 230 + ".pdf")
    assert len(terms.current().name) == 200 and terms.current().name.endswith(".pdf")
