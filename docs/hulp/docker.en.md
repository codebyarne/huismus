# Huismus in Docker

Running Huismus on a Raspberry Pi, a NAS or your own server? Then you use
the Docker image. This page covers installing it, where your data lives and
how to update to a new version.

No server at home? Huismus can also run on a server you rent:
[On a VPS](vps.en.md).

## Installing

Put this in a file called `compose.yaml`, in a folder on your Pi or NAS:

```yaml
services:
  huismus:
    image: ghcr.io/codebyarne/huismus:0.1
    restart: unless-stopped
    environment:
      ALLOWED_HOSTS: huismus.local
      DJANGO_SUPERUSER_USERNAME: <username>
      DJANGO_SUPERUSER_PASSWORD: <password>
    volumes:
      - huismus-data:/app/data
      - /path/to/your/backup/folder:/backups
    ports:
      - "127.0.0.1:8000:8000"
volumes:
  huismus-data:
```

Start Huismus from that folder with:

```
docker compose up -d
```

What the lines do:

- `image` is the version you run. With `0.1`, updating gets you the fixes
  for version 0.1. You pick a new version, like 0.2, yourself (see
  [Updating](#updating)).
- `ALLOWED_HOSTS` is the name you type in the address bar. Huismus answers
  only to that name.
- `DJANGO_SUPERUSER_…` creates your login account on the first start. You
  can remove these lines after that.
- `huismus-data:/app/data` is where your administration lives (see
  [Where your data lives](#where-your-data-lives)).
- `/path/to/your/backup/folder:/backups` is the folder for your backups.
  How to pick and prepare it: [Linking a folder](back-ups.en.md#linking-a-folder).
- Want a receipts folder that Syncthing keeps in sync? Add a line
  `- /path/to/your/receipts/folder:/bonnetjes` under `volumes` and choose that
  folder under **Settings → Receipts folder**. With Dropbox or WebDAV (such as
  Nextcloud) you don't need this: you set those up under **Settings →
  Backups** (see [Receipts on the road](bonnetjes.en.md)).
- `127.0.0.1:8000` keeps Huismus on the device itself. A reverse proxy with
  HTTPS forwards the traffic. Don't put Huismus straight on the internet.

Rather not use Compose? This does the same:

```
docker run -d --name huismus --restart unless-stopped \
  -e ALLOWED_HOSTS=huismus.local \
  -e DJANGO_SUPERUSER_USERNAME=<username> \
  -e DJANGO_SUPERUSER_PASSWORD=<password> \
  -v huismus-data:/app/data \
  -v /path/to/your/backup/folder:/backups \
  -p 127.0.0.1:8000:8000 \
  ghcr.io/codebyarne/huismus:0.1
```

## Where your data lives

Everything in your administration is in `huismus-data`: the database, your
receipts and your logo. The container itself keeps nothing. So you can
throw it away and start a new one, as long as you give it the same
`huismus-data` and the same backup folder. That's exactly what happens when
you update.

## Two administrations on one server

Do you have two businesses, for example yours and your partner's? One
Huismus keeps one administration. Run two Huismuses side by side, one per
business. They share nothing: each has its own login, its own invoice
numbers and its own backups.

Make a new folder for the second business, for example `huismus-tweede`, and
put this `compose.yaml` in it:

```yaml
services:
  huismus:
    image: ghcr.io/codebyarne/huismus:0.1
    restart: unless-stopped
    environment:
      ALLOWED_HOSTS: tweede.local
      DJANGO_SUPERUSER_USERNAME: <username>
      DJANGO_SUPERUSER_PASSWORD: <password>
    volumes:
      - tweede-data:/app/data
      - /path/to/second/backup-folder:/backups
    ports:
      - "127.0.0.1:8002:8000"
volumes:
  tweede-data:
```

Start it in that folder with `docker compose up -d`. You update each folder
on its own, as under [Updating](#updating).

What differs from your first Huismus:

- `tweede-data` is its own place for the second business's data.
- `ALLOWED_HOSTS` is a different name, not just a different port. With the
  same name, signing in to one signs you out of the other.
- The backup folder is a different folder. That way you always know which
  business a backup belongs to.
- `8002` is its own port. Have your reverse proxy send the new name there.

## Updating

Huismus checks once a day for a new version and tells you on the
overview. Don't want to wait? Choose **Check now** under
**Settings → Updates**. You update it yourself, whenever you like:

```
docker compose pull
docker compose up -d
```

Compose fetches the newest image of your version and replaces the
container. Your data and backups stay where they are. The overview then
says "Huismus was updated to …", with a link to [What's new](nieuw.en.md).

Moving to a new version, like from 0.1 to 0.2? Change the `image` line in
`compose.yaml` to `ghcr.io/codebyarne/huismus:0.2` and do the same.

With `docker run`, first pull the new image, then replace the container
with the same `-v` lines:

```
docker pull ghcr.io/codebyarne/huismus:0.1
docker stop huismus
docker rm huismus
docker run -d --name huismus … ghcr.io/codebyarne/huismus:0.1
```

Don't want the notice? Turn off looking for new versions in
**Settings → Updates**. Huismus then stops checking GitHub.

### What Huismus does with a new version

When a new version brings changes to the database, Huismus first makes a
backup when it starts. It goes to the folder you chose under **Settings →
Backups**, or otherwise to `backups` in `huismus-data`. Then Huismus
updates the database and starts.

If that backup fails, for example because the folder is full or can't be
reached, Huismus changes nothing in your administration and doesn't start.
Free up space or link the folder again, and start Huismus again. Or go back
to the previous version.

## If Huismus doesn't start

Look at the container's log first:

```
docker logs huismus
```

With Compose: `docker compose logs huismus`. It says what went wrong, and
after an update also where the backup from before it is.

## Going back to the previous version

If something went wrong after updating, go back to the version you had
before, with its full version number. The log says which version Huismus
was updated to, for example 0.1.2. The previous one is then 0.1.1.

First set the old version in `compose.yaml`: `ghcr.io/codebyarne/huismus:0.1.1`.

Then restore the backup from before the update. The log says which one it
is. It looks like this, with the name from the log:

```
docker compose run --rm --entrypoint python huismus manage.py restore /backups/huismus-backup-<date>-<time>.tar.gz --yes
```

If the backup was in `huismus-data`, the path starts with
`/app/data/backups/` instead of `/backups/`.

Then start Huismus: `docker compose up -d`.

If Huismus does start, you can also do it in the app: **Settings → Backups
→ Restore a backup…**.

## Running a preview

Want to see what's in the next version before it's out? Run the preview:
the image `ghcr.io/codebyarne/huismus:main`. It's built again after every
change to Huismus that passes all the tests. So it can hold something that
doesn't work well yet.

You can run the preview in two ways: on your real administration, or
next to it with a copy.

### On your real administration

This way you test what's new in your daily work. From there you simply
move on to the next version: it holds everything the preview had, so your
invoices, expenses and numbers stay.

1. Make a backup: **Settings → Backups → Back up now**.
2. In `compose.yaml`, set the `image` line to
   `ghcr.io/codebyarne/huismus:main`.
3. Run `docker compose pull` and `docker compose up -d`.

You get the newest preview with the same two commands. Once the next
version is out, set the `image` line back to
`ghcr.io/codebyarne/huismus:0.1` and do the same.

Back to the version you had, before the next one is out? That works as
under [Going back to the previous version](#going-back-to-the-previous-version),
with the backup from step 1. You then lose what you entered after it. An
invoice you already sent is no longer in your administration, and Huismus
gives out its number again. If you sent an invoice from the preview, it's
better to wait for the next version.

### Next to your regular Huismus

Don't want that risk? Run the preview as a second Huismus, with its own
data. Your regular Huismus stays as it is.

Make a new folder, for example `huismus-voorproef`, and put this
`compose.yaml` in it:

```yaml
services:
  huismus:
    image: ghcr.io/codebyarne/huismus:main
    restart: unless-stopped
    environment:
      ALLOWED_HOSTS: voorproef.local
      DJANGO_SUPERUSER_USERNAME: <username>
      DJANGO_SUPERUSER_PASSWORD: <password>
    volumes:
      - voorproef-data:/app/data
      - /path/to/your/backup-folder:/backups:ro
    ports:
      - "127.0.0.1:8001:8000"
volumes:
  voorproef-data:
```

Start it in that folder with `docker compose up -d`. You get the newest
preview the way you do under [Updating](#updating): `docker compose pull`
and `docker compose up -d`.

What differs from your regular Huismus:

- `voorproef-data` is its own place for the data. The preview doesn't
  touch your real administration.
- `ALLOWED_HOSTS` is a different name from your regular Huismus. With the
  same name, signing in to one signs you out of the other.
- `:ro` after the backup folder: the preview can read your backups, but
  can't add or change anything there.
- `8001` is its own port. Have your reverse proxy send the new name there.

### Your own administration in the preview

The preview starts empty. Want to test with your own administration?
Restore a backup of your regular Huismus in the preview. You find the
file's name in your backup folder:

```
docker compose run --rm --entrypoint python huismus manage.py restore /backups/huismus-backup-<date>-<time>.tar.gz --yes
docker compose up -d
```

After that you sign in with the name and password of your regular Huismus.

Your mail password and your links to the cloud and to AI assistants don't
travel in a backup. So the preview doesn't mail your customers. It does ask
for a backup folder on the overview. Don't choose one: it's a copy.

An invoice you make in the preview isn't in your real administration. And
once the preview has changed the database, you can't restore a backup of
the preview in your regular Huismus.

Done testing? `docker compose down -v` in the preview's folder removes it,
along with its data.
