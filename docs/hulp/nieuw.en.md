# What's new

A new version of Huismus comes out about every two weeks. Here you read, per
version, what you can do with it now. The newest is at the top.

After a new version, a notice on the overview points you here.

## 0.2.2, 30 December 2026

- **Your own letterhead.** Choose your letterhead as a PDF under **Settings →
  Branding**. Huismus puts it under every new invoice, credit note and
  quote. Next to it you see an example invoice right away, with your logo too.
  See [Invoices](facturen.en.md#your-own-letterhead).
- **Accepting a quote by mail.** The mail with your quote now has a link
  **Accept quote**. Your customer clicks it and sends the mail that is ready for them.
  See [Quotes](offertes.en.md#letting-your-customer-accept-by-mail).
- **Your terms and conditions with a quote.** Choose the PDF under **Settings →
  Mail**. It goes along as an attachment with every quote you mail. See
  [Mail](mailen.en.md#sending-your-terms-and-conditions).
- **Projects.** Put a project on a line of an expense, invoice or quote. In the
  year overview you see your revenue, costs and profit per project. A product
  can have a fixed project. See [Expenses](uitgaven.en.md#projects).
- **Expenses you still have to pay.** Mark an expense as still to pay. Huismus
  puts it under **To do** when it is almost due. Paying in parts works too. See
  [Expenses](uitgaven.en.md#still-to-pay).
- **Investments and depreciation.** Turn an expense, such as a laptop, into an
  investment. Huismus spreads the costs over the years. See
  [Expenses](uitgaven.en.md#investments).
- **Work with and without VAT.** Do you do both? Under **Settings → VAT**,
  choose **Partly, I also do VAT-exempt work**. For each line you then choose a
  rate or **exempt**. See
  [KOR and VAT](kor-en-btw.en.md#work-with-and-without-vat).
- **Deleting your last invoice.** Issued by accident? As long as it isn't
  mailed or paid, you can delete your last invoice. Its number is free again.
  See [Invoices](facturen.en.md#deleting-your-last-invoice).
- **Your customer's date of birth.** Fill it in with the customer, and it is on
  every new invoice and credit note. See
  [Invoices](facturen.en.md#your-customers-date-of-birth).
- **A shorter customer form.** What you rarely need is under **More details**.
  The next customer number is already filled in.
- **"Exempt" and "reversed" on your invoice.** Those words could stick out of
  the table on the PDF. Now they fit in the **VAT** column.
- **A long footer text fits on your invoice.** A footer text of more than a few
  lines ran off the bottom of the PDF. Now Huismus makes room for it.
- **A replaced logo stays.** When you chose another logo and saved, it
  disappeared. That is fixed.

## 0.2.1, 17 December 2026

- **Huismus on a second device.** Put your administration on a second
  computer too, or on Huismus in Docker. One device is your main device.
  Another you link as a viewer: it sees the latest state, through an
  encrypted copy in your own Dropbox, WebDAV or folder. On the go you add
  expenses, customers, hours and trips on a viewer, and make quotes and
  invoices, also without internet. Your main device takes them in. Start at
  **Settings → Devices**. See [Devices](apparaten.en.md).
- **Numbers per device.** Each device gives out its own numbers, without
  gaps. A viewer puts its letter in front, such as B-2026-0003. On
  **Invoices** and **Quotes**, **Series** shows the numbers of one device.
  See [Invoices](facturen.en.md#numbers-with-a-letter-in-front).
- **Private on Bank.** Taking money from the business account for yourself,
  or putting your own money in? Click **Process** on that line, then
  **Private**. It doesn't count as revenue or costs. Your accountant sees it
  in the audit file. See
  [Import bank statement](bankafschrift.en.md#what-huismus-does).
- **Paid privately and received privately.** Paid for something for your
  business with your own money, or in cash? Tick **Paid privately** on the
  expense. Did a customer pay into your own account, or in cash? Choose
  **Received privately** under **Record payment**. See
  [Expenses](uitgaven.en.md#adding-an-expense) and
  [Invoices](facturen.en.md#payments).
- **A private account.** Does a customer sometimes pay into your own
  account? Read in that statement too, click **Private account?** at its
  balance and tick it. From that account Huismus only shows what fits an
  open invoice or expense. The rest stays out of your records. See
  [Import bank statement](bankafschrift.en.md#what-huismus-does).
- **One transfer for several invoices.** When a customer pays several
  invoices at once, each invoice gets its own payment. If the customer
  didn't name the numbers, click **Process** on the line and then **Several
  invoices at once**. See
  [Import bank statement](bankafschrift.en.md#one-transfer-for-several-invoices).
- **A personal ING account.** Huismus now also reads the CSV of a personal
  ING account. See
  [Import bank statement](bankafschrift.en.md#where-to-find-the-statement).
- **Your supplier's e-invoice.** Choose the xml file under **New expense**,
  or put it in your receipts folder. Huismus fills in the expense itself, to
  the cent and without an AI service. You choose the category and click
  **Looks right**. See [Expenses](uitgaven.en.md#an-e-invoice).
- **A follow-up reminder.** After the first reminder, the mail form starts
  with the **Follow-up reminder** text. The invoice shows how many reminders
  went out. When the last one is 14 days ago, Huismus asks under **To do**
  whether it's time for another. You send it yourself. See
  [Mail](mailen.en.md#sending-a-reminder).
- **Lines and categories in order.** Drag a line of an invoice or quote by
  its grip to another place, or use the arrows. **Categories** works the
  same way. See [Invoices](facturen.en.md#making-an-invoice).

## 0.2.0, 30 November 2026

- **Track your hours.** Keep track of how many hours you work for a client,
  and at what rate. At the end of the month click **Create invoice…**: your
  hours are then on a draft invoice. Switch Hours on at **Settings › Menu**.
  See [Hours](uren.en.md).
- **Mileage.** Keep track of your business trips: from where to where, why
  and how many kilometres. The year overview shows the total and what you may
  deduct per kilometre. Switch Mileage on at **Settings › Menu**. See
  [Mileage](kilometers.en.md).
- **Products.** Do you often use the same line, such as an hour of advice?
  Save it as a product and pick it in an invoice or quote under **Add
  product**. See [Invoices](facturen.en.md#products).
- **Prices including VAT.** Do you quote your client a price with VAT in it?
  Turn on **Prices include VAT**: the total is then exactly what you enter.
  See [Invoices](facturen.en.md#prices-including-vat).
- **Your client pays with a QR code.** With your IBAN in your settings, every
  new invoice gets a QR code. When your client scans it with their banking
  app, the amount, IBAN and invoice number are filled in. Have a payment link
  from your bank or payment app? Enter it under **Settings → Invoices and
  numbering**: it goes on the invoice and in the email. See
  [Invoices](facturen.en.md#a-payment-link-on-the-invoice).
- **E-invoice.** With every invoice and credit note, Huismus also makes an
  e-invoice that your client's bookkeeping software reads by itself. It goes
  along as a second attachment in your email. See
  [Invoices](facturen.en.md#e-invoice).
- **Recording your VAT return.** Filed your return? Click **I've filed this
  return**. Change something in that period afterwards, and Huismus tells you
  before you save, and shows you the difference. See
  [Small business scheme (KOR) and VAT](kor-en-btw.en.md#return-filed).
- **ICP declaration.** Do you invoice services to businesses in another EU
  country? Under **Reports** there is now **ICP declaration**: the total per
  VAT number, ready to copy. See [VAT](kor-en-btw.en.md#icp-declaration).
- **Profit and loss statement.** Under **Reports → Profit and loss** you see
  your revenue, your costs per category and your profit per year, as a PDF or
  CSV for your accountant. See [For your accountant](boekhouder.en.md).
- **Type of cost for a category.** When you **Edit** a category, you choose
  its type of cost. Huismus suggests one. Your accountant sees it in the audit
  file. See [Expenses](uitgaven.en.md#categories).
- **Your balance on Bank.** At the top of **Bank** you see the balance of
  your latest statement, per account. If a statement is missing, Huismus
  tells you between which days. See
  [Import bank statement](bankafschrift.en.md#your-balance).
- **Switching from Exact Online, SnelStart and MoneyMonk.** There is a guide
  for each. See [Moving to Huismus](overstappen.en.md).

## 0.1.8, 25 November 2026

- **Recurring invoices.** Do you send the same invoice every month, quarter
  or year? Open an issued invoice and click **Make recurring…**. On the day
  you choose a draft is ready, under **To do** on the overview. Huismus never
  issues it by itself: you check it and click **Issue…**. Under **Invoices**
  › **Recurring** you change or stop what comes back. See
  [Invoices](facturen.en.md#recurring).
- **A receipt onto an expense you already have.** Is the expense in Huismus
  already and does the receipt come later? Click **Choose existing expense**
  next to the receipt, find the expense and click **Choose**. Chose the wrong
  one? Click **Undo** in the notice. See
  [Receipts](bonnetjes.en.md#making-an-expense-of-a-receipt).
- **An audit file for your accountant.** Your export now holds an audit file
  (XAF 4.0) per year, the file many accounting programs read. See
  [Exporting](exporteren.en.md#the-audit-file).
- **Take what you don't use out of the menu.** Do you send no quotes, or
  don't you use **Expenses** or **Bank**? Turn them off at **Settings ›
  Menu**. Anything with something in it stays in the menu.
- **Your AI assistant can do more.** A connected assistant now also reads
  what is under **To do**, the year overview and what is under **Bank**. It
  can update customers and expenses, turn a quote into a draft invoice and
  attach a receipt to an expense. Recording a payment, sending a reminder or
  deleting something it only does when you approve. See
  [AI assistants](ai-assistenten.en.md#what-an-assistant-can-do).
- **Windows: Huismus is in the Microsoft Store.** Install Huismus from there
  and Windows doesn't warn, and the Store keeps the app up to date. Already
  using the installer? You can switch; your records stay. See
  [The desktop app](desktop-app.en.md#from-the-installer-to-the-microsoft-store).
- **On the site** there are now guides on invoices, VAT and the
  small business scheme (KOR), each with its source: [mijnhuismus.nl/en/guides](https://mijnhuismus.nl/en/guides/).
  And examples of an invoice, a quote and a timesheet to download:
  [mijnhuismus.nl/en/examples](https://mijnhuismus.nl/en/examples/).

## 0.1.7, 22 November 2026

- **Import your bank statement.** Under **Bank** you import a statement as
  CAMT.053 or MT940. Huismus puts each payment in next to your open invoices,
  and each payment out next to your expenses. What is certain, Huismus books
  itself. When Huismus isn't sure, it's under **To do**. Is an expense not in
  Huismus yet? Click **Create expense** on the line. Huismus doesn't connect
  to your bank. How it works:
  [Import bank statement](bankafschrift.en.md).
- **No VAT for another reason.** Is your work exempt from VAT? Under
  **Settings → VAT**, choose **No, for another reason** and fill in the text
  that goes under your invoices. See
  [Small business scheme (KOR) and VAT](kor-en-btw.en.md#no-vat-for-another-reason).
- **Getting started asks about your work first.** Under **Start step by
  step** you answer three questions: do you charge VAT, do you have customers
  where VAT is reverse charged, and in which language you make your invoices.
  After that, only the steps that fit you come.
- **Give feedback from every page.** At the bottom right is the **Feedback**
  button. With **Point at the screen** you show where it is. Names and
  amounts become grey bars, and before you send you see everything that goes
  along.
- **Switching from another package or Excel.** Under **Import → From another
  package or Excel** you download a template, fill it in and import
  everything at once, with a trial run first. How to get your data out of
  Rompslomp, Tellow, e-Boekhouden.nl, Jortt or Excel is in
  [Moving to Huismus](overstappen.en.md), and that tab links to it. An export
  from Huismus imports this way too.
- **A new category on your expense.** Type its name in the **Category**
  field. Huismus makes it when you save. If you have your receipts read,
  Huismus chooses the category too.
- **On your phone** you choose first for a new expense: **Take a photo**,
  **Choose a photo or file** or **Without a receipt**. Huismus makes a photo
  smaller first, so it's sent quickly.
- **Moving to a new computer.** A new help page says what you take along and
  what you set up again: [Moving to a new computer](nieuwe-computer.en.md).
- **The sparrow hops** while Huismus is busy: when receipts come in, a backup
  runs, or the app starts or updates.
- **Your mail password is missing.** When you restore a backup on another
  computer, your mail password doesn't come along. The mail screen now says
  so, with a link to **Settings → Mail**. Before, it said mailing wasn't set
  up yet.
- **Choose your legal form.** Under **Settings → Business** and in **Start
  step by step** you choose your legal form: sole proprietorship,
  partnership, bv and so on. It doesn't go on your invoices.
- **Safer importing.** In an import with the template, only a PDF or a photo
  becomes a receipt. A zip of bank statements that is larger than 200 MB
  unpacked, Huismus refuses with a message.

## 0.1.5, 18 November 2026

- **A new, clear look.** Huismus is lighter and calmer: the menu stands on its
  own, your work is on one white sheet, and on each screen one thing stands out.
  With a new logo: a white sparrow on a petrol tile.
- **The overview says what to do.** At the top is **To do**: an invoice that is
  overdue, a quote waiting for an answer, a draft that is ready. Below it your
  revenue per month, what you still have to receive, and with the small business scheme (KOR) how much
  still fits under your limit.
- **Send a payment reminder.** For an overdue invoice, choose **Send reminder**.
  It goes through your own email, with the invoice attached. The invoice also
  says how many days overdue it is.
- **Sort your lists.** Sort Invoices, Quotes, Expenses and Customers by any
  column.
- **Expired quotes.** A sent quote past its date reads **Expired** everywhere.
- **Photo first.** When you use Huismus on your phone, a new expense starts with
  the camera.
- **Choose your next number.** Under **Settings → Invoices and numbering** you
  set the next invoice and quote number yourself, as long as Huismus hasn't
  issued one yet. Handy when you come from somewhere else.
- **Everything Huismus does** is now on the site, with what comes later. You
  find the link at the bottom of **Help**.

## 0.1.4, 13 November 2026

- **Receipts on the road.** Save a photo of a receipt on your phone in your
  receipts folder. Huismus fetches it, and the overview shows, for example,
  **2 new receipts**. Choose the folder under **Settings → Receipts folder**:
  a folder in iCloud Drive, Google Drive, OneDrive or Dropbox, or in Docker
  Dropbox or WebDAV. Photos from an iPhone (HEIC) work too. How it works:
  [Receipts on the road](bonnetjes.en.md).
- **Process them all in one go.** With **Process** you go through the receipts
  without an expense one by one, with the receipt large beside the fields.
  After **Save** or **Looks right**, the next receipt comes up.
- **Huismus reads your receipts itself**, if you want. Under **Settings →
  Reading receipts with AI**, choose an AI service with your own key, or Ollama
  on your own computer. Each new receipt then becomes an expense marked
  **To check**. What an AI assistant fills in is marked **To check** too.
- **The VAT return.** Under **Reports → VAT return** you see, per quarter,
  month or year, what goes in each box, and what you pay or get back. **Download
  CSV** gives you the same as a file. You copy the amounts over yourself;
  Huismus sends nothing. How it works: [Small business scheme (KOR) and VAT](kor-en-btw.en.md#vat-return).
- **VAT per expense line.** With the KOR off, you choose the VAT rate for each
  expense line. The year overview then shows your costs without VAT and the
  input VAT apart. When importing from Moneybird, Huismus takes the rate along
  when its name says it plainly.
- **Help in groups**, so you find what you need faster.
- **After a new version** the overview says once that Huismus was updated,
  with a link to this page. **Check now** under **Settings → Updates** looks
  for a new version right away.
- **The Mac app now needs macOS 15 (Sequoia) or newer.** Still on macOS 14?
  Update your Mac in **System Settings → General → Software Update**. Your
  records stay where they are.
- **Smaller improvements.** An invoice line sits on one row. A wide table
  scrolls inside its card instead of being cut off. An error page says in
  plain words what went wrong, without an error code.

## 0.1.3, 4 November 2026

- **Choose the receipt right away for a new expense.** You no longer have to
  save the expense first. The receipt is now at the top of the form, since you
  usually type the rest from it. On an existing expense, the receipts are above
  the form.
- **The + on your phone** now lets you choose: Invoice, Quote, Customer or
  Expense, just like **New** on a computer. It used to make only an invoice.
- **What's new** is under **Help**: per version, what you can do with it, like
  this page. The notice about a new version links to it too.
- **No more lost backups in the cloud.** When two backups were sent to Dropbox or
  WebDAV in the same second, for example when you linked it again quickly, the
  second one overwrote the first. Now both stay.

## 0.1.2, 4 November 2026

- **The desktop app updates itself.** When there's a new version, Huismus
  fetches it in the background. The next time you open the app, it makes a
  backup first and then installs the new version. Don't want to wait? Choose
  **Settings → Updates → Update**.
- **Huismus in Docker tells you when there's a new version**, on the overview
  and in **Settings → Updates**. It also shows what to type to update. How it
  works: [Huismus in Docker](docker.en.md#updating).
- **A backup first, then the new version.** Before a new version in Docker
  updates your records, Huismus makes a backup. If something goes wrong, you
  still have it.

## 0.1.1, 4 November 2026

- **Start step by step** is now the main button when you open Huismus for the first
  time. Importing from Moneybird sits next to it.
- **Help for the everyday work.** Under Help you now read how to make
  invoices, quotes and expenses, how mailing works and how to export.
- **Restoring a backup is safer.** Huismus never takes the secret keys from
  the backup file. Those of your own installation stay.
- **Exporting to a spreadsheet is safer.** Text that starts like a formula,
  such as `=SUM(…)`, stays plain text in Excel or Numbers.
- **On the Mac, menus close again** after you pick something.

## 0.1.0, 2 November 2026

The first version. You make quotes, invoices and credit notes as PDFs and
mail them to your client. You keep track of your expenses, with receipts.
Under **Reports** you see your revenue per year and how far you are from the
KOR limit. Coming from Moneybird? Then you bring your whole export along. And
Huismus makes a backup every day: see [Backups](back-ups.en.md).
