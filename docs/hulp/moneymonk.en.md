# Moving from MoneyMonk

Are your books in MoneyMonk? Then you get your data out, have an AI
assistant convert it to the Huismus template, and import it. Huismus does a
trial run first and only saves something when you choose to.

## Getting your data out of MoneyMonk

MoneyMonk has no export with everything in it. You download a file per part.
[This is how MoneyMonk describes it in its help](https://www.moneymonk.nl/help/445-welke-gegevens-kan-ik-exporteren-uit-moneymonk-).

1. **Contacts:** choose
   **<span lang="nl">Rapportages › Exporteren › Exporteer in CSV</span>**.
   You get a CSV with all your contacts. [This is how MoneyMonk describes it
   in its help](https://www.moneymonk.nl/help/447-hoe-kan-ik-mijn-contacten-exporteren-naar-excel).
2. **Files:** choose
   **<span lang="nl">Rapportages › Exporteren › Per boekjaar</span>**. Choose
   the financial year and click **<span lang="nl">Genereer export</span>**.
   When the export is ready, click
   **<span lang="nl">Download export</span>**. You get a zip with folders,
   among them **<span lang="nl">Verkoopfacturen</span>**,
   **<span lang="nl">Offertes</span>** and
   **<span lang="nl">Inkoopfacturen</span>**. Do this for every year. [This is
   how MoneyMonk describes it in its help](https://www.moneymonk.nl/help/446-hoe-kan-ik-mijn-bestanden-uit-moneymonk-exporteren).
3. **Entries:** choose
   **<span lang="nl">Rapportages › Grootboekmutatiekaart</span>**, click
   **<span lang="nl">Downloaden</span>** at the top right and choose CSV.
   [This is how MoneyMonk describes it in its help](https://www.moneymonk.nl/help/89-hoe-download-ik-de-grootboekmutatiekaart).
4. **Audit file:** choose **<span lang="nl">Rapportages › Auditfile</span>**.
   Choose the year and click **<span lang="nl">Download XML Auditfile</span>**.
   Do this for every year. The assistant uses it to check whether an invoice
   is missing. [This is how MoneyMonk describes it in its help](https://www.moneymonk.nl/help/127-hoe-kan-ik-een-auditfile-downloaden).

According to MoneyMonk, your own sales invoices and the receipts you scanned
are in the zip. [This is how MoneyMonk describes it in its help](https://www.moneymonk.nl/help/525-welke-stappen-moet-ik-doorlopen-om-mijn-boekjaar-af-te-sluiten-in-moneymonk).
An export of all your invoices as CSV isn't in MoneyMonk's help, only one of
your outstanding invoices. [This is how MoneyMonk describes it in its
help](https://www.moneymonk.nl/help/317-welke-rapportages-kan-ik-maken-in-moneymonk). That's why the assistant reads your invoices from the PDFs,
with their lines. That's a lot of work, so do it per year if you have many
invoices. The trial run then checks every total. The PDFs come along: in
Huismus, every invoice keeps the PDF your customer received.

In MoneyMonk, a credit note is called a
<span lang="nl">creditfactuur</span>. It always belongs to an invoice. [This
is how MoneyMonk describes it in its help](https://www.moneymonk.nl/help/38-hoe-maak-ik-een-creditfactuur-op-een-verkoopfactuur).

## Converting with an AI assistant

1. In Huismus, open **Import**, choose **From another bookkeeping app or
   Excel** and click **Download template**.
2. Open an AI assistant, such as ChatGPT or Claude. This is an ordinary chat
   you add files to, not the connection under
   [AI assistants](ai-assistenten.en.md).
3. Add the template and all your files from MoneyMonk to the chat. Copy
   the instructions below and paste them in.

You do let that service read your books.

```text
I'm moving from MoneyMonk to Huismus. Convert my data to the Huismus import template.

What I'm giving you:
- the Huismus import template (a zip);
- my export from MoneyMonk: my contacts (CSV), per financial year a zip with files, the general ledger entries ("grootboekmutatiekaart", CSV) and per financial year an audit file (XML).

Where it goes:
- Contacts that are customers → customers.csv.
- Every PDF of an invoice or "creditfactuur" in the folder Verkoopfacturen → a row in invoices.csv and the lines in lines.csv, as they are on the PDF. A "creditfactuur" is a credit note. The PDF itself → the folder for PDFs of invoices or credit notes.
- Every PDF in the folder Offertes → quotes.csv and lines.csv.
- Take expenses from the general ledger entries → expenses.csv and expense-lines.csv. Only take entries for purchases and costs as expenses, not sales, bank or payments.
- Files in the folder Inkoopfacturen → the receipts folder.
- Use the audit file to check whether an invoice is missing or a total differs.

How to fill in the template:
- First read README.txt in the template. Write amounts, dates and folder names as it says.
- Keep the first row with column names of each file exactly as it is. Replace the example row with my data.
- Don't make anything up. If something isn't in my files, leave the cell empty. If you don't know which column goes where, ask me first.
- Copy amounts exactly as they are in my files, to the cent. Don't recalculate totals and don't round anything.
- Copy invoice and credit note numbers exactly. Don't renumber anything.
- Give every customer a customer number and use that number for their invoices and quotes too.
- A credit note gets "credit note" as its kind, negative amounts, and in "credited invoice" the number of the invoice it belongs to.
- For every invoice line, copy the VAT rate, also when it is 0. If an invoice line has no rate, don't fill one in but ask me.
- For every expense, copy the VAT rate and the VAT amount, also when they are 0. If an expense has no rate, leave it empty.
- Leave out drafts.
- Put the PDFs of invoices and credit notes in the folders README.txt names, with the number as the file name. Receipts go in the receipts folder, with their file name in the receipts column of expenses.csv. Separate several receipts for one expense with " | ".
- Give everything back to me as one zip, with the same file names as the template. Leave out a file that stays empty.

Below the zip, give me a list: what you couldn't copy, what you left empty, and where my files contradict each other.
```

You get a zip back. Read the list below it: what the assistant couldn't
copy, you add yourself or leave out.

## Importing and checking

In Huismus, drag the zip to the box under **From another bookkeeping app or
Excel** and click **Start trial run**. The trial run saves nothing. Huismus
checks every invoice, to the cent, and tells you what doesn't add up. What you
see then is explained in [Importing from another bookkeeping app or
Excel](importeren.en.md#what-the-trial-run-shows).

If everything is right, click **Import now**. Then compare your revenue per
year under **Reports › Year overview** with the one in MoneyMonk.

## When you cancel

According to MoneyMonk, after you cancel you get a free
<span lang="nl">Uitloopabonnement</span> of 12 months, from the end of your
current period. In it, you can log in to view and download your data, but
not add or change anything. MoneyMonk advises exporting the audit file of
all your financial years, and an export of your files per financial year.
[This is how MoneyMonk describes it in its help](https://www.moneymonk.nl/help/196-wat-gebeurt-er-met-mijn-data-als-ik-mijn-abonnement-opzeg).
