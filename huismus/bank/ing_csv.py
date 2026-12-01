# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The CSV of Mijn ING, for a private account (#254): ING gives a private
account no CAMT.053 or MT940 (docs/bankafschriften.md).

Source: ING, "Kommagescheiden CSV Formaatbeschrijving", January 2026.
Fields between double quotes, separated by a semicolon; UTF-8, with or
without a BOM (product-owner agent 2026-12-01: no other separator or
encoding without a source). A header line names the columns; their order
is fixed but Huismus finds them by name (CLAUDE.md rule 6), in any case
(ING once wrote "MutatieSoort"). One file can hold several accounts, a
block of accounts in another currency (or a savings account) after its
own header. Per line:

- `Datum` as jjjjmmdd, `Af Bij` "Af" or "Bij", the amount without a sign
  in `Bedrag (EUR)` (`Bedrag` with `Valuta` for another currency or a
  savings account).
- `Mededelingen`: for a SEPA payment labelled parts, "Naam: … Omschrijving:
  … IBAN: … Kenmerk: …"; "Reden:" is only there for a reversal. Without
  labels (a card payment) the whole text is the description.
- `Saldo na mutatie`: the balance after the line, perhaps empty for old
  lines.
"""

import csv
import io
import re
from datetime import date, datetime

from .lines import (
    Statement,
    StatementBalance,
    StatementLine,
    StatementReadError,
    amount_to_cents,
    clean_iban,
    clean_text,
)

FORMAT = "ing_csv"

# Each need, with the names ING gives it in its headers (euro account,
# another currency, savings account). The first found is used.
_REQUIRED = {
    "date": ("Datum",),
    "account": ("Rekening",),
    "direction": ("Af Bij",),
    "amount": ("Bedrag (EUR)", "Bedrag"),
    "name": ("Naam / Omschrijving", "Naam", "Omschrijving"),
    "counterparty": ("Tegenrekening",),
    "text": ("Mededelingen",),
}
_OPTIONAL = {
    "currency": ("Valuta",),
    "kenmerk": ("Betalingskenmerk",),
    "balance": ("Saldo na mutatie",),
}
# Columns ING describes that Huismus doesn't need: not named as unknown.
_KNOWN_UNUSED = ("Code", "Mutatiesoort", "Tag", "Rekening naam")

# The labels of Mededelingen (ING, Bijlage 2). Longer names first, so
# "Incassant ID" is never read as a part of another label.
_LABELS = (
    "Machtiging ID",
    "Incassant ID",
    "Batch ID",
    "Omschrijving",
    "Referentie",
    "Rentedatum",
    "Kenmerk",
    "Reden",
    "Naam",
    "IBAN",
)
_LABEL = re.compile(r"(?:^|\s)(" + "|".join(_LABELS) + r"):\s*")


class MissingColumnError(StatementReadError):
    """An ING CSV without a column Huismus needs. `column` is the name
    as ING writes it, for the message to the user."""

    def __init__(self, column: str):
        super().__init__(f"column {column!r} missing")
        self.column = column


def _key(name: str) -> str:
    return re.sub(r"\s+", " ", name).strip().casefold()


# A header is ING's when it has at least four of these names and one that
# only ING uses: a CSV of another bank (Rabobank: Datum, Bedrag, Code) is
# no statement Huismus reads, but an ING file missing a column is one,
# with a clear error.
_ING_NAMES = {
    _key(n)
    for n in (
        "Datum",
        "Naam / Omschrijving",
        "Rekening",
        "Tegenrekening",
        "Code",
        "Af Bij",
        "Bedrag (EUR)",
        "Mutatiesoort",
        "Mededelingen",
        "Saldo na mutatie",
        "Tag",
    )
}
_ONLY_ING = {_key(n) for n in ("Af Bij", "Naam / Omschrijving", "Mutatiesoort", "Saldo na mutatie")}


class RowError(StatementReadError):
    """A line of the file with a date, amount or Af Bij Huismus can't
    read as ING writes it (often a file saved again by Excel). `line` is
    its number in the file, from 1, for the message to the user."""

    def __init__(self, line: int, what: str):
        super().__init__(f"line {line}: {what}")
        self.line = line


def _is_header(cells: list[str]) -> bool:
    keys = {_key(cell) for cell in cells}
    return len(keys & _ING_NAMES) >= 4 and bool(keys & _ONLY_ING)


def _decode(data: bytes) -> str | None:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None


def is_ing_csv(data: bytes) -> bool:
    # A header line is short; 64 KB is far more than ING's.
    first = _decode(data[:65536].lstrip(b"\xef\xbb\xbf \t\r\n").split(b"\n", 1)[0])
    if not first:
        return False
    return _is_header(next(csv.reader([first], delimiter=";"), []))


class _Columns:
    """Where each need is in one block, after its header line."""

    def __init__(self, cells: list[str]):
        place = {}
        for index, cell in enumerate(cells):
            place.setdefault(_key(cell), index)
        self.at = {}
        for need, names in (_REQUIRED | _OPTIONAL).items():
            for name in names:
                if _key(name) in place:
                    self.at[need] = place[_key(name)]
                    break
            else:
                if need in _REQUIRED:
                    raise MissingColumnError(names[0])
        used = set(self.at.values())
        known = {_key(n) for n in _KNOWN_UNUSED}
        self.unknown = [
            cell.strip()
            for index, cell in enumerate(cells)
            if index not in used and _key(cell) not in known and cell.strip()
        ]

    def get(self, row: list[str], need: str) -> str:
        index = self.at.get(need)
        if index is None or index >= len(row):
            return ""
        return row[index].strip()


def read(data: bytes) -> Statement:
    text = _decode(data)
    if text is None:
        raise StatementReadError("not UTF-8")
    statement = Statement(format=FORMAT)
    columns = None
    # Per account, every line with its balance, as ING sorts them: newest
    # first. Reversals too: they are in the balance.
    per_account: dict[str, list[tuple[date, int, str]]] = {}
    reader = csv.reader(io.StringIO(text), delimiter=";")
    for row in reader:
        if not any(cell.strip() for cell in row):
            continue
        if _is_header(row):
            columns = _Columns(row)
            for name in columns.unknown:
                if name not in statement.unknown_columns:
                    statement.unknown_columns.append(name)
            continue
        if columns is None:
            raise StatementReadError("not an ING CSV")
        try:
            _read_row(row, columns, statement, per_account)
        except StatementReadError as exc:
            raise RowError(reader.line_num, str(exc)) from exc
    statement.balances = [
        balance
        for account, rows in per_account.items()
        if (balance := _balance(account, rows)) is not None
    ]
    return statement


def _read_row(row, columns, statement, per_account):
    account = clean_iban(columns.get(row, "account"))
    booked_on = _date(columns.get(row, "date"))
    direction = columns.get(row, "direction").casefold()
    if direction not in ("af", "bij"):
        raise StatementReadError(f"Af Bij {direction!r}")
    # The amount has no sign in euros; one in another currency may have a
    # minus. "Af Bij" says which way it went.
    cents = abs(_cents(columns.get(row, "amount")))
    if direction == "af":
        cents = -cents
    currency = columns.get(row, "currency").upper() or "EUR"
    if currency != "EUR":
        statement.other_currency += 1
        return
    statement.accounts.add(account)
    per_account.setdefault(account, []).append((booked_on, cents, columns.get(row, "balance")))
    info = _labelled(columns.get(row, "text"))
    if "Reden" in info:
        # A reversal (a debit that came back): no customer paying and no
        # expense. Left out (lines.py).
        return
    if info:
        description = info.get("Omschrijving", "")
    else:
        description = columns.get(row, "text")
    statement.lines.append(
        StatementLine(
            account_iban=account,
            booked_on=booked_on,
            amount_cents=cents,
            counterparty_name=clean_text(columns.get(row, "name")),
            counterparty_iban=clean_iban(columns.get(row, "counterparty") or info.get("IBAN", "")),
            description=clean_text(description),
            reference=(info.get("Kenmerk", "") or columns.get(row, "kenmerk")).replace(" ", ""),
        )
    )


def _labelled(text: str) -> dict[str, str]:
    found = list(_LABEL.finditer(text))
    values = {}
    for index, match in enumerate(found):
        end = found[index + 1].start() if index + 1 < len(found) else len(text)
        values.setdefault(match.group(1), clean_text(text[match.end() : end]))
    return values


def _cents(text: str) -> int:
    """ING's amount: digits, a decimal comma and two decimals, perhaps a
    minus. A point (1.210,00, or 1210.00 after Excel) is refused: never
    guessed whether it is a thousands or a decimal separator."""
    if not re.fullmatch(r"-?\d+(,\d{1,2})?", text):
        raise StatementReadError(f"amount {text!r}")
    return amount_to_cents(text)


def _date(text: str) -> date:
    try:
        return datetime.strptime(text, "%Y%m%d").date()
    except ValueError as exc:
        raise StatementReadError(f"date {text!r}") from exc


def _balance(account: str, rows: list[tuple[date, int, str]]) -> StatementBalance | None:
    """What the account held before the oldest line and after the newest,
    following the lines in time (product-owner agent 2026-12-01). ING puts
    the newest first (its CSV description); a file the other way round is
    followed from the top. Only when ING gives a balance after every line
    and each one is the one before plus the line, to the cent. Otherwise
    none: Huismus never makes up a balance the bank didn't write (SPEC.md,
    M29)."""
    if not rows or any(not balance for _, _, balance in rows):
        return None
    for in_time in (list(reversed(rows)), rows):
        days = [day for day, _, _ in in_time]
        if days == sorted(days) and (balance := _chain(account, in_time)) is not None:
            return balance
    return None


def _chain(account: str, in_time: list[tuple[date, int, str]]) -> StatementBalance | None:
    try:
        after = [_cents(balance) for _, _, balance in in_time]
    except StatementReadError:
        return None
    for previous, (_, cents, _), current in zip(after, in_time[1:], after[1:], strict=False):
        if previous + cents != current:
            return None
    return StatementBalance(
        account_iban=account,
        opening_on=in_time[0][0],
        opening_cents=after[0] - in_time[0][1],
        closing_on=in_time[-1][0],
        closing_cents=after[-1],
    )
