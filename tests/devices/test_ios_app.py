# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the app for iPhone and iPad shows differently from another viewer
(issue #74, step 6c; design docs/design/ronde-74-ios/, product-owner agent
2026-12-03 C and D, and 2026-12-06). settings.IOS as ios/src/huismus_ios/start.py
sets it: a desktop app that makes no files and uses its own age format."""

import pytest
from django.urls import reverse
from django.utils import translation

from huismus.core import updates
from huismus.devices import state as device_state
from huismus.devices import viewer_routes
from huismus.overview import feedback
from tests.business.test_views import _login
from tests.devices.test_onderweg import key, on_viewer  # noqa: F401 (fixtures)
from tests.devices.test_viewer import viewer  # noqa: F401 (fixture)

pytestmark = pytest.mark.django_db


@pytest.fixture
def ios(settings):
    settings.IOS = True
    settings.HUISMUS_MAKES_FILES = False
    settings.HUISMUS_OWN_AGE = True


@pytest.fixture
def first_start(client, data_dir, ios):
    _login(client)
    return client


def test_k00_links_or_begins_here(first_start):
    # Design T01 (step 6e): linking on top, "Hier beginnen" below the line.
    page = first_start.get(reverse("home")).content.decode()

    assert 'id="koppelen-app"' in page
    assert reverse("devices:pair") in page
    assert reverse("devices:begin") in page
    assert "Nog geen Huismus op een computer? Begin dan hier. Je computer koppel je later." in page
    for elsewhere in ("onboarding_start", "imports:upload", "business:backups_restore"):
        assert reverse(elsewhere) not in page
    assert reverse("sample_data_fill") not in page
    # No menu: there is nothing else to do yet.
    assert 'class="tabbar"' not in page


def test_k00_in_english(first_start):
    with translation.override("en"):
        page = first_start.get(reverse("home"), HTTP_ACCEPT_LANGUAGE="en").content.decode()

    assert "Start here" in page


def test_k01_has_no_folder(first_start):
    page = first_start.get(reverse("devices:pair")).content.decode()

    assert 'value="dropbox"' in page and 'value="webdav"' in page
    assert 'value="folder"' not in page and 'name="other_path"' not in page
    assert 'value="dropbox" checked' in page
    assert "Een map van je computer kan de app niet zien." in page
    assert 'href="https://mijnhuismus.nl/hulp/apparaten/" target="_blank"' in page


def test_k01_refuses_a_folder_all_the_same(first_start, tmp_path):
    response = first_start.post(
        reverse("devices:pair"), {"place": "folder", "other_path": str(tmp_path)}
    )

    assert response.status_code == 200
    assert "Kies waar de kopie staat." in response.content.decode()


@pytest.mark.parametrize("name", sorted(viewer_routes.NOT_IN_THE_APP))
def test_what_the_app_has_not_is_404(first_start, name):
    from django.urls import NoReverseMatch

    try:
        address = reverse(name)
    except NoReverseMatch:
        address = reverse(name, args=["bedrijf"])  # onboarding: one of its steps
    assert first_start.get(address).status_code == 404
    assert first_start.post(address).status_code == 404


def test_without_ios_these_stay(client, data_dir, settings):
    _login(client)
    assert client.get(reverse("business:updates")).status_code == 200


def test_k07_update_in_the_app_store(ios, viewer):  # noqa: F811
    device_state.update(newer_version=True)

    page = viewer.get(reverse("contacts:list")).content.decode()

    assert "Je hoofdapparaat heeft een nieuwere Huismus. Werk de app bij in de App Store." in page
    assert "Tot dan zie je de stand van" in page
    assert reverse("business:updates") not in page
    assert "Werk Huismus bij om de nieuwste stand te zien." not in page


def test_k10_without_updates_and_password_with_the_version(ios, viewer):  # noqa: F811
    page = viewer.get(reverse("business:overview")).content.decode()

    assert reverse("business:updates") not in page
    assert reverse("business:password") not in page
    version = updates.current_version()
    assert f"Huismus {version} voor iPhone en iPad. Bijwerken gaat via de App Store." in page


def test_k10_has_weergave_and_the_theme_is_kept(ios, viewer):  # noqa: F811
    """Light or dark on this device too (TestFlight, #74 step 6d)."""
    page = viewer.get(reverse("business:overview")).content.decode()
    assert reverse("business:appearance") in page

    viewer.post(reverse("business:appearance"), {"language": "nl", "theme": "dark"})

    assert 'data-theme="dark"' in viewer.get(reverse("business:overview")).content.decode()


def test_the_app_never_looks_for_an_update(ios):
    assert updates.by_store()


def test_feedback_says_app_on_iphone_or_ipad(ios, settings):
    settings.DESKTOP = True
    assert feedback.runs_on() == "ios"
    with translation.override("en"):
        assert feedback._label(feedback.PLATFORMS, "ios") == "App on iPhone or iPad"


# -- Downloading through the share sheet (core.ios_downloads) ------------------------


@pytest.fixture
def share_sheet(monkeypatch, tmp_path):
    from huismus.core import ios_downloads

    monkeypatch.setattr(ios_downloads, "folder", lambda: tmp_path / "delen")
    shown = []
    monkeypatch.setattr(ios_downloads, "_share", lambda path, saved: shown.append((path, saved)))
    return shown


def test_a_download_opens_the_share_sheet_and_the_page_stays(ios, share_sheet):
    from django.http import HttpResponse

    from huismus.core import ios_downloads

    response = HttpResponse(b"a;b\n1;2\n", content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="../klanten.csv"'
    middleware = ios_downloads.ShareDownloadMiddleware(lambda request: response)

    answer = middleware(None)

    assert answer.status_code == 204
    ((path, saved),) = share_sheet
    assert path.name == "klanten.csv" and path.read_bytes() == b"a;b\n1;2\n"
    assert saved is None
    ios_downloads.forget(path)
    assert not path.parent.exists()


def test_without_ios_a_download_stays_a_download(settings, share_sheet):
    from django.http import HttpResponse

    from huismus.core import ios_downloads

    settings.IOS = False
    response = HttpResponse(b"x")
    response["Content-Disposition"] = 'attachment; filename="x.csv"'

    assert ios_downloads.ShareDownloadMiddleware(lambda request: response)(None) is response
    assert share_sheet == []


def test_without_a_share_sheet_it_fails_never_a_silent_204(ios, monkeypatch):
    from django.http import HttpResponse

    from huismus.core import ios_downloads

    monkeypatch.setattr(ios_downloads, "_share", None)
    response = HttpResponse(b"x")
    response["Content-Disposition"] = 'attachment; filename="x.csv"'

    with pytest.raises(RuntimeError):
        ios_downloads.ShareDownloadMiddleware(lambda request: response)(None)


def test_kept_as_a_file_only_once_the_share_sheet_saved_it(
    ios,
    client,
    on_viewer,  # noqa: F811
    key,  # noqa: F811
    tmp_path,
    share_sheet,
):
    """K08b: after Annuleren the button is still there, and Opnieuw koppelen
    may not empty this device (product-owner agent 2026-12-06, 3)."""
    from huismus.devices import outbox
    from tests.devices.test_onderweg import _expense_here

    _login(client)
    outbox.add_expense(_expense_here())
    device_state.update(unlinked=True, folder=str(tmp_path / "weg" / "Apparaten"))

    response = client.get(reverse("devices:keep_file"))

    assert response.status_code == 204
    ((path, saved),) = share_sheet
    assert path.name.startswith("huismus-onderweg-B-") and path.suffix == ".age"
    assert not outbox.may_empty()  # Annuleren: nothing kept
    assert "Bewaren als bestand" in client.get(reverse("devices:unlinked")).content.decode()
    saved()
    assert outbox.may_empty()


def test_forget_leaves_a_file_outside_the_downloads(share_sheet, tmp_path):
    from huismus.core import ios_downloads

    log = tmp_path / "Logs" / "huismus.log"
    log.parent.mkdir()
    log.write_text("x")
    ios_downloads.forget(log)
    assert log.exists()


@pytest.mark.parametrize(
    "given", ['attachment; filename=".."', "attachment", 'attachment; filename="a/../b.csv"']
)
def test_a_strange_name_never_leaves_the_folder(given):
    from huismus.core import ios_downloads

    # Some builds of Python (a Claude Code cloud container) already make the name
    # safe themselves: then it is one name, with the slashes gone.
    assert ios_downloads.file_name(given) in ("huismus", "b.csv", "a_.._b.csv")


def test_a_viewer_with_an_empty_copy_never_sees_the_welcome_of_the_app(ios, viewer):  # noqa: F811
    page = viewer.get(reverse("home")).content.decode()
    assert 'id="koppelen-app"' not in page
