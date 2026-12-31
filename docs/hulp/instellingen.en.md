# Settings

Everything you can set in Huismus, page by page: what each choice does, what
the default is and when to change it.

Open **Settings** in the menu. On your phone that is under **More**. Each
page shows at a glance how things stand, such as **Complete**, **On** or
**Off**.

A change counts for your drafts and for new documents. An invoice you already
issued keeps the details of that moment. Click **Save** to keep a change.
**Reset** puts the fields back to what was saved.

Are you on a second device as a viewer? Then you only see a few settings there.
See [Settings on a viewer](#settings-on-a-viewer).

## Business

Your own details. They are on every invoice and quote.

- **Business name**, **address line 1**, **address line 2**, **postal code**,
  **city** and **country:** your name and address at the top of your invoices.
  The country is a code of two letters. The default is NL.
- **Legal form:** sole proprietorship, partnership, bv, foundation,
  association or other. This isn't on your invoices. You can leave it empty.
- **Email**, **phone** and **website:** are on your invoices. Your customers'
  replies also go to your email address, unless you choose another sender under
  Mail.
- **KvK number:** leave it empty if you aren't registered with the KvK.
- **VAT number:** goes on your invoices if you fill it in. Without one, Huismus
  sometimes can't make an [e-invoice](facturen.en.md#e-invoice).
- **IBAN** and **BIC:** the account your customers pay into. Huismus also makes
  the [QR code](facturen.en.md#paying-with-a-qr-code) on your invoice from your
  IBAN. You don't need a BIC. If you fill it in, it goes after your IBAN.
- **Name on the account:** is your account in another name than your business,
  such as your own? Fill in that name here. It becomes the name to pay to on
  every new invoice, and in the QR code. If you leave it empty, your business
  name is used. An invoice you already issued doesn't change, not even with
  Edit anyway.
- **Only a private account, no business account:** off by default. Switch it on
  if you have no separate account for your business. Huismus then books new
  expenses and payments as private. What is already there doesn't change.
  More in [Expenses](uitgaven.en.md#adding-an-expense).

## VAT

One question decides the rest: **Do you charge VAT on your invoices?** Which
answer fits you is in [KOR and VAT](kor-en-btw.en.md).

- **Yes:** you choose 21%, 9%, 0% or reverse charge per line. This is the
  default.
- **Partly, I also do VAT-exempt work:** the same, and you can also set a line
  or [product](facturen.en.md#a-product-that-is-exempt-from-vat) to **exempt**.
- **No, I use the KOR:** no VAT on your invoices, with your KOR text on them.
- **No, for another reason:** no VAT on your invoices, with your own text on
  them.

If you change your answer, it counts for what you issue from now on. Depending
on your answer you see these fields:

- **KOR text:** goes on every new invoice while you use the KOR. Huismus fills
  in a suggestion. You can change it, but not leave it empty.
- **KOR limit:** the revenue you keep an eye on. The default is € 20,000.00.
  The overview shows how far you are.
- **Warn from (%):** from which part of your KOR limit you get a warning. The
  default is 80%.
- **No-VAT text:** required with **No, for another reason**. Goes on every new
  invoice.
- **Text for exempt work:** belongs to **Partly**. Goes on an invoice, quote or
  credit note with an exempt line.
- **Own percentage per year:** also only with **Partly**. Leave it empty,
  unless you divide the VAT on shared costs in another way than by revenue.
  Then fill in the **year**, and the percentage under **deductible**. First
  read
  [Work with and without VAT](kor-en-btw.en.md#work-with-and-without-vat).
- **Reverse charge text:** goes on a document with a **reverse charge** line.
  You only need it if you sometimes reverse the VAT.
- **Prices include VAT by default:** off by default. Switch it on if you quote
  your customers prices with VAT, for example because you sell to private
  individuals. You can still change it per invoice.

## Invoices and numbering

- **Default payment term:** how many days a customer gets to pay. The default
  is 14. Did you agree something else with one customer? Set that with
  [the customer](klanten.en.md#more-details).
- **Payment link:** a link from your bank or payment app that goes on every new
  invoice. Empty by default. See
  [A payment link on the invoice](facturen.en.md#a-payment-link-on-the-invoice).
- **Invoice number format** and **quote number format:** what your numbers look
  like. Below the field is the number your next document gets.
- **Restart numbering every year:** on by default. In a new year you start at 1
  again. If you switch it off, also take `{year}` out of your formats, because
  the numbers then carry on.
- **Sequence number of your next invoice** and **sequence number of your next
  quote:** for when you come from another bookkeeping app. You see the field
  until your first invoice or quote in Huismus. After that the number carries
  on by itself.
- **Default language for documents:** Dutch or English, for new invoices and
  quotes. You can choose another language per document. You choose the language
  of Huismus itself under [Appearance](#appearance).

This is how you build a number format:

- `{year}`: the year, such as 2026
- `{seq:04d}`: the sequence number with four digits, such as 0042
- `{customer}`: the customer number

The default is `{year}-{seq:04d}` for an invoice, so 2026-0042, and
`OFF-{year}-{seq:04d}` for a quote. `{seq}` always has to be in it.

If you use Huismus on more devices, you also see **Series per device** here:
the letter and the latest numbers of each device. See
[Numbers with a letter in front](facturen.en.md#numbers-with-a-letter-in-front).

## Branding

What your invoices, credit notes and quotes look like. Next to the settings is
a sample invoice, on your phone above them. **Larger** shows all of it.

- **Logo:** a PNG, JPG or SVG. Goes at the top of every document. The bin and
  **Save** remove it again.
- **Letterhead:** an A4 PDF of at most 5 MB that lies behind every new document.
  See [Your own letterhead](facturen.en.md#your-own-letterhead).
- **Text at the bottom:** your footer, for example your opening hours or a thank
  you. Empty by default.

## Mail

Off by default. Switch it on to mail invoices and quotes from Huismus. The steps
are in [Mail](mailen.en.md).

- **Mail through:** **Gmail**, **Other** for your own mail server, or **Not set
  up**. If you choose the last one, Huismus also erases your password.
- **Username** and **password:** for Gmail your Gmail address and an app
  password. If you leave the password empty later, the old one stays.
- **Sender:** the address you mail from. Empty: the email address of your
  business.
- **SMTP server**, **port** and **security:** you get these from your hosting
  provider. For Gmail, Huismus fills them in.
- **Send test mail:** sends a mail to yourself, with the settings you saved.
- **Standard texts:** the subject and the text every mail starts with. There is
  one for an **invoice**, **credit note**, **quote**, **reminder** and **next
  reminder**. For each you fill in **subject in Dutch**, **text in Dutch**,
  **subject in English** and **text in English**. The language of the document
  decides which one goes along. If you empty a field, Huismus uses its
  own text. The placeholders are in
  [Changing the standard text](mailen.en.md#changing-the-standard-text).
- **Terms and conditions:** a PDF of at most 10 MB that goes along when you mail
  a quote. See
  [Sending your terms and conditions](mailen.en.md#sending-your-terms-and-conditions).

## Receipts folder

A folder where Huismus picks up your receipts by itself. Off by default. Handy
if you save receipts on your phone on the go.

- **In the Mac app and the Windows app** you choose a folder on your computer.
  Huismus suggests the folders of iCloud Drive, Google Drive, OneDrive and
  Dropbox it finds. With **Other folder…** you fill in the **path to the
  folder** yourself.
- **In Docker** you choose **Dropbox**, **WebDAV** or a folder you linked to
  Huismus. You set up Dropbox and WebDAV under [Backups](#backups) first.
- **Pick up now** looks right away, instead of at the next round.
- **Switch off:** Huismus picks up nothing more. What is already there stays.

You don't see this page and the next one if **Expenses** isn't in the menu. See
[Receipts on the go](bonnetjes.en.md).

## Reading receipts with AI

Have an AI service read every new receipt. Huismus makes an expense of it, and
you check it. Off by default.

- **Service:** Anthropic (Claude), Google Gemini, Mistral, OpenAI, Ollama or
  another service.
- **Address** and **model:** Huismus fills these in once you choose a service.
  Only change them for Ollama or another service.
- **API key:** you make this on the service's site. You pay the service
  yourself. Ollama doesn't need one.
- **Test connection:** checks whether the service answers.
- **Switch off:** Huismus forgets the service and your key.

Your receipts then go to that service, except with Ollama on your own computer.
See [Receipt reading](bonnetjes.en.md#receipt-reading).

## Backups

Where Huismus puts a copy of your records every day. No place has been chosen
yet by default: do this first.

- **Folder:** a folder on your computer, a NAS or a USB drive. In Docker you
  link that folder to Huismus first.
- **Dropbox** or **WebDAV:** straight to the cloud, encrypted with your recovery
  code. You use one cloud at a time.
- **Back up now:** a backup right away, to every place that is on.
- **Manage:** see your recovery code, set up the cloud again or unlink it.
- **Restore a backup…:** your records back to an earlier moment.

Everything is in [Backups](back-ups.en.md).

## Devices

Your records on a second computer, tablet or phone too. Off by default.

- **Add device:** links a device with a link code.
- **This device:** the **name** of your main device, where the copy is, and
  **Switch off…** to unlink everything.
- **A viewer in the list:** change its name, read a file from it, or unlink it.

See [Devices](apparaten.en.md).

## Export

There is nothing to switch on here. Under **What do you want to export?** you
choose **Everything** or one year, and **Download ZIP** gives you your invoices,
quotes, customers and expenses as files. See [Export](exporteren.en.md).

## Menu

Which parts you see in the menu. Switch off what you don't use.

- **Quotes**, **Expenses** and **Bank** are on by default.
- **Hours** and **Mileage** are off by default. Switch them on here if you want
  to keep track of your hours or trips.

If a part already has something in it, it stays in the menu and you can't untick
it. If you switch off **Expenses**, the categories and the receipt settings you
don't use disappear too.

## AI assistants

Let ChatGPT, Claude or another assistant work with your records. Off by default.

- **Link with Claude:** only in the Mac app and the Windows app. Links the
  Claude app on the same computer.
- **Other assistants (for technical users):** the address and the key for any
  other program. After **New key** or **Unlink** the old key no longer works.

See [AI assistants](ai-assistenten.en.md).

## Updates

Which version you have, and how you get a new one. That differs per
installation:

- **Mac app, and Windows app through the installer:** **Update automatically**
  is on by default. Huismus downloads a new version and installs it when you
  reopen it. See
  [Updating](desktop-app.en.md#updating-to-a-new-version).
- **Windows app from the Microsoft Store:** the Store updates Huismus. There is
  nothing to set.
- **Docker:** **Look for new versions** is on by default. Huismus tells you when
  there is a new version. You update it yourself. See
  [Updating in Docker](docker.en.md#updating).

With **Check now** Huismus looks right away.

## Password

Only in the Mac app and the Windows app. By default Huismus opens without a
password. Switch on **Ask for a password when Huismus opens** if others can use
your computer too. Fill in your password under **New password**, and the same
under **New password again**. Keep it safe: Huismus can't recover it. See
[Setting a password](desktop-app.en.md#setting-a-password).

In Docker you always log in, with a username and a password. You make those when
[installing](docker.en.md#installing). Docker has no page to change that
password.

## Appearance

What Huismus looks like for you. Your invoices don't change.

- **Language:** Dutch or English.
- **Theme:** **System**, **Light** or **Dark**. The default is System: Huismus
  then follows the setting of your phone or computer.

## Settings on a viewer

A viewer takes over the settings of your main device. That is why you only see
what belongs to that device: **This device**, **Language** and **Appearance**.
On a computer there is also **Updates**, and in the Mac app and the Windows app
**Password**. You change the rest on your main device.
