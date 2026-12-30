# Expenses

Keep track of your costs, with the receipt attached. The year overview then
shows your revenue, your costs and what's left.

## Adding an expense

Under **Expenses**, click **New expense**, or **Expense** on the overview.
Fill in the date, the supplier and a description, and for each line the
amount and a category.

Fill in the gross amount: what you actually paid, including any VAT. If you
use the small business scheme (KOR), the VAT is optional. If you want to see
it, fill it in as well.
It's for information only and isn't counted anywhere.

Don't use the KOR? Then fill in the VAT on every line as on the receipt, and
choose the VAT rate: 21%, 9%, 0% or no VAT, or reverse charge (Netherlands,
another EU country or outside the EU). No VAT on the receipt? Fill in 0 and
choose 0% or no VAT. Huismus doesn't compute the VAT: it keeps what you fill
in.

Did you pay for things from different categories at once, like a laptop and a
bag? Use **Add line** and give each line its own category.

**Paid privately.** Paid for something for your business with your own money,
not from the business account? Tick **Paid privately**, also when you paid in
cash. The expense counts in
your costs as usual. Huismus won't look for it in your bank statement and
books it as a private deposit. Your accountant sees it in the audit file.

**No business account?** Turn on **Only a private account, no business
account** under **Settings → Business**. The tick box goes away and Huismus
books every new expense and payment as private. Is an older expense not right
yet? Open it and tick **Paid privately**.

## Still to pay

Got a bill you'll pay later? Under **Payment**, choose **Still to pay** and
fill in the **Due date**, if the bill has one. Huismus shows it under **To do**
when it's almost due, and the expenses list shows it as **Open**, or as
**Overdue** after the due date. Choose **Still to pay** on the expenses list to
see only those, from every year.

Paid it? If Huismus reads your bank statement, it finds the payment itself.
Otherwise click **Mark as paid** on the expense and fill in the date. Paid with
your own money? Tick **Paid privately**. Got it wrong? **Undo** opens it again.

Paying in parts? Under **Mark as paid**, fill in the **Amount** you pay now. The
rest stays open, and the expense shows **Partly paid**. Each payment is on the
expense, with **Undo**. A bank payment lower than what's still to pay is booked
as a part payment too.

The costs count on the date of the expense, even if you pay later. Until you
pay, your books show the amount under creditors: what you still owe.

### Reverse charge

If a receipt or e-invoice says the VAT is reverse charged, your supplier
didn't charge VAT. You declare that VAT yourself in your VAT return,
under 2a, 4a or 4b. Under conditions you may deduct it again under 5b. Choose
**reverse charge** for the line (Netherlands, other EU country or outside the
EU) and fill in the VAT you declare yourself under **VAT**. Huismus then puts
that line in your VAT return. What applies to your case is in the
Belastingdienst's [explanation of the VAT return
2026](https://download.belastingdienst.nl/belastingdienst/docs/toelichting_bij_btw_aangifte_ob0731t63fd.pdf)
(English from page 36).

## Receipts

Drop a receipt on the expense, or choose a file: a photo (JPG, PNG or HEIC),
a PDF or an e-invoice (xml). Huismus keeps a HEIC photo as a JPG, and a big photo smaller: at most
2000 pixels on the long side, which still reads well. For a new expense you can do this at the top of the form, before you click
**Save**. An expense can have more than one receipt: add the others after
saving.

On your phone a new expense starts with a choice: take a photo, choose a
photo or file, or go without a receipt. See [On your
phone](telefoon.en.md).

Receipts from the road can also go in a folder that Huismus picks up
itself. See [Receipts on the road](bonnetjes.en.md).

## An e-invoice

More and more suppliers send their invoice as an e-invoice too: an xml file
(UBL). It already holds the supplier, the date, the amounts and the VAT per
rate. Choose such a file under **New expense** in the field **Receipt**, or
put it in your receipts folder. Huismus then fills in the expense itself,
without an AI service:

- the date and the supplier of the invoice;
- as description "Invoice" with the supplier's number;
- one line per VAT rate, with the amount including VAT and the VAT, to the
  cent as on the invoice.

The expense then waits under **Process** for you to check. Choose a category
and click **Looks right**.

If the e-invoice holds a pdf, that is the receipt. If not, Huismus makes a pdf
to view the invoice. The xml file always stays with the expense: it is the
original.

If the VAT is reverse charged, the e-invoice shows no VAT. Huismus fills in
the rate; you fill in the VAT you declare yourself.

If Huismus can't fill in the file, for example a credit note or an invoice in
dollars, it goes to **Receipts without an expense**. You make the expense
there yourself.

## Categories

Missing a category while you fill in an expense? Type its name in the
**Category** field. Huismus makes it when you save the expense. A
new line starts with the category of the line above it.

Under **Categories** in the menu, below Expenses, you add, rename and order your
categories. On your phone it is at the top of Expenses. Drag a category by its grip to another place, or use the up and
down arrows. Huismus saves the order right away. They're in this order in
drop-down lists too. Click a category to see its expenses, of every year.

Under **Edit** you also choose the **Type of cost**. Huismus suggests one from
the name, such as Telefoonkosten for "Phone". Your accountant sees that code
(from the Dutch reference chart of accounts, RGS) in the
[audit file](exporteren.en.md#the-audit-file). If you choose nothing, the
suggestion changes with the name.

## Projects

A category says what kind of cost something is. A **project** says what an
expense, invoice or quote belongs to: a job, a client or a part of your
business. That way you see what a job brought in and cost you, without
categories like "Travel project A" and "Travel project B". Accountants also
call these cost centres.

- You add projects under **Projects** in the menu, below Expenses. On your
  phone it is at the top of Expenses. There you also rename and order them, like categories.
- Once you have a project, every expense line has a **Project** field, and so
  does every line of an invoice, quote or credit note. You don't have to choose
  one.
- Give a product a project, and a line made from that product gets it by
  itself.
- In the Expenses list you filter on a project. You then only see the amounts
  of the lines with that project.
- The year overview has the block **By project**: your revenue, costs and
  profit per project, with the rest under **No project**. Click the costs of a
  project to see those expenses.
- When a project is done, you **archive** it. You can't choose it for a new
  line any more, but the expenses keep it and it stays in the year overview.
  You can only delete a project that no expense, invoice or quote has.

## Investments

Something you use for a few years, like a laptop, isn't deducted all at
once. You spread the cost over the years
([What is depreciation?](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/inkomstenbelasting_voor_ondernemers/afschrijving/wat_is_afschrijven), in Dutch).

1. Open **Expenses → Investments**. Under
   **Possible investments** are your expenses of € 450 or more that aren't an
   investment yet. Click **Make it an investment**. The expense itself has the
   same link under its lines. Huismus
   saves what you changed first.
2. Do other lines of the expense belong with it, like a computer and its
   screen? Tick them at **Belongs with it**.
3. Choose the type, the month you put it into use, how many years you think
   you'll use it and what it's still worth at the end.

The purchase cost comes from the lines: without VAT if you deduct the VAT,
with VAT if you don't, as with the KOR
([Calculating depreciation](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/inkomstenbelasting_voor_ondernemers/afschrijving/hoe_berekent_u_het_bedrag_van_de_afschrijving), in Dutch).
Per year you can write off at most 20% of the purchase cost, 10% for
goodwill. Under € 450 you can deduct the amount all at once
([Investing in business assets](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/zakelijk/winst/inkomstenbelasting/inkomstenbelasting_voor_ondernemers/investeren_in_bedrijfsmiddelen), in Dutch).

Huismus spreads the amount evenly over the months, starting the month you put
it into use. The part for a year is in the **Profit and loss statement**
under **Depreciation**. Per investment you see it under **Expenses →
Investments**, with the book value at the start and end of the year. You
delete an expense or line with an investment only after **Not an
investment**.

## Searching and the year overview

At the top of the list you search by supplier or description, and filter by
year and category. Click **Date**, **Supplier** or **Amount** above the list to
sort by it; click again to turn the order round. On a phone, use **Sort**.

**Reports → Year overview** shows your revenue, your costs and the difference
for each year, also per quarter. If you don't use the KOR, those are your
costs excluding VAT, with the input VAT apart (see [KOR and VAT](kor-en-btw.en.md)).
You can download a CSV there too, or an export with everything in it. See [Exporting](exporteren.en.md).
