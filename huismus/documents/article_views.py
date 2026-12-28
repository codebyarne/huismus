# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The page Artikelen (#167), built like Categorieën under Uitgaven:
add at the bottom, edit in the row, delete after a confirmation.
Deleting is always allowed: a line is a copy of its article, never a link
(documents.articles)."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _

from huismus.business.models import Settings

from .forms import ArticleForm
from .models import Article

# The lists with a button to Artikelen, as ?terug= names them.
BACK_TO = {"facturen": "documents:list", "offertes": "quotes:list"}


def _back(request) -> str:
    """The list the page was opened from (?terug=, kept by every form and
    link on it): Terug and every redirect go back there. Empty when opened
    from the menu, where Artikelen is an item of its own (the owner,
    2026-12-28): there is nothing to go back to then."""
    back = request.POST.get("terug") or request.GET.get("terug") or ""
    return back if back in BACK_TO else ""


def _list_url(request) -> str:
    url = reverse("documents:article_list")
    back = _back(request)
    return f"{url}?terug={back}" if back else url


def _render(request, *, new_form=None, editing=None, edit_form=None):
    """`editing` is the article shown as an inline form (from ?bewerk=<pk>,
    or after a failed save with its errors)."""
    settings = Settings.load()
    back = _back(request)
    if editing is not None and edit_form is None:
        edit_form = ArticleForm(instance=editing, settings=settings)
    return render(
        request,
        "documents/article_list.html",
        {
            "articles": Article.objects.select_related("project"),
            "form": new_form or ArticleForm(settings=settings),
            "editing_pk": editing.pk if editing else None,
            "edit_form": edit_form,
            "settings": settings,
            "back": back,
            "back_url": reverse(BACK_TO[back]) if back else "",
        },
    )


@login_required
def article_list(request):
    if request.method == "POST":
        form = ArticleForm(request.POST, settings=Settings.load())
        if form.is_valid():
            form.save()
            messages.success(request, _("Artikel toegevoegd."))
            return redirect(_list_url(request))
        return _render(request, new_form=form)
    # ?bewerk=<pk> fills the form with that article; an unknown one opens the
    # page as usual.
    chosen = request.GET.get("bewerk", "")
    editing = Article.objects.filter(pk=chosen).first() if chosen.isdigit() else None
    return _render(request, editing=editing)


@login_required
def article_edit(request, pk):
    """Saves the inline edit row. A GET (an old link, or no JS) opens the
    list with this article's row in edit mode."""
    article = get_object_or_404(Article, pk=pk)
    if request.method != "POST":
        return redirect(
            _list_url(request) + ("&" if _back(request) else "?") + f"bewerk={article.pk}"
        )
    form = ArticleForm(request.POST, instance=article, settings=Settings.load())
    if form.is_valid():
        form.save()
        messages.success(request, _("Artikel opgeslagen."))
        return redirect(_list_url(request))
    return _render(request, editing=article, edit_form=form)


@login_required
def article_delete(request, pk):
    """Only from the confirmation dialog (POST); an old link (GET) just opens
    the list, like Categorieën."""
    article = get_object_or_404(Article, pk=pk)
    if request.method == "POST":
        article.delete()
        messages.success(request, _("Artikel verwijderd."))
    return redirect(_list_url(request))
