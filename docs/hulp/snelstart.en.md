# Moving from SnelStart

Are your books in SnelStart? Then you get your data out, have an AI
assistant convert it to the Huismus template, and import it. Huismus does a
trial run first and only saves something when you choose to.

## Getting your data out of SnelStart

These steps are for SnelStart Web, the version in your browser. There you
download two things per financial year: your attachments and your audit file.

1. Open your administration in SnelStart Web and click the three vertical
   books at the top right. Go to **<span lang="nl">Bestanden downloaden</span>**.
2. Choose the financial year and tick **<span lang="nl">Bijlagen</span>** and
   **<span lang="nl">Auditfiles</span>**. Click
   **<span lang="nl">Versturen</span>**.
3. Within 24 hours you get an email. Click
   **<span lang="nl">Bijlagen downloaden in SnelStart Web</span>** in the
   email, log in again and download the files.
4. Do this for every year you used SnelStart.

[This is how SnelStart describes it in its help](https://kennispleinweb.snelstart.nl/nl/bestanden-en-bijlagen-downloaden-in-snelstart-web).

The attachments are all attachments in your sales and purchase journals.
According to SnelStart, those are all receipts and invoices of that year, in
a zip. [This is how SnelStart describes it in its product
news](https://www.snelstart.nl/productnieuws/weer-een-idee-gerealiseerd-bijlagen-makkelijk-downloaden).
The audit file holds your entries.

You can't export your customers to Excel in SnelStart Web. In SnelStart 12,
the program on your computer, you can from the inKaart plan onwards: open
**<span lang="nl">Relaties → Klanten</span>** and choose
**<span lang="nl">Exporteren</span>**. [This is how SnelStart describes it in
its help](https://kennisplein.snelstart.nl/klanten/s/article/klanten-exporteren-naar-excel).

An export of your invoices or quotes isn't in SnelStart Web's help. Nor
whether your invoice lines are in the audit file. That's why the assistant
reads your invoices from the PDFs, with their lines and your customers. Your quotes don't come along.
That's a lot of work, so do it per year if you have many invoices. The trial
run then checks every total. If a PDF is missing, download it separately in
SnelStart Web: choose the invoice and click the download icon. [This is how
SnelStart describes it in its help](https://kennispleinweb.snelstart.nl/nl/een-factuur-maken-in-snelstart-web). If you have no PDF of an
invoice, Huismus makes it itself, with your business details of today. So
keep the PDFs your customers received yourself as well.

## Converting with an AI assistant

1. In Huismus, open **Import**, choose **From another bookkeeping app or
   Excel** and click **Download template**.
2. Open an AI assistant, such as ChatGPT or Claude. This is an ordinary chat
   you add files to, not the connection under
   [AI assistants](ai-assistenten.en.md).
3. Add the template and all your files from SnelStart to the chat. Copy
   the instructions below and paste them in.

You do let that service read your books.

```text
I'm moving from SnelStart to Huismus. Convert my data to the Huismus import template.

What I'm giving you:
- the Huismus import template (a zip);
- my export from SnelStart: per financial year a zip with attachments and an audit file (XML). Maybe an Excel file with my customers too.

Where it goes:
- My customers → customers.csv. If there's no file with customers, take them from my invoices and the audit file.
- Every PDF of an invoice or credit note I sent → a row in invoices.csv and the lines in lines.csv, as they are on the PDF. The PDF itself → the folder for PDFs of invoices or credit notes.
- Take expenses from the entries in the audit file → expenses.csv and expense-lines.csv. Only take entries for purchases and costs as expenses, not sales, bank or payments.
- Receipts and purchase invoices (invoices I received) from the attachments → the receipts folder. An invoice I received is an expense, not an invoice of mine.
- Also use the audit file to check whether an invoice is missing or a total differs.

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
year under **Reports › Year overview** with the one in SnelStart.

## When you cancel

According to SnelStart, your administration stays online for 90 days after
you cancel. If you turn your plan back on in that time, you can carry on
straight away. [This is how SnelStart describes it in its
help](https://kennispleinweb.snelstart.nl/nl/mijn-snelstart-abonnement-heractiveren).
After your subscription's end date, your online administration and online
backups are deleted after some time. SnelStart advises saving your
administration locally first; that only works in SnelStart 12. [This is how
SnelStart describes it in its help](https://kennisplein.snelstart.nl/klanten/s/article/abonnement-opzeggen-met-in-pakket).
In SnelStart Web itself you can't make a backup. [This is how SnelStart
describes it in its help](https://kennispleinweb.snelstart.nl/nl/een-back-up-van-je-administratie-maken).
