import random

from django.contrib import messages
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from core.utils import confirm_delete, form_page, is_reviewer, paginate, reviewer_required

from .forms import ArticleForm, CategoryForm, ChoiceFormSet, FAQForm, QuestionForm
from .models import Article, Category, FAQ, Question, Quiz

QUIZ_SIZE = 5


def category_list(request):
    categories = Category.objects.annotate(
        article_count=Count("articles", filter=Q(articles__is_published=True))
    )
    articles = Article.objects.filter(is_published=True).select_related("category")[:6]
    faqs = FAQ.objects.filter(is_published=True)[:4]
    return render(
        request, "education/category_list.html", {"categories": categories, "articles": articles, "faqs": faqs}
    )


def article_list(request):
    articles = Article.objects.select_related("category")
    if not is_reviewer(request.user):
        articles = articles.filter(is_published=True)
    q = request.GET.get("q", "").strip()
    if q:
        articles = articles.filter(
            Q(title__icontains=q) | Q(summary__icontains=q) | Q(body__icontains=q) | Q(title_sw__icontains=q)
        )
    current = None
    slug = request.GET.get("category", "")
    if slug:
        current = Category.objects.filter(slug=slug).first()
        if current:
            articles = articles.filter(category=current)
    return render(
        request,
        "education/article_list.html",
        {
            "page_obj": paginate(request, articles, 9),
            "q": q,
            "categories": Category.objects.all(),
            "current_category": current,
        },
    )


def article_detail(request, slug):
    article = get_object_or_404(Article.objects.select_related("category", "author"), slug=slug)
    if not article.is_published and not is_reviewer(request.user):
        raise Http404
    related = Article.objects.filter(category=article.category, is_published=True).exclude(pk=article.pk)[:3]
    return render(request, "education/article_detail.html", {"article": article, "related": related})


@reviewer_required
def article_create(request):
    form = ArticleForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        article = form.save(commit=False)
        article.author = request.user
        article.save()
        messages.success(request, "Article created.")
        return redirect(article)
    return form_page(request, form, "New article", reverse("education:article_list"))


@reviewer_required
def article_edit(request, slug):
    article = get_object_or_404(Article, slug=slug)
    form = ArticleForm(request.POST or None, request.FILES or None, instance=article)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Article updated.")
        return redirect(article)
    return form_page(request, form, f"Edit article: {article.title}", article.get_absolute_url())


@reviewer_required
def article_delete(request, slug):
    article = get_object_or_404(Article, slug=slug)
    return confirm_delete(request, article, "Article", reverse("education:article_list"))


@reviewer_required
def category_create(request):
    form = CategoryForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Category created.")
        return redirect("education:category_list")
    return form_page(request, form, "New category", reverse("education:category_list"))


@reviewer_required
def category_edit(request, slug):
    category = get_object_or_404(Category, slug=slug)
    form = CategoryForm(request.POST or None, instance=category)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Category updated.")
        return redirect("education:category_list")
    return form_page(request, form, f"Edit category: {category.name}", reverse("education:category_list"))


@reviewer_required
def category_delete(request, slug):
    category = get_object_or_404(Category, slug=slug)
    return confirm_delete(request, category, "Category", reverse("education:category_list"))


def faq_list(request):
    faqs = FAQ.objects.all() if is_reviewer(request.user) else FAQ.objects.filter(is_published=True)
    return render(request, "education/faq_list.html", {"faqs": faqs})


@reviewer_required
def faq_create(request):
    form = FAQForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "FAQ created.")
        return redirect("education:faq_list")
    return form_page(request, form, "New FAQ", reverse("education:faq_list"))


@reviewer_required
def faq_edit(request, pk):
    faq = get_object_or_404(FAQ, pk=pk)
    form = FAQForm(request.POST or None, instance=faq)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "FAQ updated.")
        return redirect("education:faq_list")
    return form_page(request, form, "Edit FAQ", reverse("education:faq_list"))


@reviewer_required
def faq_delete(request, pk):
    faq = get_object_or_404(FAQ, pk=pk)
    return confirm_delete(request, faq, "FAQ", reverse("education:faq_list"))


def _ordered_questions(ids):
    by_id = {q.id: q for q in Question.objects.filter(id__in=ids).prefetch_related("choices")}
    ordered = [by_id[i] for i in ids if i in by_id]
    for question in ordered:
        choices = list(question.choices.all())
        random.shuffle(choices)
        question.choice_list = choices
    return ordered


def quiz(request):
    active = Quiz.objects.filter(is_active=True).first()
    pool = list(Question.objects.filter(quiz=active, is_active=True).values_list("id", flat=True)) if active else []
    ids = random.sample(pool, min(QUIZ_SIZE, len(pool)))
    request.session["quiz_ids"] = ids
    return render(request, "education/quiz.html", {"quiz": active, "questions": _ordered_questions(ids)})


def quiz_result(request):
    if request.method != "POST":
        return redirect("education:quiz")
    ids = request.session.get("quiz_ids") or []
    if not ids:
        messages.info(request, "Your quiz session expired. Here is a fresh set of questions.")
        return redirect("education:quiz")
    results, score = [], 0
    for question in _ordered_questions(ids):
        selected = request.POST.get(f"q{question.id}")
        choices = question.choice_list
        correct = next((c for c in choices if c.is_correct), None)
        chosen = next((c for c in choices if str(c.id) == selected), None)
        is_right = bool(chosen and chosen.is_correct)
        score += is_right
        results.append(
            {"question": question, "chosen": chosen, "correct": correct, "is_right": is_right}
        )
    return render(
        request,
        "education/quiz_result.html",
        {"results": results, "score": score, "total": len(results)},
    )


@reviewer_required
def question_list(request):
    questions = Question.objects.select_related("quiz").prefetch_related("choices")
    return render(request, "education/question_list.html", {"questions": questions})


@reviewer_required
def question_create(request):
    quiz_obj = Quiz.objects.filter(is_active=True).first() or Quiz.objects.create(
        title="Water safety awareness quiz"
    )
    question = Question(quiz=quiz_obj)
    form = QuestionForm(request.POST or None, instance=question)
    formset = ChoiceFormSet(request.POST or None, instance=question)
    if request.method == "POST" and form.is_valid() and formset.is_valid():
        saved = form.save()
        formset.instance = saved
        formset.save()
        messages.success(request, "Question created.")
        return redirect("education:question_list")
    return form_page(request, form, "New quiz question", reverse("education:question_list"), formset=formset)


@reviewer_required
def question_edit(request, pk):
    question = get_object_or_404(Question, pk=pk)
    form = QuestionForm(request.POST or None, instance=question)
    formset = ChoiceFormSet(request.POST or None, instance=question)
    if request.method == "POST" and form.is_valid() and formset.is_valid():
        form.save()
        formset.save()
        messages.success(request, "Question updated.")
        return redirect("education:question_list")
    return form_page(request, form, "Edit quiz question", reverse("education:question_list"), formset=formset)


@reviewer_required
def question_delete(request, pk):
    question = get_object_or_404(Question, pk=pk)
    return confirm_delete(request, question, "Question", reverse("education:question_list"))
