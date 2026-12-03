# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The open age format (https://age-encryption.org/v1), for the app on
iPhone and iPad (issue #74, step 6a).

Huismus encrypts backups and the copy for other devices in the age format,
with pyrage. pyrage has no version for iOS (docs/plannen/74-synchroniseren.md,
"Uitkomst van de proef"), so the app uses this instead: the same format,
written with hashlib.scrypt and the `cryptography` package (X25519,
ChaCha20-Poly1305, HKDF). Desktop and Docker keep pyrage; which one runs is
decided in one place (huismus.core.encryption). tests/core/test_age.py checks
both ways against pyrage.

Two kinds of keys, as in age itself:

- a passphrase (the recovery code): one `scrypt` stanza;
- an X25519 key pair: "AGE-SECRET-KEY-1…" to decrypt, "age1…" to encrypt.

The format, in short. A header of text lines:

    age-encryption.org/v1
    -> X25519 <ephemeral share>       one stanza per recipient: the file
    <wrapped file key>                key, encrypted for that recipient
    --- <HMAC of the header>

then a 16-byte nonce and the payload in chunks of 64 KiB, each sealed with
ChaCha20-Poly1305; the last chunk says it is the last, so a file cut short
at a chunk boundary is refused too. Base64 is without padding, and every
check here refuses rather than guesses: anything off is an AgeError.
"""

import base64
import hashlib
import hmac
import os
import re

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

VERSION_LINE = b"age-encryption.org/v1"
CHUNK = 64 * 1024
TAG = 16
FILE_KEY_SIZE = 16
NONCE_SIZE = 16
ZERO_NONCE = bytes(12)
COLUMNS = 64
# What this module writes. pyrage picks its own by the speed of the
# computer (19 on a cloud server, 2026-12-03); what may be opened is
# encryption.MAX_WORK_FACTOR, which passes it in.
WORK_FACTOR = 18
SCRYPT_LABEL = b"age-encryption.org/v1/scrypt"
X25519_LABEL = b"age-encryption.org/v1/X25519"
SECRET_PREFIX = "age-secret-key-"
PUBLIC_PREFIX = "age"
# A header longer than this is not one Huismus wrote: read no further.
MAX_HEADER = 16 * 1024
_ARGUMENT = re.compile(rb"^[\x21-\x7e]+$")


class AgeError(ValueError):
    """Not an age file, the wrong key or code, or damaged on the way."""


# -- Keys ------------------------------------------------------------------


def generate_identity() -> str:
    """A new X25519 key, as "AGE-SECRET-KEY-1…"."""
    secret = X25519PrivateKey.generate().private_bytes(
        serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption()
    )
    return _bech32_encode(SECRET_PREFIX, secret).upper()


def to_recipient(identity: str) -> str:
    """The public "age1…" that goes with an identity."""
    public = _private_key(identity).public_key()
    return _bech32_encode(PUBLIC_PREFIX, _raw_public(public))


def _private_key(identity: str) -> X25519PrivateKey:
    secret = _bech32_decode(SECRET_PREFIX, identity.strip().lower())
    return X25519PrivateKey.from_private_bytes(secret)


def _public_key(recipient: str) -> bytes:
    text = recipient.strip()
    # Bech32 is one case or the other: "AGE1…" is the same key.
    return _bech32_decode(PUBLIC_PREFIX, text.lower() if text.isupper() else text)


def _exchange(key: X25519PrivateKey, public: bytes) -> bytes:
    """The shared secret; cryptography refuses a low-order point (all zeros)
    with a bare ValueError, which a hostile file could ask for."""
    try:
        shared = key.exchange(X25519PublicKey.from_public_bytes(public))
    except ValueError as error:
        raise AgeError("damaged X25519 stanza") from error
    if shared == bytes(32):
        raise AgeError("damaged X25519 stanza")
    return shared


def _raw_public(key: X25519PublicKey) -> bytes:
    return key.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)


# -- Encrypting ------------------------------------------------------------


def encrypt_with_passphrase(data: bytes, passphrase: str, *, work_factor=WORK_FACTOR) -> bytes:
    file_key = os.urandom(FILE_KEY_SIZE)
    salt = os.urandom(16)
    key = _scrypt(passphrase, salt, work_factor)
    body = ChaCha20Poly1305(key).encrypt(ZERO_NONCE, file_key, None)
    stanza = (b"scrypt", [_b64encode(salt), str(work_factor).encode()], body)
    return _seal(file_key, [stanza], data)


def encrypt_to(data: bytes, recipients: list[str]) -> bytes:
    if not recipients:
        raise AgeError("no recipients")
    file_key = os.urandom(FILE_KEY_SIZE)
    stanzas = []
    for recipient in recipients:
        public = _public_key(recipient)
        ephemeral = X25519PrivateKey.generate()
        share = _raw_public(ephemeral.public_key())
        shared = _exchange(ephemeral, public)
        key = _hkdf(shared, share + public, X25519_LABEL)
        body = ChaCha20Poly1305(key).encrypt(ZERO_NONCE, file_key, None)
        stanzas.append((b"X25519", [_b64encode(share)], body))
    return _seal(file_key, stanzas, data)


def _seal(file_key: bytes, stanzas, data: bytes) -> bytes:
    lines = [VERSION_LINE]
    for kind, arguments, body in stanzas:
        lines.append(b" ".join([b"->", kind, *arguments]))
        encoded = _b64encode(body)
        # The last line of a body is always shorter than 64 columns, if
        # need be empty: that is how a reader knows the body ended.
        lines += [encoded[i : i + COLUMNS] for i in range(0, len(encoded), COLUMNS)]
        if len(encoded) % COLUMNS == 0:
            lines.append(b"")
    header = b"\n".join(lines) + b"\n---"
    mac = hmac.new(_hkdf(file_key, b"", b"header"), header, hashlib.sha256).digest()
    nonce = os.urandom(NONCE_SIZE)
    aead = ChaCha20Poly1305(_hkdf(file_key, nonce, b"payload"))
    chunks = [data[i : i + CHUNK] for i in range(0, len(data), CHUNK)] or [b""]
    sealed = [
        aead.encrypt(_chunk_nonce(index, index == len(chunks) - 1), chunk, None)
        for index, chunk in enumerate(chunks)
    ]
    return header + b" " + _b64encode(mac) + b"\n" + nonce + b"".join(sealed)


# -- Decrypting ------------------------------------------------------------


def decrypt_with_passphrase(data: bytes, passphrase: str, *, max_work_factor: int) -> bytes:
    header, mac, stanzas, payload = _parse(data)
    if len(stanzas) != 1 or stanzas[0][0] != b"scrypt":
        # The spec: a scrypt stanza is always the only one.
        raise AgeError("not encrypted with a passphrase")
    _, arguments, body = stanzas[0]
    if len(arguments) != 2 or not re.fullmatch(rb"[1-9][0-9]?", arguments[1]):
        raise AgeError("damaged scrypt stanza")
    salt = _b64decode(arguments[0])
    work_factor = int(arguments[1])
    if len(salt) != 16 or len(body) != FILE_KEY_SIZE + TAG:
        raise AgeError("damaged scrypt stanza")
    if work_factor > max_work_factor:
        raise AgeError("asks too much work to open")
    try:
        file_key = ChaCha20Poly1305(_scrypt(passphrase, salt, work_factor)).decrypt(
            ZERO_NONCE, body, None
        )
    except InvalidTag as error:
        raise AgeError("wrong passphrase") from error
    return _open(file_key, header, mac, payload)


def decrypt_with(data: bytes, identities: list[str]) -> bytes:
    header, mac, stanzas, payload = _parse(data)
    if any(kind == b"scrypt" for kind, _, _ in stanzas):
        raise AgeError("encrypted with a passphrase")
    keys = [_private_key(identity) for identity in identities]
    for kind, arguments, body in stanzas:
        if kind != b"X25519":
            continue
        if len(arguments) != 1 or len(body) != FILE_KEY_SIZE + TAG:
            raise AgeError("damaged X25519 stanza")
        share = _b64decode(arguments[0])
        if len(share) != 32:
            raise AgeError("damaged X25519 stanza")
        for key in keys:
            shared = _exchange(key, share)
            wrap = _hkdf(shared, share + _raw_public(key.public_key()), X25519_LABEL)
            try:
                file_key = ChaCha20Poly1305(wrap).decrypt(ZERO_NONCE, body, None)
            except InvalidTag:
                continue
            return _open(file_key, header, mac, payload)
    raise AgeError("no matching key")


def _parse(data: bytes):
    """(header as the MAC covers it, mac, stanzas, payload)."""
    end = data.find(b"\n---", 0, MAX_HEADER)
    if not data.startswith(VERSION_LINE + b"\n") or end < 0:
        raise AgeError("not an age file")
    mac_end = data.find(b"\n", end + 4)
    if mac_end < 0 or data[end + 4 : end + 5] != b" ":
        raise AgeError("damaged header")
    header = data[: end + 4]
    mac = _b64decode(data[end + 5 : mac_end])
    if len(mac) != 32:
        raise AgeError("damaged header")
    lines = data[len(VERSION_LINE) + 1 : end + 1].split(b"\n")[:-1]
    stanzas = []
    index = 0
    while index < len(lines):
        parts = lines[index].split(b" ")
        if parts[0] != b"->" or len(parts) < 2 or not all(_ARGUMENT.match(p) for p in parts[1:]):
            raise AgeError("damaged header")
        index += 1
        encoded = b""
        while True:
            if index >= len(lines):
                raise AgeError("damaged header")
            line = lines[index]
            index += 1
            if len(line) > COLUMNS:
                raise AgeError("damaged header")
            encoded += line
            if len(line) < COLUMNS:
                break
        stanzas.append((parts[1], parts[2:], _b64decode(encoded)))
    if not stanzas:
        raise AgeError("damaged header")
    return header, mac, stanzas, data[mac_end + 1 :]


def _open(file_key: bytes, header: bytes, mac: bytes, payload: bytes) -> bytes:
    expected = hmac.new(_hkdf(file_key, b"", b"header"), header, hashlib.sha256).digest()
    if not hmac.compare_digest(expected, mac):
        raise AgeError("damaged header")
    if len(payload) < NONCE_SIZE + TAG:
        raise AgeError("cut short")
    nonce, sealed = payload[:NONCE_SIZE], payload[NONCE_SIZE:]
    aead = ChaCha20Poly1305(_hkdf(file_key, nonce, b"payload"))
    out = bytearray()
    index = 0
    position = 0
    while True:
        chunk = sealed[position : position + CHUNK + TAG]
        position += len(chunk)
        last = position >= len(sealed)
        if len(chunk) < TAG:
            raise AgeError("chunk shorter than its tag")
        if last and index > 0 and len(chunk) == TAG:
            # Only an empty file ends in an empty chunk; any other file
            # whose last chunk is empty was cut and patched.
            raise AgeError("empty last chunk")
        try:
            out += aead.decrypt(_chunk_nonce(index, last), chunk, None)
        except InvalidTag as error:
            raise AgeError("damaged payload") from error
        if last:
            return bytes(out)
        index += 1


# -- Helpers ---------------------------------------------------------------


def _chunk_nonce(index: int, last: bool) -> bytes:
    return index.to_bytes(11, "big") + (b"\x01" if last else b"\x00")


def _hkdf(key: bytes, salt: bytes, info: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=salt, info=info).derive(key)


def _scrypt(passphrase: str, salt: bytes, work_factor: int) -> bytes:
    n = 2**work_factor
    return hashlib.scrypt(
        passphrase.encode(),
        salt=SCRYPT_LABEL + salt,
        n=n,
        r=8,
        p=1,
        maxmem=128 * 8 * n + 1024 * 1024,
        dklen=32,
    )


def _b64encode(data: bytes) -> bytes:
    return base64.b64encode(data).rstrip(b"=")


def _b64decode(text: bytes) -> bytes:
    """Base64 without padding, and only the one way to write each value."""
    if isinstance(text, str):
        text = text.encode()
    if b"=" in text or len(text) % 4 == 1:
        raise AgeError("damaged base64")
    try:
        value = base64.b64decode(text + b"=" * (-len(text) % 4), validate=True)
    except ValueError as error:
        raise AgeError("damaged base64") from error
    if _b64encode(value) != text:
        raise AgeError("damaged base64")
    return value


# Bech32 (BIP 173), how age writes its keys.
_CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"


def _polymod(values) -> int:
    """The BIP 173 checksum; the five numbers are the standard's."""
    generator = (0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3)
    check = 1
    for value in values:
        top = check >> 25
        check = ((check & 0x1FFFFFF) << 5) ^ value
        for i in range(5):
            check ^= generator[i] if (top >> i) & 1 else 0
    return check


def _expand(hrp: str) -> list[int]:
    return [ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp]


def _convert(data, source: int, target: int, pad: bool) -> list[int]:
    """Regroups bits: bytes into 5-bit letters (pad) and back (not pad),
    as BIP 173's convertbits."""
    accumulator = bits = 0
    out = []
    for value in data:
        accumulator = (accumulator << source) | value
        bits += source
        while bits >= target:
            bits -= target
            out.append((accumulator >> bits) & ((1 << target) - 1))
    left_over = (accumulator << (target - bits)) & ((1 << target) - 1)
    if pad:
        if bits:
            out.append(left_over)
        return out
    # Back to bytes: what is left must be the padding the writer added,
    # fewer bits than one letter, and all zero.
    if bits >= source:
        raise AgeError("damaged key: too many letters")
    if left_over:
        raise AgeError("damaged key: padding not zero")
    return out


def _bech32_encode(hrp: str, data: bytes) -> str:
    values = _convert(data, 8, 5, True)
    polymod = _polymod(_expand(hrp) + values + [0] * 6) ^ 1
    checksum = [(polymod >> 5 * (5 - i)) & 31 for i in range(6)]
    return hrp + "1" + "".join(_CHARSET[v] for v in values + checksum)


def _bech32_decode(hrp: str, text: str) -> bytes:
    if text != text.lower() or not text.startswith(hrp + "1"):
        raise AgeError("not an age key")
    try:
        values = [_CHARSET.index(c) for c in text[len(hrp) + 1 :]]
    except ValueError as error:
        raise AgeError("not an age key") from error
    if len(values) < 6 or _polymod(_expand(hrp) + values) != 1:
        raise AgeError("not an age key")
    data = bytes(_convert(values[:-6], 5, 8, False))
    if len(data) != 32:
        raise AgeError("not an age key")
    return data
