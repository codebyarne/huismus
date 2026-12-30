# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Mail that is on its way. The EmailLog is written only after the mail
server answered; until then the last invoice must not be deleted under the
mail (documents.deleting, #499).

In memory: Huismus runs in one process (gunicorn.conf.py), like the gate of
a restore (core.maintenance).
"""

import threading
from collections import Counter
from contextlib import contextmanager

from .models import Document

_lock = threading.Lock()
_mailing: Counter[int] = Counter()


@contextmanager
def being_mailed(document):
    """Around sending and logging. Document.DoesNotExist, before anything is
    sent, when the document was deleted just before."""
    with _lock:
        _mailing[document.pk] += 1
    try:
        Document.objects.only("pk").get(pk=document.pk)
        yield
    finally:
        with _lock:
            _mailing[document.pk] -= 1


@contextmanager
def no_new_mail():
    """While deleting: a mail that starts now waits, and then finds the
    document gone. Yields whether a document is being mailed already."""
    with _lock:
        yield lambda document: _mailing[document.pk] > 0
