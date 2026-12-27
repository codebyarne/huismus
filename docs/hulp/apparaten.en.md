# Devices

Put your administration on a second computer too, or on Huismus in Docker.
One device is your main device: it holds your whole administration, as
now. Another device you link as a viewer: it sees everything as of the
latest state, through an encrypted copy in your own cloud.

## Main device and viewer

- **Your main device** does everything Huismus can. After every change it
  puts a new copy in your cloud, at most once a minute.
- **A viewer** fetches that copy and shows it: invoices, quotes, customers,
  expenses, reports. At the top it says **As of 14:32**: that is how far it
  is.
- You change things on your main device: editing, credit notes, payments,
  the VAT return, Bank, Import and the settings. A viewer doesn't show those
  buttons, and refuses them too.
- On the go you add an **expense**, a **customer**, **hours** and a **trip**
  on a viewer, and make a **quote** or **invoice**, also without internet.

## Adding an expense on the go

On the viewer: **Expenses → New expense**. It is the same form as on your
main device, with the receipt. On a phone with Huismus in Docker you choose
the receipt as a photo in the upload field.

After **Save** the expense is in the list, with what still has to happen:

- **Not in your cloud yet**: it is only on this device. If you're offline,
  it goes along as soon as you have internet. A viewer in the Mac app or the
  Windows app that is closed puts nothing in your cloud; when you open it, it
  tries straight away.
- **Not on your main device yet**: it is safe in your cloud.
- Once your main device has taken it over, that line is gone.

You change an expense from the road on your main device after that.

Your main device takes it over the way you would save it, with the same
checks. If it doesn't fit, for example because the category no longer exists
there or because it falls in a VAT period you already filed, it shows on your
main device under **Devices → Not taken over**, with the reason. Choose
**Take over**: you get the ordinary form, with the receipt already attached.
The viewer then says **Your main device couldn't take this over.**

## Adding a customer, hours or a trip on the go

On the viewer it works as at home: **Customers → New customer**, and at the
top of **Hours** and **Mileage** the form with **Add**. After that they are
in the list with the same states as an expense.

- A new customer gets their **customer number on your main device**. Leave
  the field empty, or type a number yourself.
- You can also write hours on a customer you just made on the go. Your main
  device always takes the customer over first, and then their hours.
- If a customer doesn't fit, it shows under **Not taken over**. The hours for
  that customer wait for it: choose **Take over** at the customer, and the
  hours follow by themselves.

## Making a quote or invoice on the go

On the viewer: **Invoices → New invoice** or **Quotes → New quote**. It's the
same editor as at home.

- A draft is **only on this device**. It stays there until you issue or send
  it, also when a new copy comes in. If you link this device again or restore
  a backup, the drafts are gone.
- **Issue** gives the invoice a number from this device's series, for example
  `B-2026-003`. After that it's fixed, here too. You can do it offline; it
  goes along as soon as you have internet.
- After that you can open the PDF and **email** it. Emailing needs internet.
  What you email also shows on your main device. Your terms and conditions can go
  along once that PDF is on this device too.
- This device makes the PDF itself, also when your main device is off. It
  looks exactly like a PDF made at home.
- If `{customer}` is in your number format, you issue an invoice for a
  customer without a customer number only once they have one. A customer you
  made on the go gets it on your main device.
- Your main device takes the invoice over **exactly as you issued it**, with
  the same number and the PDF your customer got. A credit note, a payment or
  **Edit anyway** you do on your main device after that.

## Linking a device

On your main device:

1. Open **Settings → Devices** and choose **Add device**.
2. Choose where the copy goes: **Dropbox** or **WebDAV** (the same link as
   for [Backups](back-ups.en.md)), or a **Folder** that another program
   syncs with your cloud.
3. If you have no recovery code yet, you get it now. Keep it in your
   password manager: it is the same code as for your backups in the cloud.
4. Huismus puts the first copy away. With many receipts that takes a
   while; you can go on using Huismus.
5. You get a **link code** with a QR code. It works for 10 minutes, once.

On the other device, with an empty Huismus:

1. On the welcome screen choose **Link with your main device**.
2. Choose the same cloud as on your main device.
3. Fill in the link code and your recovery code.
4. Huismus fetches the copy. If you close Huismus halfway, it goes on next
   time.

Every device gets a letter: the first viewer B, the next C. A link code only works while it is the newest and hasn't expired; otherwise your main device refuses it. That letter
later goes in front of that device's numbers (`B-2026-001`) and is never
given out again.

## The app for iPhone and iPad

The app for iPhone and iPad is always a viewer. Your records stay on your main device;
the app takes them along.

- **Linking:** open the app and choose **Link with your main device**. Then it goes as
  above, with Dropbox or WebDAV. The app can't use a folder.
- **Starting in the app:** no Huismus on a computer yet? Choose **Start here** at the
  bottom. After a few questions you add expenses, customers, hours, trips and drafts
  straight away. Everything stays on your iPhone or iPad, not in iCloud, until you link
  your computer. Until then you change and delete what you added, as at home; after
  that you do it on your computer. You only delete a customer while no hours or draft
  use it. You can issue an invoice or send a quote once your computer is your main
  device.
- **A receipt:** at **New expense** you take a photo or pick one from your photos.
- **The PDF** opens full screen. With the share button you save it in Files, send it on
  or print it. The app makes it itself, also without internet.
- **Email** goes through the same mail server as on your main device. That setting comes
  along in the copy; you don't fill it in again in the app.
- **Updating** is done by the App Store. If your main device has a newer Huismus, the
  app tells you to update it.
- Not in the app: importing, restoring a backup and the sample records. You do those on
  your main device.

## A folder in Docker

Huismus in Docker only sees folders you link into it. Use a folder on the
same disk as your backups, for example `/backups/Apparaten`. Huismus refuses
a folder that isn't on a linked disk: what is there is gone once you update
Huismus.

## Which device as the main device?

A Raspberry Pi or another server with Docker that is always on makes a good
main device: it puts every change in the copy straight away and takes over
what you added on the go at once. The Mac app and the Windows app only do
that while the app is open. When you open the app, it first catches up with
what wasn't in the copy yet and what you did on the go.

A viewer in the Mac app or the Windows app fetches the newest copy when you
open it, and then every minute while it is open. In Docker it always does.

## When something goes wrong

- **The copy fails**, for example because your cloud is full or the link
  expired: Devices shows it in red, with the same sentence as Backups. If it
  fails for a day, the overview says so too.
- **A viewer is offline**: it shows the last state it had, with the date.
- **Your main device runs a newer version of Huismus**: the viewer says
  **Update Huismus to see the latest state.**
- **You restore a backup** while your cloud holds a newer copy: Huismus
  says so, and restores the copy instead of the backup. That way no
  invoice number is used twice.
- **Your administration is on another device now**: if you restore a backup
  on a new computer and turn Devices on there, that one takes over. The old
  main device then puts no copy away and issues nothing any more, so there
  are never two main devices.

## Unlinking a device

On your main device: **Settings → Devices**, choose the device and then
**Unlink**. It gets no new copy and can't add anything any more. What it
already did still comes in once it's online. You can also do it on the
viewer itself: **Settings → Unlink this device…**; that first puts everything
you did there in your cloud.

If an unlinked viewer can't reach your cloud, it says how many things aren't
in it yet. Choose **Keep as a file** and read that file in on your main
device: **Devices**, choose the viewer, **Read in a file**. If Devices is
already off there, you find the viewer under **Earlier viewers**. **Link
again** or **Restore a backup** on the viewer only works once nothing would
be lost: everything is in your cloud or in that file.

You read in an e-invoice (xml) on your main device, not on a viewer.

With **This device → Turn off…** you turn Devices off altogether: no more
copy, and all your viewers are unlinked. Huismus first takes over what they
already put in your cloud. Your administration on your main device doesn't
change otherwise.

## Lost a device?

Unlinking is a flag in the copy: the device reads it and stops by itself.
It doesn't take away its access to your cloud: whoever has it, with your
recovery code, can still read the copy there. Your mail password is in it
too. So revoke the access in your cloud as well, and change your mail
password at your mail provider (and then in Huismus under Settings →
Mail):

- **Dropbox:** sign in at dropbox.com, go to **Settings → Connected apps**
  and remove Huismus. Then link Dropbox again under Backups on your main
  device.
- **WebDAV** (Nextcloud, kDrive, Koofr and others): delete the app password
  you made for Huismus at your storage service. Make a new one and fill it
  in under Backups on your main device.
- **A folder:** remove the device from your cloud program, or sign out
  there.
