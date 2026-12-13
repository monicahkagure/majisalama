from django.contrib import messages
from django.http import HttpResponseServerError
from django.shortcuts import redirect, render
from django.template.loader import render_to_string

from advisories.models import Advisory
from education.models import Article, Category
from reports.stats import public_statistics, public_totals

from .forms import ContactForm
from .utils import is_throttled, register_hit


def home(request):
    return render(
        request,
        "core/home.html",
        {
            "advisories": Advisory.objects.active()[:3],
            "articles": Article.objects.filter(is_published=True).select_related("category")[:3],
            "categories": Category.objects.all(),
            "totals": public_totals(),
        },
    )


def about(request):
    return render(request, "core/about.html")


def privacy(request):
    return render(request, "core/privacy.html")


def statistics(request):
    return render(request, "core/statistics.html", public_statistics())


def contact(request):
    form = ContactForm(request.POST or None)
    if request.method == "POST":
        if request.POST.get("website"):
            messages.success(request, "Thank you. Your message was sent.")
            return redirect("core:contact")
        if is_throttled(request, "contact"):
            messages.error(request, "You have sent several messages recently. Please try again later.")
            return render(request, "core/contact.html", {"form": form}, status=429)
        if form.is_valid():
            form.save()
            register_hit(request, "contact")
            messages.success(request, "Thank you. Your message was sent.")
            return redirect("core:contact")
    return render(request, "core/contact.html", {"form": form})


def handler404(request, exception=None):
    return render(request, "404.html", status=404)


def handler500(request):
    return HttpResponseServerError(render_to_string("500.html"))
