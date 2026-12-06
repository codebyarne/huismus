# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The type of a text the user reads: a plain ``str`` or a lazy translation.

``gettext_lazy`` returns a promise that becomes a ``str`` in the language of
the request. Dataclasses that hold such texts at import time (features, help
groups, tools) use ``Text`` so the type checker knows both are fine.
"""

from typing import TYPE_CHECKING

from django.utils.functional import Promise

if TYPE_CHECKING:
    # Only django-stubs knows the promise is a string; at runtime it is a Promise.
    from django.utils.functional import _StrPromise

    Text = str | _StrPromise
else:
    Text = str | Promise
