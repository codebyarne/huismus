# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Putting things in your own order: a grip to drag, and arrows up and down
for the keyboard and without JS (issues #427 and #428).

Only the list logic lives here; each list stores its order itself.
"""

# The value of an arrow button (richting=…), and how far it moves.
STEPS = {"omhoog": -1, "omlaag": 1}


def moved(items, item, step):
    """`items` with `item` moved `step` places (-1 up, +1 down). At the top
    or the bottom it stays where it is."""
    items = list(items)
    old = items.index(item)
    new = min(max(old + step, 0), len(items) - 1)
    items.insert(new, items.pop(old))
    return items


def same_items(given, existing):
    """True when `given` names every one of `existing` exactly once and
    nothing else: a new order for the same list."""
    return len(given) == len(existing) and set(given) == set(existing)
