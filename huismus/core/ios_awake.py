# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Keeping the app for iPhone and iPad going while the first copy comes in
(issue #74, step 6d; TestFlight).

A first copy of a hundred receipts takes a while, and stopped when the
iPhone locked itself or the user went to another app. While it runs, the
app keeps the screen on (as a navigation app does) and asks iOS for the
little time it gives an app that goes to the background (about half a
minute). Longer in the background iOS doesn't allow an app like this; what
is in stays in, and the next start goes on (devices.copy.fetch).

The app gives what to do with set_keep_awake() (ios/src/huismus_ios/app.py).
Elsewhere this does nothing.
"""

from collections.abc import Callable, Iterator
from contextlib import contextmanager

_keep_awake: Callable[[bool], None] | None = None


def set_keep_awake(keep: Callable[[bool], None] | None) -> None:
    global _keep_awake
    _keep_awake = keep


@contextmanager
def awake() -> Iterator[None]:
    """The screen on and time in the background, for as long as this runs."""
    if _keep_awake is not None:
        _keep_awake(True)
    try:
        yield
    finally:
        if _keep_awake is not None:
            _keep_awake(False)
