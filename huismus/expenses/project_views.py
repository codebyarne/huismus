# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Projecten (#234, SPEC.md M53; design docs/design/ronde-234-projecten,
product-owner agent 2026-12-20): the page next to Categorieën, with the
same pattern (rename inline, order by dragging or with the arrows, delete
only when nothing has it: no expense, invoice or quote line, #550), plus
Archiveren as on Klanten. Every action is a plain POST, so it works without
JS."""

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, ProtectedError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST

from huismus.core import ordering
from huismus.core.query_params import int_param

from .models import Project


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ["name"]
        labels = {"name": gettext_lazy("Naam")}
        error_messages = {"name": {"unique": gettext_lazy("Er is al een project met deze naam.")}}

    def clean_name(self):
        """One name once, whatever its capitals."""
        name = " ".join(self.cleaned_data["name"].split())
        others = Project.objects.filter(name__iexact=name).exclude(pk=self.instance.pk)
        if others.exists():
            raise forms.ValidationError(_("Er is al een project met deze naam."))
        return name

    def save(self, commit=True):
        """A new project goes to the bottom, as a category does."""
        if self.instance.pk is None:
            self.instance.sort_order = Project.next_sort_order()
        return super().save(commit)


def _active_in_order():
    return Project.objects.filter(archived=False).order_by("sort_order", "name")


def _render(request, *, new_form=None, editing=None, edit_form=None):
    """The page: the tab Actief (`?gearchiveerd=1` for the other) with
    `editing` as an inline form. The tabs only when a project is archived."""
    show_archived = request.GET.get("gearchiveerd") == "1"
    # order_by() by hand: a GROUP BY drops Meta.ordering (see categories).
    projects = (
        Project.objects.filter(archived=show_archived)
        .annotate(
            expense_count=Count("lines__expense", distinct=True),
            # On an invoice, credit note or quote line (#550): in use too.
            document_line_count=Count("document_lines", distinct=True),
        )
        .order_by("sort_order", "name")
    )
    archived_count = Project.objects.filter(archived=True).count()
    if editing is not None and edit_form is None:
        edit_form = ProjectForm(instance=editing)
    return render(
        request,
        "expenses/project_list.html",
        {
            "projects": projects,
            "show_archived": show_archived,
            "archived_count": archived_count,
            "active_count": Project.objects.filter(archived=False).count(),
            "form": new_form or ProjectForm(),
            "editing_pk": editing.pk if editing else None,
            "edit_form": edit_form,
        },
    )


@login_required
def project_list(request):
    if request.method == "POST":
        form = ProjectForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, _("Project aangemaakt."))
            return redirect("expenses:project_list")
        return _render(request, new_form=form)
    editing = None
    if "bewerk" in request.GET:
        editing = Project.objects.filter(pk=int_param(request.GET, "bewerk")).first()
    return _render(request, editing=editing)


@login_required
def project_edit(request, pk):
    """Saves the inline edit row; a GET opens the list with it in edit mode."""
    project = get_object_or_404(Project, pk=pk)
    if request.method != "POST":
        return redirect(reverse("expenses:project_list") + f"?bewerk={project.pk}")
    form = ProjectForm(request.POST, instance=project)
    if form.is_valid():
        form.save()
        messages.success(request, _("Project opgeslagen."))
        return redirect("expenses:project_list")
    return _render(request, editing=project, edit_form=form)


def _put_in_order(pks: list[int]) -> None:
    """Stores this order of the active projects as 0, 1, 2, ... An archived
    one keeps its place number; it isn't in a list to order."""
    with transaction.atomic():
        for position, pk in enumerate(pks):
            Project.objects.filter(pk=pk).update(sort_order=position)


@login_required
@require_POST
def project_move(request, pk):
    """An arrow next to the grip, without JS: one place up or down."""
    project = get_object_or_404(Project, pk=pk, archived=False)
    step = ordering.STEPS.get(request.POST.get("richting", ""))
    if step is not None:
        pks = list(_active_in_order().values_list("pk", flat=True))
        _put_in_order(ordering.moved(pks, project.pk, step))
    return redirect(reverse("expenses:project_list") + f"#project-{project.pk}")


@login_required
@require_POST
def project_order(request):
    """The order after a drag or an arrow with JS (core/sortable.js); 409
    when it isn't a new order of exactly the active projects."""
    given = request.POST.getlist("volgorde")
    existing = [str(pk) for pk in _active_in_order().values_list("pk", flat=True)]
    if not ordering.same_items(given, existing):
        return HttpResponse(status=409)
    _put_in_order([int(pk) for pk in given])
    return HttpResponse(status=204)


@login_required
@require_POST
def project_archive(request, pk):
    """Archiveren or Dearchiveren, as on Klanten. Back to the tab it was on."""
    project = get_object_or_404(Project, pk=pk)
    project.archived = not project.archived
    project.save(update_fields=["archived", "updated_at"])
    if project.archived:
        messages.success(request, _("Project gearchiveerd."))
    else:
        messages.success(request, _("Project gedearchiveerd."))
    back = reverse("expenses:project_list")
    if not project.archived and Project.objects.filter(archived=True).exists():
        back += "?gearchiveerd=1"
    return redirect(back)


@login_required
def project_delete(request, pk):
    project = get_object_or_404(Project, pk=pk)
    if request.method == "POST":
        try:
            project.delete()
            messages.success(request, _("Project verwijderd."))
        except ProtectedError:
            messages.error(
                request,
                _(
                    "Het staat bij een uitgave, factuur of offerte. Archiveer het in plaats "
                    "daarvan: je kiest het dan niet meer voor iets nieuws, en wat het al "
                    "heeft, houdt het."
                ),
            )
    return redirect("expenses:project_list")
