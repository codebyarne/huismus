# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The age format without pyrage (huismus/core/age.py, issue #74 step 6a):
what it writes, pyrage reads, and the other way round, for the recovery
code and for the key of the copy; anything damaged or wrong is refused."""

import pyrage
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pyrage import passphrase, x25519

from huismus.core import age, cloud_backups, encryption
from huismus.devices import copy

CODE = "K7QM8XWR3HTPV9CN4FJD2BYE"  # fictional recovery code
# Empty, one byte, around the 64 KiB chunk, and a few chunks.
SIZES = [0, 1, 65535, 65536, 65537, 3 * 65536, 200_000]
FAST = 10  # scrypt work factor for tests; ours writes 18, pyrage picks by speed


def _data(size: int) -> bytes:
    return bytes(i % 251 for i in range(size))


@pytest.mark.parametrize("size", SIZES)
def test_pyrage_reads_what_we_write_with_a_code(size):
    sealed = age.encrypt_with_passphrase(_data(size), CODE, work_factor=FAST)
    assert passphrase.decrypt(sealed, CODE) == _data(size)


@pytest.mark.parametrize("size", [0, 65536, 65537])
def test_we_read_what_pyrage_writes_with_a_code(size):
    sealed = passphrase.encrypt(_data(size), CODE)
    assert age.decrypt_with_passphrase(sealed, CODE, max_work_factor=20) == _data(size)


def test_we_write_work_factor_18():
    sealed = age.encrypt_with_passphrase(b"x", CODE)
    assert b"\n-> scrypt " in sealed and sealed.split(b"\n")[1].endswith(b" 18")


@pytest.mark.parametrize("size", SIZES)
def test_pyrage_reads_what_we_write_to_a_key(size):
    identity = x25519.Identity.generate()
    sealed = age.encrypt_to(_data(size), [str(identity.to_public())])
    assert pyrage.decrypt(sealed, [identity]) == _data(size)


@pytest.mark.parametrize("size", SIZES)
def test_we_read_what_pyrage_writes_to_a_key(size):
    identity = x25519.Identity.generate()
    sealed = pyrage.encrypt(_data(size), [identity.to_public()])
    assert age.decrypt_with(sealed, [str(identity)]) == _data(size)


def test_a_recipient_in_capitals_is_the_same_key():
    identity = age.generate_identity()
    sealed = age.encrypt_to(b"x", [age.to_recipient(identity).upper()])
    assert age.decrypt_with(sealed, [identity]) == b"x"


def test_a_share_of_zeros_is_refused():
    """A hostile file can name a low-order point; the shared secret is zero."""
    identity = age.generate_identity()
    sealed = age.encrypt_to(b"x", [age.to_recipient(identity)])
    lines = sealed.split(b"\n")
    lines[1] = b"-> X25519 " + age._b64encode(bytes(32))
    with pytest.raises(age.AgeError):
        age.decrypt_with(b"\n".join(lines), [identity])


def test_keys_are_the_same_strings_as_pyrage():
    theirs = x25519.Identity.generate()
    assert age.to_recipient(str(theirs)) == str(theirs.to_public())
    ours = age.generate_identity()
    assert ours.startswith("AGE-SECRET-KEY-1")
    assert str(x25519.Identity.from_str(ours).to_public()) == age.to_recipient(ours)


def test_one_of_several_recipients_is_enough():
    first, second = age.generate_identity(), age.generate_identity()
    sealed = age.encrypt_to(b"factuur", [age.to_recipient(first), age.to_recipient(second)])
    assert age.decrypt_with(sealed, [second]) == b"factuur"
    assert pyrage.decrypt(sealed, [x25519.Identity.from_str(first)]) == b"factuur"


@settings(max_examples=40, deadline=None)
@given(st.binary(max_size=3 * 65536 + 10))
def test_round_trip_any_content(data):
    identity = age.generate_identity()
    assert age.decrypt_with(age.encrypt_to(data, [age.to_recipient(identity)]), [identity]) == data


# -- Refusing --------------------------------------------------------------


def test_a_wrong_code_is_refused():
    sealed = age.encrypt_with_passphrase(b"x", CODE, work_factor=FAST)
    with pytest.raises(age.AgeError):
        age.decrypt_with_passphrase(sealed, "VERKEERDE-CODE", max_work_factor=FAST)


def test_a_wrong_key_is_refused():
    sealed = age.encrypt_to(b"x", [age.to_recipient(age.generate_identity())])
    with pytest.raises(age.AgeError):
        age.decrypt_with(sealed, [age.generate_identity()])


def test_a_code_file_is_not_opened_with_a_key_and_the_other_way_round():
    with pytest.raises(age.AgeError):
        age.decrypt_with(
            age.encrypt_with_passphrase(b"x", CODE, work_factor=FAST), [age.generate_identity()]
        )
    with pytest.raises(age.AgeError):
        age.decrypt_with_passphrase(
            age.encrypt_to(b"x", [age.to_recipient(age.generate_identity())]),
            CODE,
            max_work_factor=FAST,
        )


def test_too_much_work_is_refused_before_any_work():
    sealed = age.encrypt_with_passphrase(b"x", CODE, work_factor=FAST)
    with pytest.raises(age.AgeError, match="too much work"):
        age.decrypt_with_passphrase(sealed, CODE, max_work_factor=FAST - 1)


@pytest.mark.parametrize(
    "data",
    [b"", b"geen age", b"age-encryption.org/v1\n", b"age-encryption.org/v1\n--- AAAA\n"],
)
def test_not_an_age_file(data):
    with pytest.raises(age.AgeError):
        age.decrypt_with_passphrase(data, CODE, max_work_factor=FAST)


def _two_chunks(identity):
    return age.encrypt_to(_data(65536 + 100), [age.to_recipient(identity)])


def _flip(data: bytes, index: int) -> bytes:
    return data[:index] + bytes([data[index] ^ 1]) + data[index + 1 :]


@pytest.mark.parametrize(
    "damage",
    [
        pytest.param(lambda d: _flip(d, d.index(b"X25519") + 10), id="stanza"),
        pytest.param(lambda d: _flip(d, d.index(b"\n--- ") + 8), id="mac"),
        pytest.param(lambda d: _flip(d, len(d) - 20), id="last chunk"),
        pytest.param(lambda d: _flip(d, d.index(b"\n--- ") + 60), id="first chunk"),
        pytest.param(lambda d: d[:-1], id="one byte short"),
        pytest.param(lambda d: d[: len(d) - 100 - 16], id="cut at a chunk"),
        pytest.param(lambda d: d + b"\x00" * 16, id="extra bytes"),
        pytest.param(lambda d: d.replace(b"\n--- ", b"\n---  ", 1), id="header spacing"),
    ],
)
def test_damage_is_refused(damage):
    identity = age.generate_identity()
    sealed = _two_chunks(identity)
    assert age.decrypt_with(sealed, [identity])
    with pytest.raises(age.AgeError):
        age.decrypt_with(damage(sealed), [identity])


def test_an_empty_last_chunk_after_a_full_one_is_refused():
    """Only an empty file ends in an empty chunk; anything else was cut."""
    from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305

    identity = age.generate_identity()
    sealed = age.encrypt_to(_data(65536), [age.to_recipient(identity)])
    # Rebuild the payload by hand: the full chunk not last, then an empty last one.
    real = age.decrypt_with(sealed, [identity])
    assert real == _data(65536)
    header_end = sealed.index(b"\n", sealed.index(b"\n--- ") + 1) + 1
    nonce = sealed[header_end : header_end + 16]
    file_key = _file_key(sealed, identity)
    aead = ChaCha20Poly1305(age._hkdf(file_key, nonce, b"payload"))
    payload = aead.encrypt(age._chunk_nonce(0, False), real, None)
    payload += aead.encrypt(age._chunk_nonce(1, True), b"", None)
    with pytest.raises(age.AgeError):
        age.decrypt_with(sealed[:header_end] + nonce + payload, [identity])


def _file_key(sealed, identity):
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PublicKey
    from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305

    _, _, stanzas, _ = age._parse(sealed)
    _, arguments, body = stanzas[0]
    share = age._b64decode(arguments[0])
    key = age._private_key(identity)
    shared = key.exchange(X25519PublicKey.from_public_bytes(share))
    wrap = age._hkdf(shared, share + age._raw_public(key.public_key()), age.X25519_LABEL)
    return ChaCha20Poly1305(wrap).decrypt(age.ZERO_NONCE, body, None)


def test_a_scrypt_stanza_must_be_the_only_one():
    sealed = age.encrypt_with_passphrase(b"x", CODE, work_factor=FAST)
    lines = sealed.split(b"\n")
    # A second stanza before "---": the MAC no longer matches either, but
    # the refusal comes first.
    forged = b"\n".join(lines[:3] + [b"-> X25519 abc", b""] + lines[3:])
    with pytest.raises(age.AgeError, match="passphrase"):
        age.decrypt_with_passphrase(forged, CODE, max_work_factor=FAST)


@pytest.mark.parametrize(
    "key",
    ["", "age1", "AGE-SECRET-KEY-1", "AGE-SECRET-KEY-1QQQQ", "not a key at all"],
)
def test_a_damaged_key_is_refused(key):
    with pytest.raises(age.AgeError):
        age.to_recipient(key)


def test_a_key_with_one_letter_changed_is_refused():
    identity = age.generate_identity()
    changed = identity[:-1] + ("Q" if identity[-1] != "Q" else "P")
    with pytest.raises(age.AgeError):
        age.to_recipient(changed)


# -- Through Huismus, with the app's setting --------------------------------


@pytest.fixture
def own_age(settings):
    settings.HUISMUS_OWN_AGE = True


def test_a_backup_from_the_desktop_opens_in_the_app(settings):
    settings.HUISMUS_OWN_AGE = False
    sealed = cloud_backups.encrypt(b"back-up", CODE)
    settings.HUISMUS_OWN_AGE = True
    assert cloud_backups.decrypt(sealed, CODE) == b"back-up"
    with pytest.raises(cloud_backups.CodeError):
        cloud_backups.decrypt(sealed, "VERKEERDE-CODE")


def test_what_the_app_encrypts_with_the_code_opens_on_the_desktop(own_age):
    sealed = cloud_backups.encrypt(b"manifest", CODE)
    assert passphrase.decrypt(sealed, CODE) == b"manifest"


def test_the_copy_and_items_work_both_ways(settings):
    settings.HUISMUS_OWN_AGE = False
    identity = copy.new_identity()
    from_desktop = copy.encrypt_for(identity, b"database")
    settings.HUISMUS_OWN_AGE = True
    assert copy.decrypt_with(identity, from_desktop) == b"database"
    from_app = copy.encrypt_for(identity, b"uitgave van onderweg")
    with pytest.raises(copy.CopyError):
        copy.decrypt_with(age.generate_identity(), from_app)
    settings.HUISMUS_OWN_AGE = False
    assert copy.decrypt_with(identity, from_app) == b"uitgave van onderweg"


def test_docker_and_the_desktop_use_pyrage(settings, monkeypatch):
    """Without the app's setting, Huismus never runs the own code."""
    settings.HUISMUS_OWN_AGE = False

    def refuse(*args, **kwargs):
        raise AssertionError("own age code used without the setting")

    for name in ("encrypt_with_passphrase", "decrypt_with_passphrase", "encrypt_to"):
        monkeypatch.setattr(age, name, refuse)
    identity = encryption.new_identity()
    assert encryption.decrypt_with(identity, encryption.encrypt_for(identity, b"x")) == b"x"


@pytest.mark.parametrize("own", [False, True])
def test_a_backup_asking_too_much_work_is_refused_before_any_work(settings, own):
    """Anyone who can write to the cloud folder could put such a file there."""
    settings.HUISMUS_OWN_AGE = own
    sealed = age.encrypt_with_passphrase(b"x", CODE, work_factor=FAST)
    lines = sealed.split(b"\n")
    lines[1] = lines[1].rsplit(b" ", 1)[0] + b" 21"
    with pytest.raises(cloud_backups.CodeError):
        cloud_backups.decrypt(b"\n".join(lines), CODE)
