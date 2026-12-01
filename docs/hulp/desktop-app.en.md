# The desktop app

With the desktop app you use Huismus as an ordinary app on your Mac or
Windows PC, without a server. Your records then live on your own computer.
The app works on macOS 15 (Sequoia) or newer with an Apple chip, and on Windows 10 or
newer.

## Opening it the first time

**Mac.** The app is signed and checked by Apple. The first time, your Mac
asks whether you want to open an app from the internet. Choose **Open**.

**Windows.** Install Huismus from the [Microsoft Store](https://apps.microsoft.com/detail/9NKWHBHSFMHN). Windows
won't warn you, and the Store keeps the app up to date. Can't find Huismus in
the Store, or prefer to go without it? Then use the installer from the
download page. It isn't signed yet. The first time, Windows
says "Windows protected your PC". Choose **More info** and then **Run
anyway**. You don't need administrator rights to install Huismus.

### No "Run anyway" button, or error 4551

This only applies to the installer, not to the Store. Then Smart App Control in Windows 11 is blocking the installer. It blocks apps
that aren't signed, and the installer isn't signed yet. It has no button to allow
a single app. The only way to use Huismus then is to turn Smart App Control
off:

1. Open **Windows Security**.
2. Choose **App & browser control**, then **Smart App Control settings**.
3. Choose **Off**.
4. Open the installer again.

Keep Smart App Control off for as long as you use Huismus. If you turn it
back on, Windows blocks the installed app too. You give up some
protection with it: Windows no longer refuses unknown apps by itself. If you stop using Huismus, you can turn it
back on in the same place. On an up-to-date Windows 11 you can do that
without reinstalling Windows, Microsoft says.

On a work laptop, your IT department decides about this setting. You can't
change it yourself then.

### From the installer to the Microsoft Store

Already using Huismus with the installer? You can switch. Your records stay
where they are: both versions use the same folder.

1. To be safe, make a [backup](#backups) first.
2. Close Huismus and remove it through **Settings → Apps**.
3. Install Huismus from the Microsoft Store and open it. Your records are
   back.

You can't use both versions at the same time.

On Windows, Huismus needs Microsoft Edge WebView2 for its window. Windows 11
and an up-to-date Windows 10 already have it. If it's missing, Huismus asks
whether you want to download it from Microsoft now. Install it and open
Huismus again.

Want to look around first? On the empty overview, choose **Try with sample
data**. Huismus fills itself with examples. **Clear sample
data** removes them again.

## Opening and closing

When it opens, the window briefly says "Huismus is starting…". After that,
Huismus runs only on your own computer. Nobody can reach it from outside.
When you close the window, Huismus stops completely.

Huismus can only be open once at a time. If you open it again, the window
that's already open comes to the front.

If Huismus can't start, the window says so. You then see an error code and
the buttons **Try again** and **Save log file**. If you ask someone for
help, send the log file along.

## Setting a password

Huismus opens without a password, unless you set one under **Settings →
Password**. From then on the app asks for it every time you open it.

To change the password or turn it off, Huismus first asks for the current
one. The password is part of every backup. If you forget it, Huismus can't
get it back.

If you restore a backup from a server, such as a Raspberry Pi, the app from
then on asks for that server's password.

## Backups

Under **Settings → Backups** you choose a folder once. After that Huismus
makes a backup every day, as long as the app is open. Huismus suggests the
iCloud Drive, Google Drive, OneDrive and Dropbox folders it finds on your
computer. If Google Drive on Windows isn't on `G:`, choose it with **Other
folder…**. There's more in [Backups](back-ups.en.md).

## Updating to a new version

When it opens and then once a day, Huismus checks whether there's a new
version. That's the only thing Huismus asks the internet for by itself: the
public list of versions, nothing else. If you don't want that, turn off
**Update automatically** under **Settings → Updates**.

When there's a new version, Huismus downloads it in the background and
checks it. Meanwhile the overview says "Found Huismus …. It's being
downloaded."; after that "Huismus … is ready". You don't have to
do anything: the next time you open Huismus, it first makes a backup,
installs the new version and opens again by itself. That takes about a
minute. The overview then says "Huismus was updated to …", with a link to
[What's new](nieuw.en.md). Huismus never updates while
you're working.

If Huismus comes from the Microsoft Store, the Store updates it. Even then,
Huismus first makes a backup when you open it, if the new version needs one.

Don't want to wait? Choose **Check now** under **Settings → Updates**, or
**Update to …** when there's already a new version, and confirm.

If a new version needs a newer macOS than your Mac has, Huismus keeps your
current version. The overview and **Settings → Updates** say which macOS it
needs. Update macOS in **System Settings → General → Software Update**; the
next time you open Huismus, it installs the new version.

If updating doesn't work, the window says so, with the buttons **Restore
backup** and **Save log file**. Then install the previous version again.

## Where everything is

| What | Mac | Windows |
|---|---|---|
| Your records | `~/Library/Application Support/Huismus` | `%APPDATA%\Huismus` |
| Log file | `~/Library/Logs/Huismus/huismus.log` | `%LOCALAPPDATA%\Huismus\huismus.log` |
| Backups from before restoring, when no folder is chosen | `~/Library/Application Support/Huismus back-ups` | `%APPDATA%\Huismus back-ups` |
| The app itself | wherever you put `Huismus.app` | `%LOCALAPPDATA%\Programs\Huismus` (installer); from the Store, Windows picks the place |

## Removing Huismus

On a Mac, drag `Huismus.app` to the Bin. On Windows, remove Huismus through
Settings → Apps. Your records stay where they are. If you want those gone
too, first make a backup if you might still need it, then delete the folder
from the table above yourself.
