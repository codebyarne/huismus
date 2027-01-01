# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""What a viewer may do, per address (issue #74, step 4; product-owner
agent 2026-12-01: "op de meekijker staat geen knop die iets bestaands
verandert").

Every address of the app is in exactly one of these three sets, by its
name as in docs/design/schermen.toml. tests/devices/test_viewer.py fails on
an address that is in none: a new part of Huismus is put here on purpose,
never left open by accident (as issue #143 showed).

- OWN: this installation's own: signing in, the language, linking and
  unlinking, updates and the password. GET and POST.
- READ: reading the copy: GET only; a POST is refused.
- MAIN_ONLY: changes the administration, or makes no sense on a copy:
  refused, also as GET, with "Dit doe je op je hoofdapparaat".

- ROAD: what a viewer adds on the road (step 5): GET and POST. Each
  becomes an item for the main device (devices.outbox). Step 5a: an
  expense; 5b a customer, and hours and trips (their lists hold the quick
  form, a plain POST to the list); 5c quotes and invoices, and mailing.
- ROAD_OWN: a document's own addresses (step 5c): GET as READ, a POST only
  for a draft this viewer made (devices.middleware).
"""

OWN = frozenset(
    {
        "login",
        "logout",
        "set_language",
        "/favicon.ico",
        "media",
        "pwa_manifest",
        "pwa_service_worker",
        "pwa_offline",
        "help:index",
        "help:page",
        "help:search",
        "feedback",
        "feedback_quick",
        "updated_seen",
        "business:updates",
        "business:updates_check",
        "business:updates_install",
        "business:password",
        "business:appearance",
        # Linking again after Dropbox or WebDAV refused (as H11, on a viewer).
        "business:backups_dropbox",
        "business:backups_webdav",
        "devices:pair",
        "devices:pair_code",
        "devices:pair_fetch",
        "devices:unlinked",
        "devices:relink",
        "devices:unlink_self",
        "devices:keep_file",
    }
)

# A phone that began without a main device (step 6e): its welcome questions
# and "Zet Huismus op je computer", as well as what OWN, ROAD, ROAD_OWN and
# READ allow (devices.middleware). Begun or linked, these stay its own.
BEGUN_OWN = frozenset({"devices:begin", "devices:to_computer"})

# Issue #515 (the owner, 2026-12-17): on a phone that began, what you added
# yourself you change and delete like at home, until you link a computer.
# A POST only for a row whose item is still only here (outbox.only_here),
# by the pk in the address; the model it names, per address. Deleting a
# customer is only here: at home a customer is archived, never deleted.
# The view asks only_here again: should linking begin in between, the
# change raises outbox.NotOnlyHere, rolls back, and the middleware shows
# the refusal (devices.middleware, process_exception).
# tests/devices/test_viewer.py checks each model name.
BEGUN_EDIT = {
    "expenses:edit": "expenses.Expense",
    "expenses:delete": "expenses.Expense",
    "expenses:receipt_upload": "expenses.Expense",
    "expenses:receipt_delete": "expenses.Expense",
    "contacts:edit": "contacts.Contact",
    "contacts:delete": "contacts.Contact",
    "hours:edit": "hours.TimeEntry",
    "hours:delete": "hours.TimeEntry",
    "mileage:edit": "mileage.Trip",
    "mileage:delete": "mileage.Trip",
}

ROAD = frozenset(
    {
        "expenses:create",
        "contacts:create",
        "hours:list",
        "mileage:list",
        # Step 5c: a new quote or invoice, its live parts and PDF preview,
        # and mailing any document that can be mailed: the view answers 404
        # for anything else (documents.mailing.MAILABLE_STATUSES).
        "documents:create",
        "documents:preview_new",
        "documents:pdf_preview_new",
        "documents:mail",
        "quotes:create",
        "quotes:preview_new",
        "quotes:pdf_preview_new",
        "quotes:mail",
    }
)

# Step 5c: per document. Reading (GET) as READ; changing (POST) only a draft
# this viewer made itself (Document.onderweg_id): saving it, its live parts,
# issuing or sending, deleting. A draft of the main device stays read-only.
ROAD_OWN = frozenset(
    {
        "documents:edit",
        "documents:preview",
        "documents:pdf_preview",
        "documents:issue",
        "documents:delete",
        "quotes:edit",
        "quotes:preview",
        "quotes:pdf_preview",
        "quotes:send",
        "quotes:delete",
    }
)

READ = frozenset(
    {
        "home",
        "business:overview",
        "contacts:list",
        "contacts:edit",
        "documents:list",
        "documents:pdf",
        "documents:pdf_embed",
        "documents:pdf_page",
        "documents:e_invoice",
        "documents:original_pdf",
        "documents:original_pdf_embed",
        "documents:recurring_list",
        "documents:recurring_detail",
        "quotes:list",
        "quotes:pdf_page",
        "expenses:list",
        "expenses:edit",
        "/uitgaven/jaaroverzicht/",
        "/uitgaven/jaaroverzicht/csv/",
        "hours:edit",
        "mileage:edit",
        "reports:index",
        "reports:icp",
        "reports:icp_csv",
        "reports:profit_and_loss",
        "reports:profit_and_loss_csv",
        "reports:assets",
        "reports:balance_sheet",
        "reports:loans",
        "reports:balance_sheet_csv",
        "reports:annual_accounts_pdf",
        "reports:assets_csv",
        "reports:profit_and_loss_pdf",
        "reports:vat_return",
        "reports:vat_return_csv",
        "reports:year_overview",
        "reports:year_overview_csv",
    }
)

MAIN_ONLY = frozenset(
    {
        "mcp",
        "reports:opening_balance",
        "reports:vat_payment",
        "reports:vat_payment_undo",
        "reports:loan_add",
        "reports:loan_edit",
        "reports:loan_delete",
        "reports:stock",
        "reports:close_year",
        "reports:reopen_year",
        "app_store_notice_closed",
        "onboarding",
        "onboarding_done",
        "onboarding_start",
        "sample_data_clear",
        "sample_data_fill",
        "bank:account",
        "bank:book",
        "bank:confirm",
        "bank:loan",
        "bank:private",
        "bank:restore",
        "bank:skip",
        "bank:skipped",
        "bank:statement",
        "bank:undo",
        "bank:vat",
        "imports:cancel",
        "imports:commit",
        "imports:template",
        "imports:upload",
        "imports:upload_other",
        "business:assistants",
        "business:backups",
        "business:backups_code",
        "business:backups_folder",
        "business:backups_restore",
        "business:backups_unlink",
        "business:export",
        "business:export_zip",
        "business:look_preview",
        "business:receipt_reading",
        "business:receipts_folder",
        "business:test_mail",
        "business:topic",
        "contacts:archive_toggle",
        "documents:article_list",
        "documents:article_delete",
        "documents:article_edit",
        "documents:copy",
        "documents:credit_note_create",
        "documents:delete_issued",
        "documents:payment_create",
        "documents:recurring_start",
        "documents:recurring_stop",
        "documents:reminder",
        "documents:reopen",
        "documents:reopen_undo",
        "quotes:accept",
        "quotes:convert",
        "quotes:copy",
        "quotes:decline",
        "quotes:expire",
        "expenses:category_list",
        "expenses:category_delete",
        "expenses:category_edit",
        "expenses:category_move",
        "expenses:category_order",
        # Projecten (#234), like Categorieën: on the main device only.
        "expenses:project_list",
        "expenses:project_archive",
        "expenses:project_delete",
        "expenses:project_edit",
        "expenses:project_move",
        "expenses:project_order",
        "expenses:delete",
        "expenses:new_receipts_notice",
        "expenses:paid",
        "expenses:asset",
        "expenses:asset_delete",
        "expenses:paid_undo",
        "expenses:photo",
        "expenses:photo_upload",
        "expenses:process",
        "expenses:process_item",
        "expenses:receipt_delete",
        "expenses:receipt_upload",
        "expenses:tray",
        "expenses:tray_attach",
        "expenses:tray_attach_undo",
        "expenses:tray_delete",
        "hours:delete",
        "hours:invoice",
        "mileage:delete",
        "reports:vat_return_file",
        "reports:vat_return_undo",
        "devices:index",
        "devices:add",
        "devices:add_code",
        "devices:first_copy",
        "devices:link_code",
        "devices:link_status",
        "devices:this",
        "devices:turn_off",
        "devices:device",
        "devices:unlink",
        "devices:read_file",
        "devices:take_over",
        # "Ik ben op mijn telefoon begonnen" on the computer (step 6e, T08).
        "devices:from_phone",
    }
)

# What needs WeasyPrint to make (issue #74, step 6b): on an installation
# that makes no PDF (core.abilities.makes_pdf) these answer 404, and no page
# links to them. A document's PDF is not here: there it comes from the copy
# (devices.copy_pdfs). The app for iPhone and iPad makes PDFs (step 6f).
NEEDS_PDF = frozenset(
    {
        "documents:e_invoice",
        "reports:profit_and_loss_pdf",
    }
)
# What needs lxml (the auditfile in the export): 404 where no files are made
# (core.abilities.makes_files; the app for iPhone and iPad).
NEEDS_FILES = frozenset({"business:export_zip"})

# Before the first copy is in (K04), and once unlinked (K08): only what of
# OWN has nothing to do with the copy.
WHILE_LINKING = OWN - {
    "feedback",
    "feedback_quick",
    "updated_seen",
    "business:password",
    "business:appearance",
    "business:backups_dropbox",
    "business:backups_webdav",
    "devices:pair",
    "devices:pair_code",
    "devices:unlink_self",
}
# Unlinked (K08), also a backup back: this installation becomes a main
# device of its own then (core.backup_views).
WHEN_UNLINKED = WHILE_LINKING | {"business:backups_restore"}
# An installation that makes no files is never a main device (product-owner
# agent 2026-12-03, 6b, 7): before it is linked, only linking is there.
FIRST_START_WITHOUT_FILES = (WHILE_LINKING - {"business:updates_install"}) | {
    # The welcome with only "Koppelen met je hoofdapparaat" (design K00 in
    # the app, docs/design/ronde-74-ios/).
    "home",
    # "Nog niet, hier beginnen" (step 6e).
    "devices:begin",
    "devices:pair",
    "devices:pair_code",
    "devices:pair_fetch",
    "business:backups_dropbox",
    "business:backups_webdav",
}


def route_name(match) -> str:
    """A route's name as schermen.toml has it: "namespace:name", or its
    path for an address without a name."""
    if match.url_name:
        return match.view_name
    return "/" + match.route


# Not in the app for iPhone and iPad at all (settings.IOS; issue #74, step 6c;
# product-owner agent 2026-12-06): the App Store updates it, the iPhone's
# own lock is its lock, and it is never a main device, so it makes no new
# administration, imports nothing and restores no backup. 404, before any
# other rule.
NOT_IN_THE_APP = frozenset(
    {
        "business:updates",
        "business:updates_check",
        "business:updates_install",
        "business:password",
        "business:backups_restore",
        "onboarding_start",
        "onboarding",
        "onboarding_done",
        "sample_data_fill",
        "imports:upload",
        "imports:upload_other",
        "imports:template",
        "imports:commit",
        "imports:cancel",
    }
)
