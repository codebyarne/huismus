# Invoices

You make an invoice as a draft first. Only when you issue it does it get a
number and become fixed. After that you keep track of what's been paid, and
you correct with a credit note.

## Making an invoice

Click **New invoice**. Choose a customer, or add one right there with
**+ New customer**. Then fill in the lines: a description, the quantity, the
unit and the price. Huismus works out the total as you type.

Want a line somewhere else? Drag it by the grip on the left to another place,
or use the up and down arrows next to the bin. That's the order on the PDF.
**Save draft** keeps the new order, like everything else. It works the same
in a quote.

**Save draft** keeps it so you can carry on later. You can change a draft as
often as you like, or delete it. **Preview PDF** shows what the invoice will
look like.

If you leave the due date empty, Huismus uses the customer's payment term, or
otherwise the one from your settings.

### Your customer's date of birth

Does your customer need their date of birth on the invoice? Fill in **Date of
birth** under **Customers**. It's then next to the reference on every new invoice and
credit note for this customer, and on the preview of a draft. It isn't on a quote. An invoice
you already issued doesn't change.

### Your own letterhead

Do you want your invoices, credit notes and quotes on your own letterhead? Choose the PDF
under **Settings → Branding**, at **Letterhead**. Next to it is a sample invoice, on your
phone above it: you see at once whether it looks right, also with your logo and footer.
**Larger** shows the second page too. Happy with it? Then save. Huismus puts your letterhead
behind every new document as a background.

- **The PDF:** A4 portrait, with one or two pages, 5 MB at most. Under 1 MB is best, as
  it is in every PDF you email. With two pages, the first goes behind page 1 and the
  second behind the pages after it.
- **Leave off what Huismus adds itself:** your logo and your business details.
- **Free space:** 14 mm at the top, 13 mm left and right and about 15 mm at the bottom.
  At the bottom are the payment text, your footer and, with the KOR, the KOR text. A long
  footer takes more room: you see it in the preview.
- **Choose light colours:** the text and QR code Huismus adds are black.

What you already issued or sent doesn't change: it keeps the letterhead it had, or stays
without. If the letterhead of an old document is no longer in Huismus, the page of that
document says so. Choose exactly the same PDF again and it's back.

### A project per line

If you have [projects](uitgaven.en.md#projects), every line has a **Project**
field below it. Choose what the work belongs to, or leave **No project**. The
year overview then shows your revenue, costs and profit per project. The
project isn't on the PDF.

Choose the project before you issue the invoice. After that an invoice no
longer changes, its project neither.

### Prices including VAT

Do you give your customer a price with VAT in it? Then turn on **Prices
include VAT** above the lines. The total is then exactly what you enter, and
Huismus works out the VAT per rate inside it. The PDF then shows the prices
with VAT, and below them the amount without VAT, the VAT and the total.

Want this for every new invoice and quote? Turn on **Prices include VAT by
default** under **Settings → VAT**. You can still change it per invoice. You
only see this choice if you charge VAT.

## Products

Do you use the same line often, like an hour of advice or a workshop? Save it
as a product, under **Products** in the menu. On your phone that is under
**More**. You fill in a
description, unit, price and VAT rate. The price is without VAT. If **Prices include VAT** is
on in your invoice, the line gets the price with VAT.

In an invoice or quote you then pick a product under **Add product**, and the
line is there, with quantity 1. After that it's an ordinary line: you change
it like any other. If you later change or delete a product, your invoices and
quotes stay as they are.

If you have projects, you also choose a **project** for a product. A line made
from that product then gets that project, as long as it isn't archived. You can
still change it in the line.

Under the small business scheme (KOR), or without VAT, Huismus doesn't ask
for a VAT rate for a product.

### A product that is exempt from VAT

1. Open **Settings → VAT** and choose **Partly, I also do VAT-exempt work**. Fill
   in the **Text for exempt work** and click **Save**.
2. Open **Products** and choose your product, or **New product**.
3. Set **VAT** to **exempt** and save it.

Don't see **exempt**? Then **Settings → VAT** is still at **Yes**. If all your
work is exempt, choose **No, for another reason** there. You then don't have to
fill in anything for any product. Which work is exempt is in
[No VAT for another reason](kor-en-btw.en.md#no-vat-for-another-reason).

## Issuing

Ready? Click **Issue…**. You first see a summary: the customer, the amount and
the number the invoice will get. With **Issue for good**:

- the invoice gets the next number, with no gaps in the series;
- Huismus records your business details and the customer's as they are now.
  If you change an address later, the invoice stays as you sent it;
- the invoice is fixed. You correct it with a credit note. Only your last
  invoice can still be [deleted](#deleting-your-last-invoice).

Then download the PDF with **PDF**, or mail it with **Mail**. See
[Mail](mailen.en.md).

## Deleting your last invoice

Issued by accident, or just a test? You can delete your last invoice again,
without a credit note. Open the invoice and click **Delete…**. Its number is
free again for your next invoice, so your numbers have no gap.

The button is only there on the invoice with the last number, and only while:

- you haven't issued an invoice in a new year yet, if your numbers start again
  every year;
- you haven't mailed it from Huismus, not even when that failed;
- there is no payment on it;
- it has no credit note, not even a draft.

An imported invoice always stays, and so does an invoice whose number has
another format than the one you use now. You delete on your main device, and
only invoices you issued there.

Did you send the PDF to your customer yourself, or just mail it from another
device? Huismus doesn't know that.
Make a credit note then, or two invoices will have the same number.

## E-invoice

With every issued invoice and credit note, Huismus also makes an e-invoice: a
file your customer's bookkeeping software reads by itself. Your customer
doesn't have to type over the amounts. The file is named after the number,
like `2026-0012.xml`, and the PDF is inside.

- **Mailing:** the e-invoice goes along as a second attachment. Don't want
  that? Untick **Also send the e-invoice**. A reminder never has it.
- **Downloading:** on the invoice's page, under **Documents**, below the PDF.

The e-invoice follows the Dutch standard SI-UBL 2.0. Huismus makes it on your
own computer, and sends it nowhere but in your mail.

Sometimes Huismus can't make an e-invoice, because the standard asks for
something that was missing when you issued the invoice. Your VAT number, for
example, or the address of a customer in the Netherlands. **Documents** then
says why, and your mail goes with only the PDF. Fill it in, and your next
invoices get one. An issued invoice doesn't change.

## Carrying on from another bookkeeping app

Coming from another bookkeeping app? Then you want your numbers to carry on.
Go to **Settings → Invoices and numbering** and under **Sequence number of
your next invoice** enter the number that follows your last invoice. If your
last invoice was 2026-0042, enter 43. Quotes work the same way.

You can do this until your first invoice in Huismus. After that the number
counts up by itself, so your series has no gap.

## Numbers with a letter in front

If you use Huismus on more than one device, each device gives out its own
numbers, without gaps. Your main device numbers as always. Another device
puts its letter in front, with the same format: the iPad gives B-2026-0003,
a quote B-OFF-2026-001. So no number ever goes on two invoices, not even
when a device is offline for a while.

On **Invoices** and **Quotes**, **Series** shows the numbers of one device.
**Settings → Invoices and numbering** shows each device's letter and its
last numbers. A letter is never given out again, not even when you unlink a
device. So a number format can't start with a device's letter and a dash.

## Paying with a QR code

If your IBAN is in **Settings → Business**, Huismus puts a QR code on every
new invoice. When your customer scans it with a banking app, the amount,
your IBAN and the invoice number are filled in. Not every banking app can
scan the code. That's why your IBAN is on the invoice as text too. If you
have a payment link, the code for that link takes its place.

Is your account in another name than your business? Fill in the **Name on the
account** under **Settings → Business**. It is then in the code, and the name to
pay to on your new invoices. An invoice you already issued doesn't change.

## A payment link on the invoice

Do you have a payment link from your bank or a payment app? Enter it under
**Settings → Invoices and numbering**, at **Payment link**. Huismus puts it
on every new invoice: as a link and as a QR code under the totals, instead
of the QR code with your IBAN, and in the mail. Your customer scans the code or clicks the link and pays.

A different link for one invoice, a payment request for example? Paste it in
the invoice at **Payment link**. That one goes first. If you make a payment
request with an amount, put the invoice's total in it.

A payment link starts with `https://`. An invoice you already issued keeps
its link, or gets none, also when you change the link later. A credit note
or quote never has a payment link.

Huismus makes no connection with your bank or payment app and doesn't see
whether anyone paid. You mark it paid as always: by hand, or from your bank
statement.

## Payments

The invoice shows its payment status: unpaid, partly paid, paid or overdue.
When a payment comes in, click **Record payment**. The amount is already
filled in with what's still open. A partial payment works too.

Did your customer pay into your own account, or hand the money to you?
Choose **Received privately** under **Record payment**, also when you got it in
cash and kept it. Huismus books it as a
private withdrawal. No business account? Then
[Huismus does that by itself](uitgaven.en.md).

Many payments at once? Import your bank statement and Huismus records them
itself. See [Import bank statement](bankafschrift.en.md).

The overview shows how much is open in total and which invoices are late.

## Sending a reminder

When an invoice is late, the invoice shows by how many days, and **Send
reminder** is at the top. You get a mail with the invoice attached and a
text that says what's still open. Change what you like and click **Send**.
After that, the invoice shows when you sent the last reminder. Huismus never
sends a reminder by itself. You set the text under [Mail](mailen.en.md).

## Correcting something

You don't change an issued invoice anymore. If something's wrong, make a
credit note with **Create credit note…**. That's an invoice with negative
amounts that undoes the old one, in full or in part. Huismus starts with the
same lines as the invoice, with their projects too, or with an empty credit
note if you're crediting only part of it. Then make a new invoice if you need one.

Did you just make a mistake and haven't sent the invoice yet? **Edit anyway…**
turns it back into a draft, with the same number. Huismus asks you to confirm
first. **Cancel** in the draft takes you back to the invoice as it was.

## Copying

Sending the same invoice once more? Open the last one and click **Copy**. You
get a new draft with the same customer and lines. A line keeps its project,
unless that project is archived.

## Recurring

Do you send the same invoice every month, quarter or year? Open an issued
invoice and click **Make recurring…**. Choose how often, and on which day the
next one should be ready.

On that day a draft is ready for you, with the same customer and lines. It
appears when you open Huismus on or after that day, and you see it under **To
do** on the Overview. Huismus never issues it by itself: you check it and click
**Issue…**. Only then does it get a number and that day's date. If Huismus was
closed for a while, there is a draft for every time you missed.

Each new draft is a copy of the previous invoice in the series. Raise the
price in a draft, and the next one has it too. The project of a line comes
along the same way, as long as you don't archive it.

Under **Invoices** › **Recurring** you see everything that comes back. There
you change how often and the next date, or click **Stop…**. What is already
there stays.

## Searching and sorting

At the top of the list you search by number or customer and pick a year. The
list starts with what is overdue and ends with what is paid. Click a column,
such as **Customer** or **Amount**, to sort by it; click again to turn the
order round, and a third time for the usual order. The usual order is the one
by **Status**; click it to turn the list round. On a phone, use **Sort**.
Quotes and Customers work the same way.
