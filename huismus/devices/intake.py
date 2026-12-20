# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The main device takes over what the viewers added on the road (issue
#74, step 5; docs/plannen/74-synchroniseren.md, "Hoe het werkt" 3).

Every round, before the copy is written (devices.sync), and from a file a
viewer kept (design K08b, read in on H15). An item goes through the same
forms and checks as Opslaan on the expense page: ExpenseForm, its lines,
save_lines() (hard rule 7: gross), the VAT return already filed (#377).
What fits is taken over, without a message. What doesn't waits with its
reason (design O08; product-owner agent 2026-12-02):

- CATEGORY: a category the viewer chose is gone here;
- FILED: it falls in a VAT period already filed;
- FORM: the form refuses it (the KOR or "geen btw" changed meanwhile, ...),
  with the form's own message;
- NEWER: made by a newer Huismus; retried every round, so it goes once
  this one is updated.

A customer, hours or a trip (step 5b) go through their own forms
(devices.road_forms), with two reasons more for hours: their customer is
gone here (CUSTOMER_GONE), or is an item of the road that waits itself
(CUSTOMER_WAITING; retried every round, and right after Overnemen).

An invoice, quote or mail (step 5c) is taken in exactly as it was
(devices.road_documents), never through a form: it waits only for its
customer or document of the road, for a newer Huismus, or when it can't
come in unchanged (its number is here already, its amounts don't match
its lines); none of those has Overnemen.

An item that can't be read yet (half synced, or not ours) waits for
nothing: the next round looks again. Each item is taken in once: its id is
on the expense and on its RoadItem, both in the administration, so also
after a backup is restored.
"""

import base64
import hashlib
import logging
import uuid
from datetime import datetime, timedelta

from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from huismus.core.models import Attachment
from huismus.core.templatetags.money import euros
from huismus.expenses.forms import ExpenseForm, ExpenseLineFormSet
from huismus.expenses.models import Expense, ExpenseCategory, Project
from huismus.expenses.receipts import validate_receipt
from huismus.reports import filing

from . import items, road_documents, road_forms
from .models import MAIN_LETTER, Device, RoadItem
from .road_forms import CUSTOMER_GONE, CUSTOMER_WAITING
from .store import CloudError

logger = logging.getLogger("huismus.devices")

CATEGORY, FILED, FORM, NEWER = "category", "filed", "form", "newer"
# For a welcome item (step 6e) RoadItem.detail is not a reason (it never
# waits) but says whether it filled in this administration's settings:
# FILLED, or "" when the computer kept its own.
FILLED = "ingevuld"


def reason_sentence(row: RoadItem) -> str:
    """Why it waits, for O08."""
    if row.reason == CATEGORY:
        return _(
            "De categorie %(name)s bestaat hier niet meer. Kies een andere categorie, dan neemt"
            " Huismus hem over."
        ) % {"name": row.detail}
    if row.reason == FILED:
        return _(
            "Hij valt in een btw-periode die je al aangaf. Kijk hem na, dan neemt Huismus hem over."
        )
    if row.reason == CUSTOMER_GONE:
        return _(
            "De klant %(name)s bestaat hier niet meer. Kies een andere klant, dan neemt Huismus"
            " het over."
        ) % {"name": row.detail}
    if row.reason == CUSTOMER_WAITING:
        return _(
            "De klant %(name)s is nog niet overgenomen. Neem eerst de klant over, dan volgt dit"
            " vanzelf."
        ) % {"name": row.detail}
    if row.reason == NEWER:
        return _(
            "Gemaakt met een nieuwere versie van Huismus. Werk Huismus hier bij om wat je"
            " onderweg deed over te nemen."
        )
    return road_documents.reason_sentence(row.reason, row.detail) or row.detail


def form_data(item: dict) -> tuple[dict, str]:
    """The POST of the expense page for this item, and the name of a
    category that is gone here ("" when none is)."""
    expense = item.get(items.EXPENSE) or {}
    lines = expense.get("lines") or []
    data = {
        "date": str(expense.get("date", "")),
        "supplier": str(expense.get("supplier", "")),
        "description": str(expense.get("description", "")),
        "lines-TOTAL_FORMS": str(len(lines)),
        "lines-INITIAL_FORMS": "0",
        "lines-MIN_NUM_FORMS": "1",
        "lines-MAX_NUM_FORMS": "1000",
    }
    if expense.get("paid_privately"):
        data["paid_privately"] = "on"
    gone = ""
    for index, line in enumerate(lines):
        name = str(line.get("category") or "")
        category = ExpenseCategory.objects.filter(name__iexact=name).first() if name else None
        new = ""
        if name and category is None:
            if line.get("new_category"):
                new = name
            elif not gone:
                gone = name
        vat = line.get("vat_info_cents")
        data.update(
            {
                f"lines-{index}-description": str(line.get("description", "")),
                f"lines-{index}-amount_cents": euros(int(line.get("amount_cents") or 0)),
                f"lines-{index}-vat_info_cents": "" if vat is None else euros(int(vat)),
                f"lines-{index}-vat_rate": str(line.get("vat_rate") or ""),
                f"lines-{index}-used_for": str(line.get("used_for") or ""),
                f"lines-{index}-category": str(category.pk) if category else "",
                f"lines-{index}-new_category": new,
            }
        )
        # The project (#234), by name. Not sent (an app from before it):
        # left out, so the line keeps the one it had.
        if "project" in line:
            project_name = str(line.get("project") or "")
            project = (
                Project.objects.filter(name__iexact=project_name).first() if project_name else None
            )
            data[f"lines-{index}-project"] = str(project.pk) if project else ""
    return data, gone


def bound_forms(data: dict, instance: Expense | None = None):
    instance = instance or Expense(amount_cents=0)
    form = ExpenseForm(data, instance=instance, show_private=True)
    formset = ExpenseLineFormSet(data, instance=instance, prefix="lines")
    return form, formset


def _form_message(form, formset) -> str:
    from huismus.core import form_messages

    return form_messages.as_text(form, *formset.forms) or " ".join(formset.non_form_errors())


def _newer(item: dict) -> bool:
    from .sync import unknown_migrations

    migrations = item.get("migrations")
    if item.get("format") != items.FORMAT or item.get("kind") not in items.KINDS:
        return True
    return isinstance(migrations, dict) and unknown_migrations(migrations)


def _checked_files(item: dict) -> list[tuple[str, bytes]]:
    """The receipts, checked as an upload is (expenses.receipts)."""
    checked = []
    for name, data in items.files_of(item):
        file = ContentFile(data, name=name)
        validate_receipt(file)
        checked.append((name, data))
    return checked


def attach(expense: Expense, files: list[tuple[str, bytes]]) -> None:
    for name, data in files:
        Attachment.objects.create(
            expense=expense,
            file=ContentFile(data, name=name),
            kind="receipt",
            sha256=hashlib.sha256(data).hexdigest(),
        )


def known(item_id: str) -> bool:
    return RoadItem.objects.filter(item_id=item_id).exists() or road_forms.known(item_id)


def may_take_over(row: RoadItem) -> bool:
    """Overnemen (O08): not for an item of a newer Huismus (Bijwerken), nor
    for hours whose customer waits: his own Overnemen comes first, or the
    form would open without him (product-owner agent 2026-12-02, 5b)."""
    if row.kind == items.DRAFT:
        # A draft comes in as a draft, never through a form; it only waits
        # for its customer, and issuing it is done here as for any draft.
        return False
    if row.kind in items.DOCUMENT_KINDS or row.kind in items.MAIL_KINDS:
        # Issued is issued (product-owner agent 2026-12-01): taken in as it
        # was, never through a form that could change it.
        return False
    return row.reason not in (NEWER, CUSTOMER_WAITING)


def take_in(item: dict) -> RoadItem | None:
    """One item: taken over, or waiting with its reason. None when it was
    taken in before (its id is known here)."""
    item_id = item["id"]
    if known(item_id):
        return None
    common = {
        "item_id": item_id,
        "letter": str(item.get("letter", ""))[:1],
        "seq": max(0, int(item.get("seq") or 0)),
        "kind": str(item.get("kind", ""))[:20],
        "made_at": _made_at(item),
        "summary": items.summary(item),
    }
    try:
        files = _checked_files(item)
    except Exception as error:  # noqa: BLE001 (a receipt that isn't one waits, with why)
        message = " ".join(getattr(error, "messages", [str(error)]))
        return _waiting(common, item, [], FORM, message)
    if _newer(item):
        return _waiting(common, item, files, NEWER, "")
    if item.get("kind") == items.WELCOME:
        return _take_in_welcome(common, item)
    if (
        item.get("kind") in items.DOCUMENT_KINDS
        or item.get("kind") in items.MAIL_KINDS
        or item.get("kind") == items.DRAFT
    ):
        return _take_in_document(common, item, files)
    if item.get("kind") != items.EXPENSE:
        return _take_in_other(common, item)
    data, gone = form_data(item)
    if gone:
        return _waiting(common, item, files, CATEGORY, gone)
    form, formset = bound_forms(data)
    if not (form.is_valid() and formset.is_valid()):
        return _waiting(common, item, files, FORM, _form_message(form, formset))
    if filing.needs_confirmation(
        filing.counted(None), (form.cleaned_data["date"], formset.counted()), confirmed=False
    ):
        return _waiting(common, item, files, FILED, "")
    try:
        with transaction.atomic():
            expense = save(form, formset, item_id, files)
            return RoadItem.objects.create(
                **common, state=RoadItem.TAKEN, taken_at=timezone.now(), expense=expense
            )
    except IntegrityError:
        # Taken in at the same moment (another round, or read in by hand).
        return None


def _take_in_welcome(common: dict, item: dict) -> RoadItem | None:
    """The answers of the welcome questions of a phone that began (step
    6e): they fill in the welcome questions here, on a new administration
    only (no name yet). Otherwise nothing changes: what you set here wins.
    Taken over either way, without a message."""
    from huismus.business.models import Settings

    fields = items.body(item)
    settings = Settings.load()
    filled = _new_administration(settings)
    if filled:
        apply_welcome(settings, fields)
    try:
        with transaction.atomic():
            return RoadItem.objects.create(
                **common,
                state=RoadItem.TAKEN,
                taken_at=timezone.now(),
                # For T08: "Ingevuld met je antwoorden uit de app." only then.
                detail=FILLED if filled else "",
            )
    except IntegrityError:
        return None


def _new_administration(settings) -> bool:
    """A computer that only just became the main device (design T06 to
    T08): no name yet and no customers or documents of its own. The
    phone's customers come after its answers (seq 0), so they don't
    count yet."""
    from huismus.overview import sample_data

    return not settings.business_name.strip() and sample_data.is_empty()


WELCOME_VAT = ("yes", "mixed", "kor", "other", "later")


def apply_welcome(settings, fields: dict) -> None:
    """The phone's answers in the settings, as Je werk saves them
    (overview.onboarding.WorkForm): the KOR with its suggested text."""
    from huismus.business import forms

    # The phone's answer as the answer to "Reken je btw op je facturen?";
    # "later" is none of them, and turns all three switches off as "yes".
    choice = {"mixed": forms.MIXED_VAT, "kor": forms.USES_KOR, "other": forms.NO_VAT_OTHER}

    name = str(fields.get("business_name") or "").strip()[:200]
    if name:
        settings.business_name = name
    vat = fields.get("vat")
    if vat in WELCOME_VAT:  # an unknown answer leaves the setting as it is
        forms.apply_vat_choice(settings, choice.get(vat, forms.CHARGES_VAT))
    if settings.kor_enabled and not settings.kor_text.strip():
        settings.kor_text = str(forms.DEFAULT_KOR_TEXT)
    for field in items.WELCOME_SHOWS:
        if isinstance(fields.get(field), bool):
            setattr(settings, field, fields[field])
    settings.save()


def welcome_from(letter: str) -> RoadItem | None:
    """The welcome item of this phone, once taken in (design T08)."""
    return RoadItem.objects.filter(letter=letter, kind=items.WELCOME).first()


def _take_in_other(common: dict, item: dict) -> RoadItem | None:
    """A customer, hours or a trip (step 5b), through its own form."""
    try:
        prepared = road_forms.form_data(item)
    except road_forms.Defer:
        return None
    if prepared.wait:
        return _waiting(common, item, [], *prepared.wait)
    form = road_forms.bound_form(item["kind"], prepared.data, prepared.customer)
    if not form.is_valid():
        from huismus.core import form_messages

        return _waiting(common, item, [], FORM, form_messages.as_text(form))
    try:
        with transaction.atomic():
            made = road_forms.save(form, item["id"])
            return RoadItem.objects.create(
                **common,
                state=RoadItem.TAKEN,
                taken_at=timezone.now(),
                **{road_forms.LINK[item["kind"]]: made},
            )
    except IntegrityError:
        return None


def _take_in_document(common: dict, item: dict, files) -> RoadItem | None:
    """An invoice, quote or mail (step 5c): exactly as it was, or waiting."""
    if item.get("kind") == items.MAIL_REQUEST:
        return _take_in_mail_request(common, item)
    try:
        with transaction.atomic():
            made = road_documents.make(item, files)
            return RoadItem.objects.create(
                **common,
                state=RoadItem.TAKEN,
                taken_at=timezone.now(),
                **{road_forms.LINK[item["kind"]]: made},
            )
    except road_forms.Defer:
        return None
    except road_documents.Wait as wait:
        return _waiting(common, item, files, wait.reason, wait.detail)
    except IntegrityError:
        return None


def _take_in_mail_request(common: dict, item: dict) -> RoadItem | None:
    """A mail a viewer without files asks for (step 6b). Taken in before it
    is sent: a mail can't be taken back, so a round that is cut off, or two
    at once, never send it twice; at worst it isn't sent, and the viewer
    shows no "Gemaild" and can mail again."""
    try:
        document, mailing = road_documents.mail_request(item)
    except road_forms.Defer:
        return None
    except road_documents.Wait as wait:
        return _waiting(common, item, [], wait.reason, wait.detail)
    try:
        with transaction.atomic():
            row = RoadItem.objects.create(**common, state=RoadItem.TAKEN, taken_at=timezone.now())
    except IntegrityError:
        return None
    from huismus.documents.mailing import send_document

    # send_document logs a failure on the EmailLog instead of raising; what
    # still raises (a bug) is logged, and the row stays taken.
    try:
        row.email = send_document(document, **mailing)
    except Exception:
        logger.exception("Mailopdracht %s niet verstuurd", row.item_id)
        return row
    row.save(update_fields=["email"])
    return row


def save(form, formset, item_id: str, files) -> Expense:
    """As Opslaan on the expense page (expenses.views.save_expense), with
    the item's id and its receipts."""
    from huismus.expenses.views import save_expense

    form.instance.onderweg_id = uuid.UUID(item_id)
    expense = save_expense(form, formset)
    attach(expense, files)
    return expense


def _made_at(item: dict):
    try:
        moment = datetime.fromisoformat(str(item.get("made_at")))
    except ValueError:
        return timezone.now()
    return moment if timezone.is_aware(moment) else timezone.make_aware(moment)


def _waiting(common: dict, item: dict, files, reason: str, detail: str) -> RoadItem | None:
    row = RoadItem(
        **common,
        state=RoadItem.WAITING,
        reason=reason,
        detail=detail[:2000],
        data=items.without_files(item),
    )
    if files:
        name, data = files[0]
        row.file = ContentFile(data, name=name)
    try:
        with transaction.atomic():
            row.save()
    except IntegrityError:
        return None
    logger.info("Item %s van %s wacht: %s", row.item_id, row.letter, reason)
    return row


def take_over(row: RoadItem, made) -> None:
    """Overnemen by hand (O08): what the item became is saved (an expense,
    customer, hours or trip); the row says so and lets go of its file."""
    row.state = RoadItem.TAKEN
    row.taken_at = timezone.now()
    setattr(row, road_forms.LINK[row.kind], made)
    row.reason = ""
    row.detail = ""
    row.data = {}
    if row.file:
        row.file.delete(save=False)
    row.save()


def _ready(row: RoadItem) -> bool:
    """Whether a row retry_waiting() looks at can go now."""
    if row.reason == NEWER:
        return not _newer(row.data)
    if row.reason == CUSTOMER_WAITING:
        ref = items.body(row.data).get("customer") or {}
        return road_forms.customer_of_the_road(ref) is not None
    if row.reason == road_documents.DOCUMENT_WAITING:
        return road_documents.document_ready(row)
    return False


def retry_waiting() -> None:
    """An item of a newer Huismus, once this one is updated; hours whose
    customer of the road waited, once he is in (every round, and right
    after Overnemen)."""
    for row in RoadItem.objects.filter(
        state=RoadItem.WAITING,
        reason__in=(NEWER, CUSTOMER_WAITING, road_documents.DOCUMENT_WAITING),
    ).order_by("letter", "seq"):
        item = dict(row.data)
        if not _ready(row):
            continue
        files = []
        if row.file:
            with row.file.open("rb") as file:
                files = [(row.file.name.rsplit("/", 1)[-1], file.read())]
        item["files"] = [
            {"name": name, "data": base64.b64encode(data).decode()} for name, data in files
        ]
        with transaction.atomic():
            # One step: the item never ends up neither waiting nor taken.
            row.delete()
            taken = take_in(item)
        if taken is not None and row.file:
            row.file.delete(save=False)


def take_in_store(store, identity: str) -> int:
    """Every viewer's new items in the store, in the order they were made.
    Also of a viewer that was unlinked: what it did before still comes in
    (product-owner agent 2026-12-01, K08). Returns how many it took in."""
    retry_waiting()
    count = 0
    for letter in Device.objects.exclude(letter=MAIN_LETTER).values_list("letter", flat=True):
        names = store.names(f"{letter}/{items.OUT}")
        found = sorted(
            filter(None, (items.parse_name(name) for name in names)), key=lambda n: n.seq
        )
        for name in found:
            if known(name.item_id):
                continue
            try:
                item = items.open_sealed(identity, store.get(name.path(letter), items.MAX_ITEM))
            except (items.ItemError, items.CopyError, CloudError) as error:
                # Half synced, or not ours: the next round looks again.
                logger.info("Item %s van %s nog niet te lezen: %s", name.item_id, letter, error)
                continue
            if item["id"] != name.item_id or item["letter"] != letter:
                logger.warning("Item %s van %s klopt niet met zijn naam", name.item_id, letter)
                continue
            if take_in(item) is not None:
                count += 1
    return count


def take_in_bundle(identity: str, data: bytes, letter: str) -> int:
    """A file a viewer kept (K08b), read in on its page (H15). ItemError
    when it isn't one, or of another device. Returns how many were new."""
    found_letter, found = items.open_bundle(identity, data)
    if found_letter != letter:
        raise items.WrongDevice(f"bestand van {found_letter}, niet van {letter}")
    count = 0
    for item in sorted(found, key=lambda entry: entry["seq"]):
        if item["letter"] != letter:
            continue
        if take_in(item) is not None:
            count += 1
    retry_waiting()
    return count


def waiting():
    return RoadItem.objects.filter(state=RoadItem.WAITING).order_by("made_at")


def taken_this_week(letter: str):
    since = timezone.now() - timedelta(days=7)
    return RoadItem.objects.filter(
        letter=letter, state=RoadItem.TAKEN, taken_at__gte=since
    ).order_by("-taken_at")
