# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Encrypting in the age format: the one place that picks how.

Desktop and Docker use pyrage. The app for iPhone and iPad has no pyrage
(issue #74, step 6a) and sets HUISMUS_OWN_AGE, so Huismus uses
huismus.core.age, which writes and reads the same files. It is a setting of
the app on purpose, not what happens when pyrage fails to import: Docker or
the desktop app never quietly falls back to the other code (product-owner
agent, 2026-12-03, point E). Everything else in Huismus calls these
functions and catches EncryptionError, whichever one runs.
"""

import re

from django.conf import settings

# The highest scrypt work factor (log2 N) Huismus opens. pyrage picks one
# by the speed of the computer that writes (19 on a cloud server); 20 asks
# about 1 GiB and some seconds. A file with more would take minutes or
# gigabytes, and anyone who can write to the cloud folder could put one
# there (issue #74). core.cloud_backups checks it before any work.
MAX_WORK_FACTOR = 20
_SCRYPT_STANZA = re.compile(rb"^-> scrypt \S+ (\d+)$", re.M)


class EncryptionError(ValueError):
    """The wrong code or key, not an age file, or damaged."""


def _own() -> bool:
    # Each function below imports pyrage or age itself, not this module at
    # the top: pyrage isn't there on iOS, and cryptography (for age) isn't in
    # Docker or the desktop apps.
    return getattr(settings, "HUISMUS_OWN_AGE", False)


def encrypt_with_code(data: bytes, code: str) -> bytes:
    if _own():
        from . import age

        return age.encrypt_with_passphrase(data, code)
    from pyrage import passphrase

    return passphrase.encrypt(data, code)


def asks_too_much_work(data: bytes) -> bool:
    """An age file whose scrypt asks more than MAX_WORK_FACTOR. Only the
    header is read, before any work is done."""
    header = data[: data.find(b"\n---") if b"\n---" in data[:4096] else 4096]
    return any(int(m[1]) > MAX_WORK_FACTOR for m in _SCRYPT_STANZA.finditer(header))


def decrypt_with_code(data: bytes, code: str) -> bytes:
    if asks_too_much_work(data):
        raise EncryptionError("asks too much work to open")
    if _own():
        from . import age

        try:
            return age.decrypt_with_passphrase(data, code, max_work_factor=MAX_WORK_FACTOR)
        except age.AgeError as error:
            raise EncryptionError(str(error)) from error
    import pyrage
    from pyrage import passphrase

    try:
        return passphrase.decrypt(data, code)
    except pyrage.DecryptError as error:
        raise EncryptionError(str(error)) from error


def new_identity() -> str:
    if _own():
        from . import age

        return age.generate_identity()
    from pyrage import x25519

    return str(x25519.Identity.generate())


def encrypt_for(identity: str, data: bytes) -> bytes:
    """Encrypted to the public half of `identity`."""
    if _own():
        from . import age

        try:
            return age.encrypt_to(data, [age.to_recipient(identity)])
        except age.AgeError as error:
            raise EncryptionError(str(error)) from error
    import pyrage
    from pyrage import x25519

    try:
        recipient = x25519.Identity.from_str(identity).to_public()
    except ValueError as error:
        raise EncryptionError(str(error)) from error
    return pyrage.encrypt(data, [recipient])


def decrypt_with(identity: str, data: bytes) -> bytes:
    if _own():
        from . import age

        try:
            return age.decrypt_with(data, [identity])
        except age.AgeError as error:
            raise EncryptionError(str(error)) from error
    import pyrage
    from pyrage import x25519

    try:
        return pyrage.decrypt(data, [x25519.Identity.from_str(identity)])
    except (pyrage.DecryptError, ValueError) as error:
        raise EncryptionError(str(error)) from error
