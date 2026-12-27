# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Every tool the AI connection offers, in the order the assistant's app
lists them."""

from django.utils.translation import gettext_lazy

from huismus.assistants import receipts
from huismus.contacts.models import Contact
from huismus.documents.forms import PAYMENT_METHOD_CHOICES
from huismus.expenses.models import UsedFor, VatRate

from .bank import (
    book_bank_line,
    confirm_bank_match,
    preview_bank_booking,
    restore_bank_line,
    skip_bank_line,
    undo_bank_booking,
)
from .base import Tool
from .confirm import issue_document, mail_document, preview_issue, preview_mail, send_quote_tool
from .contacts import CONTACT_FIELDS, add_contact, archive_contact, update_contact
from .documents import (
    QUOTE_ANSWERS,
    answer_quote,
    convert_quote,
    copy_document_tool,
    delete_draft_tool,
    preview_delete,
    preview_payment,
    preview_reminder,
    preview_reopen,
    record_payment_tool,
    reopen_document,
    send_reminder,
    undo_reopen_tool,
)
from .drafts import create_credit_note_draft, create_draft, update_draft
from .expenses import (
    add_category,
    add_expense,
    attach_receipt,
    delete_category_tool,
    delete_expense_tool,
    list_receipts,
    read_receipt,
    rename_category,
    update_expense,
)
from .read import (
    STATUS_FILTERS,
    get_document,
    get_document_pdf,
    get_overview,
    get_settings,
    get_vat_return,
    get_year_overview,
    list_bank,
    list_categories,
    list_expenses,
    search_contacts,
    search_documents,
)

_ID = {"id": {"type": "integer", "description": "The document's id in Huismus."}}


def _id_of(what: str) -> dict:
    return {"id": {"type": "integer", "description": f"The {what}'s id in Huismus."}}


_YEAR = {"year": {"type": "integer", "description": "Calendar year; default: this year."}}
_LIMIT = {"limit": {"type": "integer", "minimum": 1, "maximum": 100, "description": "Default 20."}}
_DATE = {"type": "string", "format": "date", "description": "YYYY-MM-DD"}
_MAIL = {
    **_ID,
    "terms": {
        "type": "boolean",
        "description": (
            "Only for a quote: also send the user's terms and conditions, when they are in the "
            "settings. Default true; false leaves them out."
        ),
    },
    "accept_link": {
        "type": "boolean",
        "description": (
            "Only for a quote that can still be accepted: add a line with a link that lets the "
            "customer accept it by mail. Default true; false leaves it out."
        ),
    },
}
_PAYMENT = {
    "id": {"type": "integer", "description": "The issued invoice's id."},
    "amount": {"type": ["string", "number"], "description": 'In euros, for example "1.250,00".'},
    "paid_on": {**_DATE, "description": "YYYY-MM-DD; default: today."},
    "method": {"type": "string", "enum": [value for value, _label in PAYMENT_METHOD_CHOICES]},
    "note": {"type": "string"},
}
_LINES = {
    "type": "array",
    "minItems": 1,
    "items": {
        "type": "object",
        "properties": {
            "description": {"type": "string"},
            "quantity": {
                "type": ["number", "string", "null"],
                "description": "Leave out for a fixed price: the unit price is the line total.",
            },
            "unit": {"type": "string", "description": "For example uur, stuk."},
            "unit_price": {
                "type": ["string", "number"],
                "description": (
                    'In euros, for example "85" or "1.250,00". Without VAT, unless the '
                    "document has prices_include_vat: then including VAT."
                ),
            },
            "vat_percent": {
                "type": "integer",
                "enum": [0, 9, 21],
                "description": (
                    "Omit to use the default: 21 when the KOR is off, 0 when it is on. "
                    "With the KOR on, only 0 is allowed."
                ),
            },
            "project": {
                "type": "string",
                "description": "What the work was for: the name of one of the user's "
                "active projects (a job, a client or a part of the business), or an "
                "empty string or omitted for none. Huismus never makes one here.",
            },
        },
        "required": ["description", "unit_price"],
        "additionalProperties": False,
    },
}
_EXPENSE_LINES = {
    "type": "array",
    "minItems": 1,
    "items": {
        "type": "object",
        "properties": {
            "description": {"type": "string"},
            "amount": {
                "type": ["string", "number"],
                "description": 'Gross, in euros, for example "42,35".',
            },
            "vat_info": {
                "type": ["string", "number", "null"],
                "description": "The VAT on the receipt, for information "
                "only. Required when the user doesn't use the KOR; 0 when "
                "the receipt shows no VAT.",
            },
            "vat_rate": {
                "type": ["string", "null"],
                "enum": [*VatRate.values, None],
                "description": "The VAT rate on the receipt: 21, 9, 0 (0% or "
                "no VAT), or reverse charged by a supplier in the Netherlands "
                "(reverse_nl), another EU country (reverse_eu) or outside the "
                "EU (reverse_non_eu). Required when the user doesn't use the "
                "KOR; never guess it.",
            },
            "category": {
                "type": "string",
                "description": "A category by its name (list_categories); a "
                "new name makes a new category. Omit for none.",
            },
            "used_for": {
                "type": "string",
                "enum": UsedFor.values,
                "description": "Only when the user has exempt work next to "
                "work with VAT: which work the cost is for (taxed, exempt, or "
                "both: shared, deducted by the revenue). Ask the user; "
                "omitted, it is taxed.",
            },
            "project": {
                "type": "string",
                "description": "What the cost was for: the name of one of the "
                "user's active projects (a job, a client or a part of the "
                "business), or an empty string for none. Huismus never makes "
                "one here. Omit it to keep the line's project.",
            },
        },
        "required": ["amount"],
        "additionalProperties": False,
    },
}
_EXPENSE_FIELDS = {
    "date": {**_DATE, "description": "YYYY-MM-DD; default: today."},
    "supplier": {"type": "string"},
    "description": {"type": "string"},
}
_CONTACT_FIELDS = {
    name: {"type": "integer"} if name == "payment_terms_days" else {"type": "string"}
    for name in CONTACT_FIELDS
}
_CONTACT_FIELDS["delivery_method"] = {
    "type": "string",
    "enum": [value for value, _label in Contact._meta.get_field("delivery_method").choices] + [""],
}
_CONTACT_FIELDS["birth_date"] = {
    **_DATE,
    "description": (
        "The customer's date of birth, YYYY-MM-DD; empty clears it. It is printed on new "
        "invoices and credit notes. Answers only say whether there is one (has_birth_date)."
    ),
}
_BANK_LINE = {"id": {"type": "integer", "description": "The bank line's id, from list_bank."}}
_BANK_TARGET = {
    "invoice_id": {"type": "integer", "description": "Money in: an issued invoice's id."},
    "expense_id": {"type": "integer", "description": "Money out: an expense's id."},
}
_DRAFT_FIELDS = {
    "reference": {"type": "string", "description": "The customer's own reference (kenmerk)."},
    "issue_date": _DATE,
    "due_date": {**_DATE, "description": "YYYY-MM-DD; default: from the payment terms."},
    "expiry_date": {**_DATE, "description": "Quotes only: valid until, YYYY-MM-DD."},
    "language": {"type": "string", "enum": ["nl", "en"]},
    "intro_text": {"type": "string"},
    "footer_text": {"type": "string"},
    "notes": {"type": "string", "description": "Internal notes, not on the PDF."},
}

TOOLS = (
    Tool(
        "get_overview",
        gettext_lazy("Overzicht bekijken"),
        "read",
        "Revenue for a year, open and overdue invoices, how revenue compares with the "
        "KOR limit the user set (when the KOR is on), and to_do: what waits for the user "
        "now, as the list Te doen on Huismus's Overzicht shows it (bank lines, overdue "
        "invoices, quotes waiting for an answer, drafts, receipts and expenses to check). "
        "path is the place in Huismus, after Huismus's address.",
        _YEAR,
        (),
        get_overview,
    ),
    Tool(
        "search_documents",
        gettext_lazy("Documenten zoeken"),
        "read",
        "Find invoices, credit notes and quotes, newest first. query matches the number "
        "or the customer's name.",
        {
            "kind": {"type": "string", "enum": ["invoice", "credit_note", "quote"]},
            "status": {"type": "string", "enum": list(STATUS_FILTERS)},
            "query": {"type": "string"},
            "contact_id": {"type": "integer"},
            **_YEAR,
            **_LIMIT,
        },
        (),
        search_documents,
    ),
    Tool(
        "get_document",
        gettext_lazy("Document openen"),
        "read",
        "One invoice, credit note or quote with its lines, totals and payment state.",
        _ID,
        ("id",),
        get_document,
    ),
    Tool(
        "search_contacts",
        gettext_lazy("Klanten zoeken"),
        "read",
        "Find customers by name, e-mail or city, archived ones left out. Their id is what "
        "create_draft needs. A new customer is made with add_contact.",
        {"query": {"type": "string"}, **_LIMIT},
        (),
        search_contacts,
    ),
    Tool(
        "list_expenses",
        gettext_lazy("Uitgaven bekijken"),
        "read",
        "The expenses of a year (gross amounts) and the year's costs in total: gross, "
        "or without VAT when total_without_vat is true, with input_vat apart.",
        _YEAR,
        (),
        list_expenses,
    ),
    Tool(
        "get_vat_return",
        gettext_lazy("Btw-aangifte bekijken"),
        "read",
        "The VAT return report of a period, as on Huismus's page Rapporten > Btw-aangifte: "
        "revenue and VAT per box, 5a, 5b (with the reverse charged part apart), and to_pay "
        "or to_get_back. period is a quarter (2026-Q3), a month (2026-07) or a year (2026); "
        "default, and for a period that hasn't begun, the last finished quarter: check "
        "period in the answer. Pass the boxes on as they are: don't move amounts between "
        "boxes or fill in boxes Huismus doesn't give. not_counted lists what Huismus could "
        "not put in a box; always tell the user when it isn't empty (documents open with "
        "get_document, expenses are in list_expenses). Huismus files nothing: the user "
        "copies the amounts into their return. filed_on: the user recorded this return as "
        "filed on that day; changed_since_filing then lists the amounts that differ since, "
        "tell the user. With the KOR on there are no figures, only note.",
        {
            "period": {
                "type": "string",
                "description": "2026-Q3, 2026-07 or 2026; default: the last finished quarter.",
            }
        },
        (),
        get_vat_return,
    ),
    Tool(
        "get_year_overview",
        gettext_lazy("Jaaroverzicht bekijken"),
        "read",
        "The year overview, as on Huismus's page Rapporten > Jaaroverzicht: revenue (without "
        "VAT), costs, profit, per quarter and costs per category. costs_label says what the "
        "costs are: gross, or without VAT when costs_without_vat is true, with input_vat "
        "apart. Pass the amounts on as they are.",
        _YEAR,
        (),
        get_year_overview,
    ),
    Tool(
        "list_bank",
        gettext_lazy("Bank bekijken"),
        "read",
        "The bank page: the lines of the bank statements the user read in. to_do: lines that "
        "fit an invoice (money in) or an expense (money out), with Huismus's proposal, or "
        "choices when the user must pick. booked: the latest statement's booked lines. "
        "not_recognised: lines that fit nothing, often private money; nothing to do. "
        "Huismus reads statements only when the user reads one in, on that page. "
        "limit applies to not_recognised only.",
        {**_LIMIT},
        (),
        list_bank,
    ),
    Tool(
        "list_categories",
        gettext_lazy("Categorieën bekijken"),
        "read",
        "The expense categories, with how many expenses each has. add_expense takes a "
        "category by its name.",
        {},
        (),
        list_categories,
    ),
    Tool(
        "get_document_pdf",
        gettext_lazy("PDF van een document"),
        "read",
        "The PDF of an invoice, credit note or quote, as an attachment you can show the "
        "user. For an issued or sent document it is the PDF the customer gets: made_by "
        "says whether it is the original from the import or made by Huismus. A draft "
        "gives a preview marked VOORBEELD (preview is true): never present it as the "
        "invoice.",
        _ID,
        ("id",),
        get_document_pdf,
    ),
    Tool(
        "get_settings",
        gettext_lazy("Instellingen bekijken"),
        "read",
        "The settings an assistant needs: whether the KOR is on, or no VAT for another "
        "reason, the default language, currency, payment terms, the next numbers if "
        "issued now (nothing is reserved) and whether mailing is set up. Addresses, "
        "registration numbers, the bank account, passwords and keys are not given.",
        {},
        (),
        get_settings,
    ),
    Tool(
        "list_receipts",
        gettext_lazy("Bonnetjes zonder uitgave bekijken"),
        "read",
        "The receipts that wait for an expense: Huismus fetched them from the user's "
        "receipts folder. To process them: read each with read_receipt, then add_expense "
        "with its receipt_id. One receipt is one expense. vat_required is true when the "
        "user doesn't use the KOR: each line then needs the VAT and its rate from the "
        "receipt.",
        {},
        (),
        list_receipts,
    ),
    Tool(
        "read_receipt",
        gettext_lazy("Bonnetje lezen"),
        "read",
        "One receipt without an expense: a photo or a scanned page as an image, and the "
        f"text of a PDF's first {receipts.MAX_PAGES} pages. Read date, supplier, what was "
        "bought, the total paid (gross) and the VAT as the receipt shows it. "
        "Never guess an amount or VAT. "
        "When vat_required is true and the VAT or its rate isn't on the receipt or can't "
        "be read, "
        "don't fill in 0: skip the receipt. Otherwise leave vat_info out when the receipt "
        "shows none. Skip it too when it isn't a receipt or holds more than one. Tell "
        "the user which you skipped and why; they stay in Huismus. Before adding, check "
        "list_expenses for one with the same date and amount, and ask the user when "
        "there is.",
        _ID,
        ("id",),
        read_receipt,
    ),
    Tool(
        "add_expense",
        gettext_lazy("Uitgave toevoegen"),
        "add",
        "Add an expense: what the user paid, as gross amounts (including any VAT). "
        "With receipt_id, the receipt from list_receipts goes onto the expense; other "
        "receipts the user adds in Huismus, at path. "
        "Huismus marks it 'to check' until the user says it's right there. "
        "A category name that isn't there yet makes a new category: new_categories in the "
        "answer names them, tell the user. "
        "filed_return in the answer: the expense is in a period whose VAT return the user "
        "recorded as filed; tell the user that return no longer matches.",
        {
            **_EXPENSE_FIELDS,
            "lines": _EXPENSE_LINES,
            "receipt_id": {
                "type": "integer",
                "description": "A receipt from list_receipts that this expense is for.",
            },
        },
        ("lines",),
        add_expense,
    ),
    Tool(
        "update_expense",
        gettext_lazy("Uitgave wijzigen"),
        "change",
        "Change an expense through the expense page's forms. Fields left out stay as they "
        "are; lines, when given, replace all lines (same rules as add_expense). Huismus "
        "marks it 'to check' again, so the user sees the change. "
        "filed_return in the answer: the expense is in a period whose VAT return the user "
        "recorded as filed; tell the user that return no longer matches.",
        {**_id_of("expense"), **_EXPENSE_FIELDS, "lines": _EXPENSE_LINES},
        ("id",),
        update_expense,
    ),
    Tool(
        "attach_receipt",
        gettext_lazy("Bonnetje aan uitgave hangen"),
        "change",
        "Put a receipt from list_receipts onto an expense there is. Huismus marks the "
        "expense 'to check' again. Other files the user adds in Huismus.",
        {
            "expense_id": {"type": "integer"},
            "receipt_id": {"type": "integer", "description": "A receipt from list_receipts."},
        },
        ("expense_id", "receipt_id"),
        attach_receipt,
    ),
    Tool(
        "preview_delete",
        gettext_lazy("Verwijderen voorbereiden"),
        "read",
        "What delete_draft, delete_expense or delete_category will remove, and what follows "
        "from it (a receipt goes with an expense). Show this to the user first.",
        {
            "what": {"type": "string", "enum": ["draft", "expense", "category"]},
            "id": {"type": "integer"},
        },
        ("what", "id"),
        preview_delete,
    ),
    Tool(
        "delete_expense",
        gettext_lazy("Uitgave verwijderen"),
        "confirm",
        "Delete an expense with its receipts and other attachments. Call preview_delete first. "
        "filed_return in the answer: the expense is in a period whose VAT return the user "
        "recorded as filed; tell the user that return no longer matches.",
        _id_of("expense"),
        ("id",),
        delete_expense_tool,
    ),
    Tool(
        "add_category",
        gettext_lazy("Categorie toevoegen"),
        "change",
        "Add an expense category, at the bottom of the list.",
        {"name": {"type": "string"}},
        ("name",),
        add_category,
    ),
    Tool(
        "rename_category",
        gettext_lazy("Categorie hernoemen"),
        "change",
        "Give a category another name. Its expenses keep it.",
        {**_id_of("category"), "name": {"type": "string"}},
        ("id", "name"),
        rename_category,
    ),
    Tool(
        "delete_category",
        gettext_lazy("Categorie verwijderen"),
        "confirm",
        "Delete a category without expenses. One with expenses is refused: give them "
        "another category first. Call preview_delete first.",
        _id_of("category"),
        ("id",),
        delete_category_tool,
    ),
    Tool(
        "add_contact",
        gettext_lazy("Klant toevoegen"),
        "change",
        "Add a customer: a company name, or a first and last name. Without "
        "customer_number Huismus gives the next one.",
        _CONTACT_FIELDS,
        (),
        add_contact,
    ),
    Tool(
        "update_contact",
        gettext_lazy("Klant wijzigen"),
        "change",
        "Change a customer, archived or not. Fields left out stay as they are. Issued "
        "documents keep the details they were issued with. Contact persons the user "
        "manages in Huismus.",
        {**_id_of("customer"), **_CONTACT_FIELDS},
        ("id",),
        update_contact,
    ),
    Tool(
        "archive_contact",
        gettext_lazy("Klant archiveren"),
        "change",
        "Archive a customer (archived true) or bring one back (false). An archived "
        "customer is left out of search_contacts and of new documents; nothing is deleted.",
        {**_id_of("customer"), "archived": {"type": "boolean"}},
        ("id", "archived"),
        archive_contact,
    ),
    Tool(
        "preview_bank_booking",
        gettext_lazy("Boeking voorbereiden"),
        "read",
        "What a bank line's booking will do. For a line under to_do: with invoice_id "
        "(money in) or expense_id (money out) what book_bank_line does, without them "
        "what confirm_bank_match does with Huismus's proposal. For a booked line: what "
        "undo_bank_booking takes away. Show this to the user first.",
        {**_BANK_LINE, **_BANK_TARGET},
        ("id",),
        preview_bank_booking,
    ),
    Tool(
        "confirm_bank_match",
        gettext_lazy("Voorstel bevestigen"),
        "confirm",
        "Book a bank line under to_do as Huismus proposed: a payment on the invoice, or "
        "the link to the expense. Call preview_bank_booking first.",
        _BANK_LINE,
        ("id",),
        confirm_bank_match,
    ),
    Tool(
        "book_bank_line",
        gettext_lazy("Bankregel boeken"),
        "confirm",
        "Book a bank line under to_do on an invoice the user chose (money in: a payment) "
        "or link it to an expense (money out). Call preview_bank_booking first.",
        {**_BANK_LINE, **_BANK_TARGET},
        ("id",),
        book_bank_line,
    ),
    Tool(
        "skip_bank_line",
        gettext_lazy("Bankregel overslaan"),
        "change",
        "Move a bank line from to_do to Overgeslagen: nothing to book, for example "
        "private money. restore_bank_line brings it back.",
        _BANK_LINE,
        ("id",),
        skip_bank_line,
    ),
    Tool(
        "restore_bank_line",
        gettext_lazy("Bankregel terugzetten"),
        "change",
        "Bring a skipped bank line back to to_do.",
        _BANK_LINE,
        ("id",),
        restore_bank_line,
    ),
    Tool(
        "undo_bank_booking",
        gettext_lazy("Boeking terugdraaien"),
        "confirm",
        "Undo a booked bank line: money in loses its payment on the invoice, money out "
        "only its link (the expense stays). The line goes back to to_do. Call "
        "preview_bank_booking first.",
        _BANK_LINE,
        ("id",),
        undo_bank_booking,
    ),
    Tool(
        "create_draft",
        gettext_lazy("Concept maken"),
        "draft",
        "Make a draft invoice or quote for an existing contact. It gets no number until it "
        "is issued (invoice) or sent (quote).",
        {
            "kind": {"type": "string", "enum": ["invoice", "quote"]},
            "contact_id": {"type": "integer"},
            "lines": _LINES,
            **_DRAFT_FIELDS,
        },
        ("kind", "contact_id", "lines"),
        create_draft,
    ),
    Tool(
        "update_draft",
        gettext_lazy("Concept wijzigen"),
        "draft",
        "Change a draft invoice, quote or credit note that has no number yet. Fields left "
        "out stay as they are; lines, when given, replace all lines.",
        {**_ID, "contact_id": {"type": "integer"}, "lines": _LINES, **_DRAFT_FIELDS},
        ("id",),
        update_draft,
    ),
    Tool(
        "create_credit_note_draft",
        gettext_lazy("Creditnota-concept maken"),
        "draft",
        "Start a draft credit note for an issued invoice, with the invoice's lines (or "
        "none when it was already partly credited). Adjust it with update_draft.",
        {"id": {"type": "integer", "description": "The issued invoice's id."}},
        ("id",),
        create_credit_note_draft,
    ),
    Tool(
        "preview_issue",
        gettext_lazy("Uitgeven voorbereiden"),
        "read",
        "What issuing a draft invoice or credit note, or sending a draft quote, will do: "
        "customer, total, the number it will get, and a KOR-limit line when it applies. "
        "Show this to the user before calling issue_document or send_quote.",
        _ID,
        ("id",),
        preview_issue,
    ),
    Tool(
        "issue_document",
        gettext_lazy("Factuur uitgeven"),
        "confirm",
        "Issue a draft invoice or credit note: it gets its number and can no longer be "
        "changed or deleted. Call preview_issue first.",
        _ID,
        ("id",),
        issue_document,
    ),
    Tool(
        "send_quote",
        gettext_lazy("Offerte verzenden"),
        "confirm",
        "Mark a draft quote as sent: it gets its number. This does not mail it; use "
        "mail_document for that. Call preview_issue first.",
        _ID,
        ("id",),
        send_quote_tool,
    ),
    Tool(
        "convert_quote",
        gettext_lazy("Offerte omzetten naar factuur"),
        "draft",
        "Make a draft invoice from a quote, with its customer, lines and texts, as the "
        "button in Huismus does. The quote stays as it is.",
        _ID,
        ("id",),
        convert_quote,
    ),
    Tool(
        "copy_document",
        gettext_lazy("Kopie als concept"),
        "draft",
        "A new draft of the same kind with the customer, lines and texts of an invoice or "
        "quote, in any status. It has no number, dates or notes yet. Credit notes are not "
        "copied.",
        _ID,
        ("id",),
        copy_document_tool,
    ),
    Tool(
        "preview_payment",
        gettext_lazy("Betaling voorbereiden"),
        "read",
        "What record_payment will do with these values: the invoice, the amount, and what "
        "is outstanding after it (or overpaid). Show this to the user first.",
        _PAYMENT,
        ("id", "amount"),
        preview_payment,
    ),
    Tool(
        "record_payment",
        gettext_lazy("Betaling registreren"),
        "confirm",
        "Record a payment by hand on an issued invoice, as Betaling registreren in Huismus. "
        "Left out: paid_on is today, method is Overboeking (bank transfer); ask the user "
        "when you don't know them. "
        "A payment from the bank is booked with book_bank_line instead. Call "
        "preview_payment first.",
        _PAYMENT,
        ("id", "amount"),
        record_payment_tool,
    ),
    Tool(
        "preview_reminder",
        gettext_lazy("Herinnering voorbereiden"),
        "read",
        "Who send_reminder will mail, with what subject, for an overdue invoice. Show this "
        "to the user first.",
        _ID,
        ("id",),
        preview_reminder,
    ),
    Tool(
        "send_reminder",
        gettext_lazy("Herinnering sturen"),
        "confirm",
        "Mail a payment reminder for an overdue invoice to the customer's e-mail address, "
        "with the standard reminder text and the invoice as PDF. Call preview_reminder "
        "first.",
        _ID,
        ("id",),
        send_reminder,
        open_world=True,
    ),
    Tool(
        "answer_quote",
        gettext_lazy("Offerte beantwoorden"),
        "confirm",
        "Mark a sent quote as accepted, declined or expired. Huismus can't undo this. Show "
        "the quote with get_document first.",
        {
            **_ID,
            "answer": {"type": "string", "enum": list(QUOTE_ANSWERS)},
        },
        ("id", "answer"),
        answer_quote,
    ),
    Tool(
        "delete_draft",
        gettext_lazy("Concept verwijderen"),
        "confirm",
        "Delete a draft invoice, credit note or quote that has no number. Issued "
        "documents are never deleted. Call preview_delete first.",
        _ID,
        ("id",),
        delete_draft_tool,
    ),
    Tool(
        "preview_reopen",
        gettext_lazy("Toch bewerken voorbereiden"),
        "read",
        "What reopen_document (for an issued invoice or credit note) or undo_reopen (for "
        "one reopened before) will do, with Huismus's advice. Show this to the user first.",
        _ID,
        ("id",),
        preview_reopen,
    ),
    Tool(
        "reopen_document",
        gettext_lazy("Toch bewerken"),
        "confirm",
        "Turn an issued invoice or credit note back into a draft with the same number. "
        "The user then changes it in Huismus and issues it again; update_draft leaves a "
        "draft with a number alone. Usually a credit note is the better correction. Call "
        "preview_reopen first.",
        _ID,
        ("id",),
        reopen_document,
    ),
    Tool(
        "undo_reopen",
        gettext_lazy("Toch bewerken ongedaan maken"),
        "confirm",
        "Put a reopened invoice or credit note back exactly as it was issued. Call "
        "preview_reopen first.",
        _ID,
        ("id",),
        undo_reopen_tool,
    ),
    Tool(
        "preview_mail",
        gettext_lazy("Mailen voorbereiden"),
        "read",
        "Who mail_document will mail, with what subject, which attachments and which line "
        "below the message. Show this to the user first.",
        _MAIL,
        ("id",),
        preview_mail,
    ),
    Tool(
        "mail_document",
        gettext_lazy("Document mailen"),
        "confirm",
        "Mail an issued invoice or credit note, or a sent quote, as PDF to the customer's "
        "e-mail address, with the standard text. Call preview_mail first.",
        _MAIL,
        ("id",),
        mail_document,
        open_world=True,
    ),
)

BY_NAME = {tool.name: tool for tool in TOOLS}
