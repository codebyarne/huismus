# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
from django.urls import path
from django.views.generic import RedirectView

from . import closing_views, completing, views

app_name = "reports"

urlpatterns = [
    # "Rapporten" in the menu opens the year overview; tabs lead to the others.
    path("", RedirectView.as_view(pattern_name="reports:year_overview"), name="index"),
    path("jaaroverzicht/", views.year_overview, name="year_overview"),
    path("winst-en-verlies/", views.profit_and_loss, name="profit_and_loss"),
    path("winst-en-verlies/pdf/", views.profit_and_loss_pdf, name="profit_and_loss_pdf"),
    path("winst-en-verlies/csv/", views.profit_and_loss_csv, name="profit_and_loss_csv"),
    path("balans/", views.balance_sheet, name="balance_sheet"),
    path("balans/csv/", views.balance_sheet_csv, name="balance_sheet_csv"),
    path("balans/beginbalans/", views.opening_balance, name="opening_balance"),
    path("leningen/", completing.loans, name="loans"),
    path("leningen/toevoegen/", completing.loan_add, name="loan_add"),
    path("leningen/<int:pk>/", completing.loan_edit, name="loan_edit"),
    path("leningen/<int:pk>/verwijderen/", completing.loan_delete, name="loan_delete"),
    path("voorraad/", completing.stock, name="stock"),
    path("afsluiten/", closing_views.close, name="close_year"),
    path("heropenen/", closing_views.reopen, name="reopen_year"),
    path("jaarrekening/pdf/", views.annual_accounts_pdf, name="annual_accounts_pdf"),
    path("investeringen/", views.assets, name="assets"),
    path("investeringen/csv/", views.assets_csv, name="assets_csv"),
    path("btw-aangifte/", views.vat_return, name="vat_return"),
    path("jaaroverzicht/csv/", views.year_overview_csv, name="year_overview_csv"),
    path("btw-aangifte/vastleggen/", views.vat_return_file, name="vat_return_file"),
    path("btw-aangifte/ongedaan/", views.vat_return_undo, name="vat_return_undo"),
    path("btw-aangifte/betaald/", views.vat_payment, name="vat_payment"),
    path("btw-aangifte/betaald/terugdraaien/", views.vat_payment_undo, name="vat_payment_undo"),
    path("btw-aangifte/csv/", views.vat_return_csv, name="vat_return_csv"),
    path("opgaaf-icp/", views.icp, name="icp"),
    path("opgaaf-icp/csv/", views.icp_csv, name="icp_csv"),
]
