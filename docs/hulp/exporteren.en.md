# Exporting

Want to use your administration outside Huismus, for your accountant or in
a spreadsheet? Download an export: one ZIP with your invoices, quotes,
customers and expenses as CSV, the PDFs and receipts, and an audit file per
year. You can open it without Huismus.

## Downloading an export

Open **Settings → Export**. Choose **Everything** or one year and click
**Download ZIP**. On the **Year overview**, **Export →** takes you to the
same page with that year already chosen.

A year counts by invoice date, as on the year overview. An expense counts by
its own date. All customers are always included, archived ones too.

## What's in it

- **invoices.csv**: a row per invoice and credit note, with the customer as
  on the invoice, the amounts, revenue and VAT per rate, and whether it's
  paid.
- **quotes.csv**: a row per quote, with its status and the invoice it
  became.
- **lines.csv**: the lines of every invoice, credit note and quote.
- **customers.csv**: all your customers, with their date of birth if you filled
  it in.
- **contact-persons.csv**: the contact persons at your customers.
- **expenses.csv** and **expense-lines.csv**: your expenses, and the
  category per line.
- **expense-payments.csv**: each payment of an expense you still had to pay,
  in parts too. Only when there are any.
- **hours.csv**: your hours, with the customer, the rate and the amount.
  Only if you have hours in that period.
- **mileage.csv**: your trips, with from, to, purpose and kilometres. Only
  if you have trips in that period.
- **vat-returns.csv**: the amounts Huismus recorded when you said you filed
  a return, per period and box. Only if you recorded a return.
- **pdf/invoices**, **pdf/credit-notes** and **pdf/quotes**: every PDF,
  named after its number. It's the same PDF **Download** gives you. For an
  invoice from Moneybird, that's the original PDF.
- **receipts**: every receipt, with the expense's number in front.
- **auditfile-2025.xaf**: the year's audit file. Choose **Everything** and
  there's an audit file per year. See [The audit file](#the-audit-file).

Drafts aren't included. Neither is an invoice you turned back into a draft
with **Edit anyway**, until you issue it again.

## The amounts

A credit note is negative in the export. Add up a year's **amount excl.
VAT** column and you get the year overview's revenue.

Each VAT rate gets two columns, for example **revenue 21%** and **VAT 21%**.
Lines with VAT reverse charged go in **revenue reverse charge**. An invoice
from Moneybird with different VAT (from a discount, say) shows one "VAT" row
in Huismus. For such an invoice the columns per rate stay empty and only the
totals are filled in.

## The audit file

An audit file is the file an accounting program reads: your accountant or
another bookkeeping app gets your year in one go. Huismus makes it in version
4.0 (XAF), as the Dutch tax authority describes it on
[odb.belastingdienst.nl](https://odb.belastingdienst.nl/documentatie/xml-auditfile-financieel-xaf-4-0-3/).

It holds your customers, your invoices and credit notes, the payments and
your expenses, booked on a fixed chart of accounts. Revenue and costs are
the same as on the year overview. If you charge VAT, the VAT per box is the
same as on the VAT return report. Each expense category gets an account of
its own, with the category's name, a fixed number and the type of cost you
chose for it (see [Categories](uitgaven.en.md#categories)).

An [investment](uitgaven.en.md#investments) is in it with its depreciation
per month, and in the opening balance of the next year. The export also has
`investeringen.csv`.

Your [loans](boekhouder.en.md#loans) and your [stock](boekhouder.en.md#stock)
are only in the audit file, not in the CSV files. A
[backup](back-ups.en.md) takes everything along.

Did you import bank statements? Then each account is in it with its balance,
as on the statement. A bank line you skipped or Huismus didn't recognise is on
**Bank lines still to process**. A bank line you called **Private** is on
**Private withdrawals** or **Private deposits**. An expense you paid privately
is on **Private deposits**; a payment you received privately, on **Private
withdrawals**.

Did you fill in your
[opening balance](boekhouder.en.md#the-balance-sheet-and-the-annual-accounts)?
Then every year from that day on begins with your whole balance sheet, your
equity too. Without it, Huismus doesn't know your equity. The year then begins
with what Huismus does know, like open invoices and your bank balance. The
amount against it is on **Opening balance, to be allocated**; your accountant
allocates it.

## Opening it in a spreadsheet

The CSVs use a semicolon between columns and a comma in amounts
("1234,56"), without a separator for thousands. Dates look like 2026-11-02.
Excel and Numbers in Dutch open them right away. A spreadsheet in English
may ask which separator to use: choose the semicolon.

If a text starts with `=`, `+`, `-` or `@`, Huismus puts a `'` in front.
Otherwise a spreadsheet takes it for a formula and runs it.

You can import an export again, into a new Huismus: see
[Importing from another bookkeeping app or Excel](importeren.en.md).

An export isn't a backup. You restore a backup into Huismus; an export is
for using your data somewhere else. How backups work is explained in
[Backups](back-ups.en.md).
