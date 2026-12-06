# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Apparaten (issue #74, step 4): Instellingen › Apparaten on the main
device, and linking and its pages on a viewer."""

from django.urls import path

from . import begin_views, viewer_views, views

app_name = "devices"

urlpatterns = [
    # The main device: Instellingen › Apparaten.
    path("instellingen/apparaten/", views.index, name="index"),
    path("instellingen/apparaten/toevoegen/", views.add, name="add"),
    path("instellingen/apparaten/toevoegen/herstelcode/", views.add_code, name="add_code"),
    path("instellingen/apparaten/toevoegen/eerste-kopie/", views.first_copy, name="first_copy"),
    path("instellingen/apparaten/koppelcode/", views.link_code, name="link_code"),
    path("instellingen/apparaten/koppelcode/gekoppeld/", views.link_status, name="link_status"),
    path("instellingen/apparaten/dit-apparaat/", views.this_device, name="this"),
    path("instellingen/apparaten/uitzetten/", views.turn_off, name="turn_off"),
    # "Ik ben op mijn telefoon begonnen" (step 6e, T08): before <letter>.
    path("instellingen/apparaten/van-je-telefoon/", begin_views.from_phone, name="from_phone"),
    path("instellingen/apparaten/<str:letter>/", views.device, name="device"),
    path("instellingen/apparaten/<str:letter>/ontkoppelen/", views.unlink, name="unlink"),
    path("instellingen/apparaten/<str:letter>/inlezen/", views.read_file, name="read_file"),
    path("instellingen/apparaten/onderweg/<uuid:item_id>/", views.take_over, name="take_over"),
    # A viewer: linking on an empty installation (K00 to K04), and after.
    path("koppelen/", viewer_views.pair, name="pair"),
    path("koppelen/code/", viewer_views.pair_code, name="pair_code"),
    path("koppelen/ophalen/", viewer_views.pair_fetch, name="pair_fetch"),
    path("ontkoppeld/", viewer_views.unlinked, name="unlinked"),
    path("ontkoppeld/opnieuw/", viewer_views.relink, name="relink"),
    path("ontkoppeld/bewaren/", viewer_views.keep_file, name="keep_file"),
    path("dit-apparaat/ontkoppelen/", viewer_views.unlink_self, name="unlink_self"),
    # Beginning on your phone (step 6e).
    path("beginnen/", begin_views.begin, name="begin"),
    path("beginnen/computer/", begin_views.to_computer, name="to_computer"),
]
