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
- Adding things on a viewer (an expense, hours, a customer, a quote or an
  invoice) comes in a later version of Huismus.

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

## A folder in Docker

Huismus in Docker only sees folders you link into it. Use a folder on the
same disk as your backups, for example `/backups/Apparaten`. Huismus refuses
a folder that isn't on a linked disk: what is there is gone once you update
Huismus.

## Which device as the main device?

A Raspberry Pi or another server with Docker that is always on makes a good
main device: it puts every change in the copy straight away. The Mac app
and the Windows app only do that while the app is open. When you open the
app, it first catches up with what wasn't in the copy yet.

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
**Unlink**. It gets no new copy any more. You can also do it on the viewer
itself: **Settings → Unlink this device…**.

With **This device → Turn off…** you turn Devices off altogether: no more
copy, and all your viewers are unlinked. Your administration on your main
device doesn't change.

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
