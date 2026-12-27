# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Huismus inside the app for iPhone and iPad (issue #74, step 6c), in the
simulator (.github/workflows/ios.yml) and on Linux
(tests/ios/test_app_start.py, without what iOS lacks).

A main device as on a computer (ios/maak_kopie.py, with pyrage) wrote a
copy and a link code into fixtures/; here the app links with it, fetches
and decrypts the copy with its own age format, and adds an expense that
goes back, encrypted, into the cloud folder."""

import json
import os
import shutil
import sys
import tempfile
from datetime import date
from pathlib import Path

import pytest

# Made by ios/maak_kopie.py: in the app's tests folder (the workflow puts it
# there before the build), or where the Linux test says.
FIXTURES = Path(os.environ.get("HUISMUS_APP_FIXTURES", Path(__file__).parent / "fixtures"))


@pytest.fixture(scope="session")
def app():
    from huismus_ios import start

    data = Path(tempfile.mkdtemp(prefix="huismus-app-")) / "Huismus"
    start.configure(data)
    from django.conf import settings

    if not Path(settings.STATIC_ROOT).is_dir():
        # On Linux, without collectstatic: the files from the source.
        settings.STORAGES = {
            **settings.STORAGES,
            "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
        }
    assert start.check() == 0  # Django starts, the first page is K00
    return data


def test_the_app_settings(app):
    from django.conf import settings

    from huismus.core import abilities, encryption, updates

    assert settings.IOS and settings.DESKTOP and settings.HUISMUS_OWN_AGE
    assert not abilities.makes_files()
    assert updates.by_store()
    assert encryption.__name__  # imports without pyrage


def test_the_folder_is_left_out_of_the_device_backup(app):
    from huismus_ios import start

    if sys.platform != "ios":
        pytest.skip("alleen op iOS")
    start.exclude_from_backup(app)
    assert start.excluded_from_backup(app)


@pytest.fixture(scope="session")
def linked(app):
    from huismus.core import cloud_backups
    from huismus.devices import identity, pairing, sync
    from huismus.devices import state as device_state
    from huismus.devices.store import FOLDER, FolderStore

    given = json.loads((FIXTURES / "kopie.json").read_text())
    cloud = Path(tempfile.mkdtemp(prefix="huismus-cloud-")) / "cloud"
    shutil.copytree(FIXTURES / "cloud", cloud)
    folder = cloud / "Apparaten"
    store = FolderStore(folder)
    linked = pairing.claim(store, given["code"], given["herstelcode"], "iPhone")
    # As devices.viewer_views._become_viewer.
    cloud_backups.use_code(given["herstelcode"])
    identity.become_viewer(linked.letter)
    device_state.installation()
    device_state.update(
        place=FOLDER,
        folder=str(folder),
        identity=linked.manifest.identity,
        main_name=linked.manifest.main_name,
        seq=0,
        first_done=False,
    )
    assert sync.viewer_round() is True
    return store


def test_the_copy_of_the_main_device_is_in(linked):
    from huismus.contacts.models import Contact
    from huismus.devices import state as device_state
    from huismus.documents.models import Document

    state = device_state.load()
    assert state.first_done and state.main_name == "Huismus thuis"
    assert Contact.objects.exists() and Document.objects.filter(status="issued").exists()


def test_an_expense_goes_back_encrypted(linked):
    from huismus.devices import identity, items, outbox, sync
    from huismus.devices import state as device_state
    from huismus.expenses.lines import ExpenseLineInput, create_expense

    expense = create_expense(
        [ExpenseLineInput("Treinkaartje", 2340, 0, None, "0")],
        date=date(2026, 12, 1),
        supplier="NS",
    )
    outbox.add_expense(expense)
    sync.viewer_round()

    assert outbox.not_in_cloud() == 0
    letter = identity.this_device_letter()
    names = linked.names(f"{letter}/{items.OUT}")
    sealed = [linked.get(f"{letter}/{items.OUT}/{name}", 10_000_000) for name in names]
    found = [items.open_sealed(device_state.load().identity, data) for data in sealed]
    assert [item["kind"] for item in found] == ["expense"]


# -- PDFs in the app (step 6f) --------------------------------------------------------


@pytest.fixture(autouse=True)
def where_it_hangs():
    """A test that hangs in the simulator is stopped after ten minutes with
    nothing in the log: after 90 s this prints where each thread is."""
    import threading
    import traceback

    def dump():
        for ident, frame in sys._current_frames().items():
            print(f"HANGT draad {ident}:")  # noqa: T201
            print("".join(traceback.format_stack(frame)))  # noqa: T201

    timer = threading.Timer(90, dump)
    timer.daemon = True
    timer.start()
    yield
    timer.cancel()


def test_weasyprint_with_its_own_pango(app):
    from huismus.core import abilities

    assert abilities.makes_pdf() and not abilities.makes_files()
    if sys.platform != "ios":
        pytest.skip("de eigen Pango alleen op iOS")
    import pyphen
    import weasyprint  # noqa: F401 - loads Pango through huismus_ios.pdf
    from huismus_ios import pdf

    assert pdf.library() is not None and pdf.library().exists()
    # Without the dictionaries (ios/maak.py; tests/core/test_no_hyphens.py).
    assert pyphen.LANGUAGES == {}


def test_an_invoice_of_home_and_its_e_invoice(linked):
    from huismus.documents import mailing, ubl
    from huismus.documents.models import Document
    from huismus.documents.pdf import render_pdf

    document = Document.objects.filter(status="issued", kind="invoice").first()
    content = render_pdf(document)

    assert content[:5] == b"%PDF-"
    if ubl.applies(document) and ubl.problem(document) is None:
        name, xml = mailing.e_invoice_attachment(document, (f"{document.number}.pdf", content))
        assert xml.startswith(b"<?xml") and document.number.encode() in xml


def test_a_letterhead_lies_behind_the_pdfs_the_app_makes(linked):
    from types import SimpleNamespace

    from weasyprint import HTML

    from huismus.business import letterhead

    paper = HTML(string="<style>@page { size: A4 }</style><p>Briefpapier</p>").write_pdf()
    kept = letterhead.store("Briefpapier.pdf", paper)
    document = SimpleNamespace(business_snapshot={"letterhead_sha256": kept.sha256})
    invoice = HTML(string="<style>@page { size: A4 }</style><p>Factuur</p>").write_pdf()

    try:
        assert b"/Briefpapier1" in letterhead.behind(document, invoice)
    finally:
        kept.path.unlink()


def test_the_pdfs_are_those_of_home(app):
    """The pages of ios/pdf_voorbeelden.py as PDFs, in Documents/pdf; the
    workflow compares them with Docker's (ios/pdf_vergelijk.py)."""
    import time

    pages = FIXTURES / "pdf" / "html"
    if not pages.is_dir():
        pytest.skip("zonder de pagina's van ios/pdf_voorbeelden.py")
    started = time.perf_counter()
    from weasyprint import HTML

    out = Path.home() / "Documents" / "pdf"
    out.mkdir(parents=True, exist_ok=True)
    print(f"PDF WeasyPrint laden: {time.perf_counter() - started:.2f} s")  # noqa: T201
    for page in sorted(pages.glob("*.html")):
        started = time.perf_counter()
        content = HTML(string=page.read_text(encoding="utf-8")).write_pdf()
        (out / f"{page.stem}.pdf").write_bytes(content)
        print(f"PDF {page.stem}: {time.perf_counter() - started:.2f} s")  # noqa: T201
        assert content[:5] == b"%PDF-"


# -- HTTPS in the app (step 6d) -------------------------------------------------------
# Python on iOS can't read the root certificates of iOS: the app brings
# certifi's (huismus_ios.start.use_the_apps_certificates). Without them
# Dropbox, WebDAV and mail with TLS refuse every server.


def test_the_root_certificates_come_from_the_app(app):
    import ssl

    import certifi

    assert os.environ["SSL_CERT_FILE"] == certifi.where()
    assert ssl.create_default_context().cert_store_stats()["x509_ca"] > 0


def test_https_to_dropbox_works(app):
    """A real server with a real certificate: TLS works when Dropbox
    answers at all (without a token, 400 or 401). Only where ios.yml runs
    the tests with network: it writes fixtures/netwerk then."""
    import urllib.error
    import urllib.request

    if not (FIXTURES / "netwerk").exists():
        pytest.skip("zonder netwerk (alleen in de simulator van ios.yml)")
    request = urllib.request.Request("https://api.dropboxapi.com/2/check/user", method="POST")
    with pytest.raises(urllib.error.HTTPError) as answer:
        urllib.request.urlopen(request, timeout=30)
    assert 400 <= answer.value.code < 500


def trust(monkeypatch, certificates: Path) -> None:
    """Only these root certificates, from now on. Huismus's one way onto the
    network (core.no_redirects) reads them once, when it is built: in the
    app SSL_CERT_FILE is set before that (huismus_ios.start), so here it is
    built again."""
    import ssl
    import urllib.request

    from huismus.core import no_redirects

    monkeypatch.setenv("SSL_CERT_FILE", str(certificates))
    monkeypatch.setattr(no_redirects, "_opener", urllib.request.build_opener(no_redirects._Refuse))
    expected = len(ssl.create_default_context(cafile=str(certificates)).get_ca_certs())
    assert len(ssl.create_default_context().get_ca_certs()) == expected


@pytest.fixture
def webdav(app, monkeypatch, tmp_path):
    """The WebDAV server over HTTPS that ios.yml starts on the runner
    (wsgidav, with a certificate of its own): fixtures/webdav.json says
    where. A folder of its own per test, so iPhone and iPad each link."""
    import uuid

    import certifi

    from huismus.core import cloud_backups

    given_path = FIXTURES / "webdav.json"
    if not given_path.exists():
        pytest.skip("zonder WebDAV-server (alleen in de simulator van ios.yml)")
    given = json.loads(given_path.read_text())
    trusted = tmp_path / "vertrouwd.pem"
    trusted.write_text(Path(certifi.where()).read_text() + "\n" + given["certificaat"])
    trust(monkeypatch, trusted)
    base = f"{given['url'].rstrip('/')}/{uuid.uuid4().hex}/"
    service = cloud_backups.WebDAV(base, given["gebruiker"], given["wachtwoord"])
    status, _body = service._request("MKCOL", base)
    assert status < 400, f"MKCOL {status}"
    service.check()
    return service, given


def test_linking_through_webdav_over_https(webdav):
    """What a viewer does over WebDAV: the main device's copy and code (as
    in `linked`, put there over HTTPS), claimed, read, and an item back."""
    from huismus.devices import pairing
    from huismus.devices.store import CloudStore

    service, _given = webdav
    store = CloudStore(service)
    source = FIXTURES / "cloud" / "Apparaten"
    for file in sorted(source.rglob("*")):
        if file.is_file():
            store.put(file.relative_to(source).as_posix(), file.read_bytes())
    code = json.loads((FIXTURES / "kopie.json").read_text())
    linked = pairing.claim(store, code["code"], code["herstelcode"], "iPhone")

    assert linked.manifest.main_name == "Huismus thuis"
    store.put(f"{linked.letter}/proef", b"onderweg")
    assert store.get(f"{linked.letter}/proef", 100) == b"onderweg"


def test_an_untrusted_certificate_is_refused_with_the_screens_message(webdav, monkeypatch):
    """A server whose certificate the app doesn't trust: the error K01 shows
    for an address it can't reach, never a page that hangs (product-owner
    agent 2026-12-07)."""
    import certifi

    from huismus.core import cloud_backups
    from huismus.core.cloud_views import webdav_error

    service, given = webdav
    trust(monkeypatch, Path(certifi.where()))
    with pytest.raises(cloud_backups.CloudError) as refused:
        cloud_backups.WebDAV(given["url"], given["gebruiker"], given["wachtwoord"]).check()
    assert refused.value.reason == cloud_backups.UNREACHABLE
    assert webdav_error(refused.value.reason)
