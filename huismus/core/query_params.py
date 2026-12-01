# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Numbers in an address or a form, as the lists and filters read them: a
missing or garbled one never makes an error page, it gets the default."""

# How many rows a long list shows at first, and how many more each "Meer
# laden" adds: invoices, expenses, hours and trips.
LIST_PAGE_SIZE = 50


def int_param(params, name: str, default: int | None = None) -> int | None:
    """params[name] (request.GET or request.POST) as a whole number, or
    default when it is missing or isn't one."""
    try:
        return int(params[name])
    except (KeyError, TypeError, ValueError):
        return default


def shown_rows(params, step: int) -> int:
    """How many rows a list with "Meer laden" shows: ?toon=, never fewer
    than the first step."""
    return max(int_param(params, "toon") or step, step)
