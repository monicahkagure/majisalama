from django.shortcuts import get_object_or_404, render

from advisories.models import Advisory
from education.models import Article, Category, FAQ, Question
from reports.models import WaterSourceReport
from reports.reviewer_views import dashboard_context, detail_context, list_context


def _samples():
    return WaterSourceReport.objects.filter(is_sample=True)


def dashboard(request):
    context = dashboard_context(request, _samples())
    context.update(demo=True, url_ns="demo")
    return render(request, "reports/dashboard.html", context)


def review_list(request):
    context = list_context(request, _samples())
    context.update(demo=True, url_ns="demo")
    return render(request, "reports/reviewer_list.html", context)


def review_detail(request, pk):
    report = get_object_or_404(_samples().select_related("reporter"), pk=pk)
    context = detail_context(report, mask=True)
    context.update(demo=True, url_ns="demo", update_form=None, assign_form=None)
    return render(request, "reports/reviewer_detail.html", context)


def advisories(request):
    return render(
        request, "advisories/advisory_manage.html", {"advisories": Advisory.objects.all(), "demo": True}
    )


def content(request):
    return render(
        request,
        "demo/content.html",
        {
            "categories": Category.objects.all(),
            "articles": Article.objects.select_related("category"),
            "faqs": FAQ.objects.all(),
            "questions": Question.objects.prefetch_related("choices"),
        },
    )
