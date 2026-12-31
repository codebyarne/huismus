# Import bank statement

Download the statement of your bank account and import it into Huismus.
Huismus links money coming in to your invoices and money going out to your
expenses. What's certain, it records by itself. Your bank details stay on your own computer: Huismus doesn't
connect to your bank.

## How to import a statement

1. Download a statement from your bank as **CAMT.053** or **MT940**. With a
   personal ING account, download the **<span lang="nl">kommagescheiden CSV</span>**. Below is
   where each bank keeps it.
2. In Huismus, go to **Bank**.
3. Drag the file into the box, or click **Choose file**. A zip with more
   statements works too.
4. Click **Import**.

At your bank, choose the period since last time. If it overlaps with a
statement you already imported, that's fine: importing the same statement
again changes nothing.

## What Huismus does

Huismus lays every incoming payment next to your invoices that are still
open, and every payment going out next to your expenses that don't have a
bank line yet.

At the top you see what was in the statement: how many payments, how many of
them belong to your administration, what came in and what went out. Below
that are three sections, each of which you can fold open and shut. Money in
and money out are mixed, by date, as on your statement.

A line that waits for you has one button: **Process**. Click it to see what
you can do: choose an invoice or expense, **Private**, **VAT**, **Loan** or **Skip**. When
Huismus proposes something, click **Confirm**. The rest is then under
**More**.

- **To do.** Does an invoice fit, but not for certain? For example the number
  is right but the amount isn't, or the amount and the name are right but
  there is no number. Then Huismus proposes that invoice. Click **Confirm**,
  or choose another invoice under **More**. Do several invoices fit? Then
  click **Process**, pick one yourself and click **Record**. Or click
  **Skip**.
- **Recorded.** Is the invoice number in the description and the amount
  exactly what is open? Then Huismus records the payment itself. Had you
  recorded the payment yourself already, it says "was already booked" and
  Huismus doesn't record it again.
- **Not recognized.** Does no invoice or expense fit at all? This section
  stays shut: you don't need to do anything with it. Want to do something
  with it after all? Open it and click **Process** on that line. Money for
  yourself, or from yourself? Click **Private** (see below). A customer's
  payment? Choose the invoice. Paid for something for your business, but
  the expense isn't in Huismus yet? Click **Create expense** (see below). **All**, **In** and **Out** show one
  side.

**Private.** Taking money from the business account for yourself, or putting
your own money into the business? Click **Private** on that line. Huismus
books money out as a private withdrawal and money in as a private deposit. It
doesn't count as revenue or costs. Your accountant sees it in the audit file.
Made a mistake? Click **Undo** under **Recorded**. Skipped such a line before?
**Skipped** has **Private** too.

**VAT.** Did you pay VAT to the Belastingdienst, or get VAT back? Click **VAT**
on that line. Huismus then counts the amount in **VAT payable** on your
[balance sheet](boekhouder.en.md#the-balance-sheet-and-the-annual-accounts).
Is it less than € 6 away from what Huismus counted for that period? Then
Huismus books the difference as **VAT rounding**. You see the button when you
charge VAT, or did before, and not for a private account.

Does a payment to the Belastingdienst match a VAT return? Then the line is under
**To do**, with that return next to it. Click **Confirm** if it's right.

**Loan.** Did you borrow money for your business, or are you paying it back? Click
**Loan** on that line. For a repayment, enter which part is interest. See
[Loans](boekhouder.en.md#loans).

Huismus doesn't book money between two accounts of your business yet, like to
a business savings account. Skip that line.

**Private account.** Besides your business account, do you have an account of
your own that a customer sometimes pays into, or that you pay for something
for your business from? Read in that statement
too, click **Private account?** at that account's balance and tick that it's
your own account, not your business's. From then on
Huismus only shows what fits an open invoice or expense from that account, and
you confirm it as usual. The invoice then shows the payment as received
privately, the expense as paid privately. Huismus leaves the other lines out of
your records and out of your business's balance. Untick it later and all lines
are back on Bank. The account on your invoices can be a private account too: then
Huismus books customers' payments into it as received privately. No business
account at all? Then [set that once](uitgaven.en.md).

What is under **To do** stays on the page, also when you come back later.
On the overview it's at the top of **To do**.

## Money going out and your expenses

For a payment going out, Huismus looks at your expenses without a bank line
that have exactly the same amount (with VAT, to the cent). Only expenses from
45 days before to 7 days after the date on your statement count.

- **Recorded.** Is there exactly one such expense, does the supplier's name
  fit, and are the dates at most 7 days apart? Then Huismus links the payment
  to that expense itself.
- **To do, with a proposal.** Does the name fit, but did you pay the bill
  later? Or are the amount and the date right, but the bank gives another
  name, as with a card payment? Then Huismus proposes that expense. Click
  **Confirm**, or choose another expense under **More**.
- **To do, pick one yourself.** Is there an expense with the same amount, but
  nothing else fits? Then it's at the top of the list. Is it that one? Click
  **Record**. That way you don't make a second expense for the same receipt.

The amount alone is never enough for Huismus. And Huismus never makes an
expense by itself.

### Making an expense from a payment

Click **Create expense**. You get a new expense with the date, the name, the
description and the amount from your bank. Add the category, and without the
small business scheme (KOR) the VAT and the rate: your bank doesn't know those. Add the receipt, now
or later. Click **Save**: you're back on **Bank** and the payment is under
**Recorded**.

The expense's page then says "Paid on …", with the name from your statement.

If money going out isn't an expense and it's money for yourself, click
**Private**. Otherwise leave it under **Not recognized**, or click **Skip**.

## One transfer for several invoices

Does a customer pay two or more invoices at once? If the description names
those invoices and the amount is exactly what is open on them together,
Huismus records it itself: each invoice gets its own payment.

If the amount doesn't match, or the customer didn't name the numbers, you pick
them. Click **Process** at the line, then **Several invoices at once**. Tick the
invoices and click **Record on these invoices**. Each invoice first gets what is
open on it, oldest first. If the amount is too small, the rest stays open on the
last one. If it is too large, the extra goes to the newest.

**Undo** removes the payments from every invoice of that transfer, also when you
do it on one invoice's page. There you see which invoices the payment came in
with.

## Your balance

Every statement says what was in your account at the start and at the end.
Huismus takes that over. At the top of **Bank** you see the latest balance:
**Balance on** with the date of the statement. Do you have more accounts?
Then each account gets a tile of its own. You don't fill in anything.

Does a statement start with another balance than the one before ended with?
Then a statement is missing. Huismus says between which days. Import that
statement too, and the warning goes away.

The balance is always the amount your bank put on the statement. Huismus does
check whether the lines of each statement add up to that balance. If they
don't, it says at which statement it starts, with a link to it. Usually there's
a payment in another currency or a reversal in it: Huismus doesn't read those
as a line. Is a statement missing? Then Huismus only says that.

## Undoing

Is a payment wrong after all? Click **Undo**, on the statement page or on the
invoice itself. The payment goes away and the line is back under **To do**. Huismus never undoes a payment you recorded yourself.

For money going out it works too, on **Bank** or on the expense's page. Only
the link goes: the expense stays. If you delete an expense that has a bank
line, that line is back on **Bank**.

A line you skipped is under **Skipped**. **Restore** puts it back on the
page.

**Cash.** Cash isn't on your statement. Did a customer pay in cash and did you
keep the money yourself? Choose **Received privately** under **Record
payment**. Paid for something for your business in cash? Add an expense with
the receipt and tick **Paid privately**. Took cash from the business account,
or paid cash into it? Click **Private** on that line.

Did you import a statement before Huismus knew about money going out? Import
the same file again. Huismus only adds the payments going out.

Huismus keeps every statement you import. It goes into your backups.

## Where to find the statement

This is what the banks call it themselves (checked on 20 November 2026; the
menus are in Dutch). Choose **CAMT.053** if your bank has it, otherwise
**MT940**.

- **ING:** with a business account, in <span lang="nl">Mijn ING Zakelijk</span>: choose CAMT.053.
  A personal account has no CAMT.053: choose the <span lang="nl">kommagescheiden CSV</span> in
  <span lang="nl">Mijn ING</span> instead. Don't open the file in Excel first; read it in as you
  downloaded it.
- **Rabobank:** **<span lang="nl">Transacties downloaden</span>** › your account › choose the
  format CAMT.053 and the period › **<span lang="nl">Downloaden</span>**. "<span lang="nl">Vanaf de laatste
  download</span>" works too.
- **ABN AMRO:** **<span lang="nl">Zelf regelen</span>** › **<span lang="nl">Bij- en afschrijvingen
  downloaden</span>** › account › period › CAMT.053. In the app: <span lang="nl">Profiel › Rekeningen en
  betalen › Afschriften en jaaroverzicht</span>.
- **bunq:** Profile › Accounting › **Export Statement**, and choose MT940. bunq
  has no CAMT.053.
- **Knab, Triodos:** download the transactions as CAMT.053.
- **SNS, ASN, RegioBank:** **<span lang="nl">transacties downloaden</span>** (RegioBank: **<span lang="nl">Bij- en
  afschrijvingen downloaden</span>**) › CAMT.053 › **<span lang="nl">Downloaden</span>**. You get a zip;
  no need to unpack it.
- **Revolut Business:** Statements › Account statement › choose your euro
  account, the period and XML (CAMT.053) › **Generate**.

Huismus only reads amounts in euros. Does your bank give no CAMT.053 or MT940
for a personal account, and it isn't ING? Then record payments from customers
on the invoice yourself.
