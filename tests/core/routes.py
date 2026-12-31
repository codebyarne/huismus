# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Every URL of the app by name, for the registers that must name each one:
docs/design/schermen.toml and docs/hulp/schermen.toml."""

from django.urls import URLPattern, URLResolver, get_resolver


def _routes(resolver: URLResolver, namespace: str = "", prefix: str = ""):
    for pattern in resolver.url_patterns:
        if isinstance(pattern, URLResolver):
            inner = f"{namespace}{pattern.namespace}:" if pattern.namespace else namespace
            yield from _routes(pattern, inner, prefix + str(pattern.pattern))
        elif isinstance(pattern, URLPattern):
            # A URL without a name is known by its path, so it can't slip through.
            yield f"{namespace}{pattern.name}" if pattern.name else f"/{prefix}{pattern.pattern}"


def app_routes() -> set[str]:
    # Django's own admin is not a screen of Huismus.
    return {r for r in _routes(get_resolver()) if not r.startswith(("admin:", "/admin/"))}
