# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
from django.urls import path
from django.views.generic import RedirectView

from . import (
    asset_views,
    attach_views,
    inbox_views,
    photo_views,
    process_views,
    project_views,
    views,
)

app_name = "expenses"

urlpatterns = [
    path("", views.expense_list, name="list"),
    path("nieuw/", views.expense_create, name="create"),
    # On a phone, the photo first (#188).
    path("nieuw/foto/", photo_views.photo_upload, name="photo_upload"),
    path("nieuw/foto/<int:pk>/", photo_views.photo_expense, name="photo"),
    path("verwerken/", process_views.process, name="process"),
    path(
        "verwerken/<str:kind>/<int:pk>/",
        process_views.process_item,
        name="process_item",
    ),
    path("bonnetjes/", inbox_views.tray, name="tray"),
    path("bonnetjes/nieuw/", inbox_views.new_receipts_notice, name="new_receipts_notice"),
    path("bonnetjes/<int:pk>/verwijderen/", inbox_views.tray_delete, name="tray_delete"),
    # A receipt from the tray onto an expense there is (#127).
    path("bonnetjes/<int:pk>/uitgave/", attach_views.choose, name="tray_attach"),
    path("bonnetjes/<int:pk>/terug/", attach_views.undo, name="tray_attach_undo"),
    # The year overview moved to "Rapporten"; old bookmarks still arrive.
    path(
        "jaaroverzicht/",
        RedirectView.as_view(
            pattern_name="reports:year_overview", query_string=True, permanent=True
        ),
    ),
    path(
        "jaaroverzicht/csv/",
        RedirectView.as_view(
            pattern_name="reports:year_overview_csv", query_string=True, permanent=True
        ),
    ),
    path("<int:pk>/", views.expense_edit, name="edit"),
    path("<int:pk>/verwijderen/", views.expense_delete, name="delete"),
    path("<int:pk>/regels/<int:line_pk>/investering/", asset_views.asset_edit, name="asset"),
    path(
        "<int:pk>/investering/<int:asset_pk>/weg/",
        asset_views.asset_delete,
        name="asset_delete",
    ),
    # Nog te betalen (#398): paid by hand, and undoing one such payment.
    path("<int:pk>/betaald/", views.expense_paid, name="paid"),
    path(
        "<int:pk>/betaald/<int:payment_pk>/terug/",
        views.expense_paid_undo,
        name="paid_undo",
    ),
    path("<int:pk>/bonnetje/", views.receipt_upload, name="receipt_upload"),
    path(
        "<int:pk>/bonnetje/<int:attachment_pk>/verwijderen/",
        views.receipt_delete,
        name="receipt_delete",
    ),
    path("categorieen/", views.category_list, name="category_list"),
    path("categorieen/<int:pk>/", views.category_edit, name="category_edit"),
    path("categorieen/<int:pk>/verwijderen/", views.category_delete, name="category_delete"),
    path("categorieen/<int:pk>/verplaatsen/", views.category_move, name="category_move"),
    path("categorieen/volgorde/", views.category_order, name="category_order"),
    # Projecten (#234).
    path("projecten/", project_views.project_list, name="project_list"),
    path("projecten/<int:pk>/", project_views.project_edit, name="project_edit"),
    path("projecten/<int:pk>/verwijderen/", project_views.project_delete, name="project_delete"),
    path("projecten/<int:pk>/verplaatsen/", project_views.project_move, name="project_move"),
    path("projecten/<int:pk>/archiveren/", project_views.project_archive, name="project_archive"),
    path("projecten/volgorde/", project_views.project_order, name="project_order"),
]
