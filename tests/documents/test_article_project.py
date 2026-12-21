# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A fixed project per article (#554, SPEC.md M53 part 3): the page
Artikelen asks for it, and a line made from the article gets it, when it
is active. The line stays a copy (invariant 1)."""

import pytest
from django.urls import reverse

from huismus.business.models import Settings
from huismus.documents.articles import add_article_line, line_values
from huismus.documents.forms import ArticleForm
from huismus.documents.models import Article, Document
from huismus.expenses.models import Project
from tests.documents.test_articles import _article, _editor_post, _kor, _posted_editor, logged_in

__all__ = ["logged_in"]

pytestmark = pytest.mark.django_db


def _project(name="Website Bakkerij Zon", **fields):
    return Project.objects.create(name=name, **fields)


# documents.articles: the line an article makes.


def test_an_article_gives_its_active_project_to_the_line():
    settings = _kor(False)
    project = _project()
    values = line_values(_article(project=project), Document(kind="invoice"), settings)
    assert values["project"] == str(project.pk)


@pytest.mark.parametrize("archived", [True, None])
def test_an_article_without_an_active_project_gives_none(archived):
    """No project, or an archived one: the line's own field stays as it is
    (product-owner agent, 2026-12-21)."""
    settings = _kor(False)
    project = _project(archived=True) if archived else None
    values = line_values(_article(project=project), Document(kind="invoice"), settings)
    assert "project" not in values


def test_without_js_the_new_line_gets_the_project():
    settings = _kor(False)
    project = _project()
    data = _posted_editor(
        a={"description": "Ontwerp", "unit_price_cents": "10,00", "tax_rate_bp": "2100"}
    )
    added = add_article_line(data, _article(project=project), Document(kind="invoice"), settings)
    assert added["lines-1-project"] == str(project.pk)


def test_an_empty_last_line_keeps_its_project_for_an_article_without_one():
    settings = _kor(False)
    chosen = _project("Coaching")
    data = _posted_editor(
        b={
            "description": "",
            "quantity": "",
            "unit": "",
            "unit_price_cents": "",
            "tax_rate_bp": "2100",
            "project": str(chosen.pk),
        }
    )
    added = add_article_line(data, _article(), Document(kind="invoice"), settings)
    assert added["lines-0-description"] == "Workshop"
    assert added["lines-0-project"] == str(chosen.pk)


def test_the_editor_saves_the_line_with_the_project_of_the_article(logged_in):
    """Without JS: pick the article, see the line with its project, save."""
    _kor(False)
    project = _project()
    article = _article(project=project)
    response = logged_in.post(
        reverse("documents:create"), _editor_post(actie="artikel", artikel=str(article.pk))
    )
    text = response.content.decode()
    assert f'<option value="{project.pk}" selected>' in text

    data = add_article_line(_editor_post(), article, Document(kind="invoice"), Settings.load())
    logged_in.post(reverse("documents:create"), data)
    line = Document.objects.get().lines.get(description="Workshop")
    assert line.project == project


def test_the_editor_offers_the_project_to_js(logged_in):
    _kor(False)
    project = _project()
    _article(project=project)
    text = logged_in.get(reverse("documents:create")).content.decode()
    assert f"&quot;project&quot;: &quot;{project.pk}&quot;" in text


@pytest.mark.parametrize("kor", [False, True])
def test_an_issued_line_keeps_its_project_when_the_article_changes(logged_in, kor):
    """Hard rule 2: after issuing, changing the article or archiving or
    clearing its project leaves the line and the PDF alone."""
    from huismus.documents.issuing import issue
    from huismus.documents.pdf import render_pdf
    from tests.documents.test_issuing import _draft_invoice, _settings
    from tests.documents.test_pdf import _pdf_text

    _settings(kor_enabled=kor, kor_text="Vrijgesteld van btw (KOR).")
    project = _project()
    article = _article(project=project)
    invoice = _draft_invoice()
    data = _posted_editor()
    data.update({"issue_date": "", "due_date": "", "delivery_date": "", "reference": ""})
    data.update({"attention": "", "intro_text": "", "footer_text": "", "notes": ""})
    data["contact"] = str(invoice.contact_id)
    data = add_article_line(data, article, invoice, Settings.load())
    logged_in.post(reverse("documents:edit", args=[invoice.pk]), data)
    assert invoice.lines.get().project == project
    issue(invoice)
    before = _pdf_text(render_pdf(invoice))

    article.project = _project("Iets anders")
    article.save()
    project.archived = True
    project.save()
    invoice.refresh_from_db()
    assert invoice.lines.get().project == project
    assert _pdf_text(render_pdf(invoice)) == before


# The page Artikelen.


def test_the_form_asks_for_a_project_only_once_there_is_one():
    settings = _kor(False)
    assert "project" not in ArticleForm(settings=settings).fields
    _project()
    assert "project" in ArticleForm(settings=settings).fields


def test_an_archived_project_only_for_the_article_that_has_it():
    settings = _kor(False)
    archived = _project("Najaar 2025", archived=True)
    assert "project" not in ArticleForm(settings=settings).fields
    form = ArticleForm(instance=_article(project=archived), settings=settings)
    assert list(form.fields["project"].queryset) == [archived]
    assert "(gearchiveerd)" in form.fields["project"].label_from_instance(archived)


@pytest.mark.parametrize("kor", [False, True])
def test_adding_an_article_with_a_project(logged_in, kor):
    _kor(kor)
    project = _project()
    fields = {"description": "Advies", "unit": "uur", "unit_price_cents": "85,00"}
    if not kor:
        fields["tax_rate_bp"] = "2100"
    logged_in.post(reverse("documents:article_list"), {**fields, "project": str(project.pk)})
    assert Article.objects.get().project == project


def test_editing_keeps_an_archived_project_and_can_clear_it(logged_in):
    _kor(False)
    archived = _project("Najaar 2025", archived=True)
    article = _article(project=archived)
    fields = {"description": "Workshop", "unit": "dag", "unit_price_cents": "950,00"}
    fields["tax_rate_bp"] = "2100"
    url = reverse("documents:article_edit", args=[article.pk])
    logged_in.post(url, {**fields, "project": str(archived.pk)})
    article.refresh_from_db()
    assert article.project == archived
    logged_in.post(url, {**fields, "project": ""})
    article.refresh_from_db()
    assert article.project is None


def test_the_list_names_the_project(logged_in):
    _kor(False)
    _article(description="Uur webdesign", project=_project())
    _article(description="Nagesprek", project=_project("Najaar 2025", archived=True))
    _article(description="Zonder")
    text = logged_in.get(reverse("documents:article_list")).content.decode()
    assert "Project: Website Bakkerij Zon" in text
    assert "Project: Najaar 2025 (gearchiveerd)" in text
    assert text.count("Project: ") == 2


def test_deleting_a_project_only_an_article_has_clears_it(logged_in):
    """An article is no record: deleting its project leaves it on Geen
    project (product-owner agent, 2026-12-21)."""
    project = _project()
    article = _article(project=project)
    logged_in.post(reverse("expenses:project_delete", args=[project.pk]))
    assert not Project.objects.exists()
    article.refresh_from_db()
    assert article.project is None
