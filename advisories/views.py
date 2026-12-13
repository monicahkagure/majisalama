from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from core.utils import confirm_delete, form_page, reviewer_required

from .forms import AdvisoryForm
from .models import Advisory


def advisory_list(request):
    now = timezone.now()
    past = Advisory.objects.filter(is_published=True, valid_until__lt=now)[:10]
    return render(request, "advisories/advisory_list.html", {"advisories": Advisory.objects.active(), "past": past})


@reviewer_required
def advisory_manage(request):
    return render(
        request, "advisories/advisory_manage.html", {"advisories": Advisory.objects.all(), "demo": False}
    )


@reviewer_required
def advisory_create(request):
    form = AdvisoryForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        advisory = form.save(commit=False)
        advisory.created_by = request.user
        advisory.save()
        messages.success(request, "Advisory saved.")
        return redirect("advisories:manage")
    return form_page(request, form, "New advisory", reverse("advisories:manage"))


@reviewer_required
def advisory_edit(request, pk):
    advisory = get_object_or_404(Advisory, pk=pk)
    form = AdvisoryForm(request.POST or None, instance=advisory)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Advisory updated.")
        return redirect("advisories:manage")
    return form_page(request, form, "Edit advisory", reverse("advisories:manage"))


@reviewer_required
def advisory_delete(request, pk):
    advisory = get_object_or_404(Advisory, pk=pk)
    return confirm_delete(request, advisory, "Advisory", reverse("advisories:manage"))
