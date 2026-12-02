# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Template filters for Apparaten (issue #74)."""

from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

register = template.Library()


@register.filter
def path_breaks(value) -> str:
    """A folder's path that may break after each / or ›, never inside a
    name (verify-e2e at 390 px: "/tmp/e2e4b/clou d")."""
    text = escape(str(value or ""))
    return mark_safe(text.replace("/", "/<wbr>").replace("›", "›<wbr>"))  # noqa: S308 (escaped above)
