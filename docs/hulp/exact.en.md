# Moving from Exact Online

Are your books in Exact Online? Then you get your data out, have an AI
assistant convert it to the Huismus template, and import it. Huismus does a
trial run first and only saves something when you choose to.

## Getting your data out of Exact Online

Exact Online has no export with everything in it. You download a file per
part. Exact calls such a part a topic, such as relations, sales invoices and
transactions.

1. **Relations, sales invoices and transactions:** click the name of your
   administration and choose **<span lang="nl">Import/Export</span>**. Under
   **<span lang="nl">Methode</span>**, choose **CSV/Excel**. Click
   **<span lang="nl">Export</span>** next to the topic, fill in the filters
   and click **<span lang="nl">Exporteren</span>**. Do this for your
   relations, your sales invoices and your transactions. If you have a lot of
   data, you get more files: Exact puts at most 100 invoices or entries in
   one file. [This is how Exact describes it in its
   help](https://support.exactonline.com/community/s/article/All-All-HNO-Task-general-importexport-gen-impexp-expdataincsvexct?language=nl_NL).
2. **Attachments:** click the name of your administration and choose
   **<span lang="nl">Stamgegevens › Gegevensbeheer › Bijlagen downloaden</span>**.
   Click **<span lang="nl">Start</span>**. You get a zip with your
   attachments: PDFs, images and emails. Download it within seven days.
   After a download, you can only make a new zip after 14 days. So do this
   last, when you no longer add anything in Exact. If you don't see
   **<span lang="nl">Bijlagen downloaden</span>**, your user lacks the role
   **<span lang="nl">Administraties aanmaken/verwijderen</span>**. [This is how Exact describes it in its
   help](https://support.exactonline.com/community/s/article/All-All-HNO-Task-general-backup-genbackup-downattacht?language=nl_NL).

How to export quotes isn't in Exact's help. Nor how to export only your
purchase invoices. That's why the assistant takes your expenses from the
transactions.

Whether the invoice lines are in the sales invoice export, and which PDFs are
in the zip with attachments, isn't in it either. If the lines aren't in it,
the assistant reads them from the PDFs. If you have no PDF of an invoice,
Huismus makes it itself, with your business details of today. So keep the
PDFs your customers received yourself as well.

## Converting with an AI assistant

1. In Huismus, open **Import**, choose **From another bookkeeping app or
   Excel** and click **Download template**.
2. Open an AI assistant, such as ChatGPT or Claude. This is an ordinary chat
   you add files to, not the connection under
   [AI assistants](ai-assistenten.en.md).
3. Add the template and all your files from Exact Online to the chat. Copy
   the instructions below and paste them in.

You do let that service read your books.

```text
I'm moving from Exact Online to Huismus. Convert my data to the Huismus import template.

What I'm giving you:
- the Huismus import template (a zip);
- my export from Exact Online: relations, sales invoices and transactions as CSV or Excel (sometimes split over several files), and a zip with attachments.

Where it goes:
- Relations that are customers → customers.csv, their contact persons → contact-persons.csv.
- Sales invoices → invoices.csv, their lines → lines.csv. If there are credit notes among them, those too. If the lines aren't in the export, read them from the PDF, if it's in the attachments.
- Take expenses from the transactions → expenses.csv and expense-lines.csv. Only take entries for purchases and costs as expenses, not sales, bank or payments.
- If there are receipts or purchase invoices in the attachments → the receipts folder.
- Also use the transactions to check whether an invoice is missing or a total differs.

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
year under **Reports › Year overview** with the one in Exact Online.

## When you cancel

According to Exact, after cancelling you can still use your books in Exact
until the end date of your subscription. Up to three months after the day you
cancel, you can turn the subscription back on. After that, your data is
deleted. Exact advises making a backup and an audit file first; the backup
only works in Exact Online itself. [This is how Exact describes it in its
help](https://support.exactonline.com/community/s/article/All-All-HNO-Task-general-genmysubs-cnlsubst?language=nl_NL).
