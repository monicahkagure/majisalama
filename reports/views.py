from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from core.utils import (
    confirm_delete,
    is_reviewer,
    is_throttled,
    notify_reviewers,
    paginate,
    register_hit,
    send_tracking_email,
)

from .forms import ReportForm
from .models import ReportPhoto, WaterSourceReport, suggest_priority


def can_manage(user, report):
    if not user.is_authenticated:
        return False
    if is_reviewer(user):
        return True
    return report.reporter_id == user.id and report.is_editable_by_owner


def apply_anonymity(report):
    if report.is_anonymous:
        report.reporter_name = report.reporter_phone = report.reporter_email = ""


def report_create(request):
    initial = {}
    if request.user.is_authenticated:
        profile = getattr(request.user, "profile", None)
        initial = {
            "reporter_name": request.user.get_full_name(),
            "reporter_email": request.user.email,
            "reporter_phone": getattr(profile, "phone", ""),
            "county": getattr(profile, "county", ""),
        }
    if request.method == "POST":
        form = ReportForm(request.POST, request.FILES)
        if request.POST.get("website"):
            return redirect("core:home")
        if not request.user.is_authenticated and is_throttled(request, "report"):
            messages.error(request, "You have sent several reports recently. Please try again in a while.")
            return render(request, "reports/report_form.html", {"form": form, "editing": False}, status=429)
        if form.is_valid():
            report = form.save(commit=False)
            email = form.cleaned_data.get("reporter_email", "")
            if request.user.is_authenticated:
                report.reporter = request.user
            apply_anonymity(report)
            report.priority = suggest_priority(report.illness_reported, report.observed_problems)
            report.save()
            for image in form.cleaned_data.get("extra_photos", []):
                ReportPhoto.objects.create(report=report, image=image)
            if not request.user.is_authenticated:
                register_hit(request, "report")
            send_tracking_email(email, report)
            if report.priority == "high":
                notify_reviewers(report)
            return redirect("reports:success", code=report.tracking_code)
    else:
        form = ReportForm(initial=initial)
    return render(request, "reports/report_form.html", {"form": form, "editing": False})


def report_success(request, code):
    report = get_object_or_404(WaterSourceReport, tracking_code=code.upper())
    return render(request, "reports/report_success.html", {"report": report})


@login_required
def my_reports(request):
    reports = WaterSourceReport.objects.filter(reporter=request.user)
    return render(request, "reports/my_reports.html", {"page_obj": paginate(request, reports, 10)})


@login_required
def my_report(request, pk):
    report = get_object_or_404(WaterSourceReport, pk=pk, reporter=request.user)
    return render(
        request,
        "reports/report_detail_owner.html",
        {
            "report": report,
            "updates": report.updates.filter(is_public=True),
            "photos": report.photos.all(),
        },
    )


@login_required
def report_edit(request, pk):
    report = get_object_or_404(WaterSourceReport, pk=pk)
    if not can_manage(request.user, report):
        messages.error(request, "This report can no longer be edited. Only reports still in Submitted status can be changed.")
        return redirect("reports:my_reports")
    form = ReportForm(request.POST or None, request.FILES or None, instance=report)
    if request.method == "POST" and form.is_valid():
        updated = form.save(commit=False)
        apply_anonymity(updated)
        updated.save()
        for image in form.cleaned_data.get("extra_photos", []):
            ReportPhoto.objects.create(report=updated, image=image)
        messages.success(request, "Report updated.")
        if is_reviewer(request.user):
            return redirect("reports:review_detail", pk=updated.pk)
        return redirect("reports:my_report", pk=updated.pk)
    return render(request, "reports/report_form.html", {"form": form, "editing": True, "report": report})


@login_required
def report_delete(request, pk):
    report = get_object_or_404(WaterSourceReport, pk=pk)
    if not can_manage(request.user, report):
        messages.error(request, "This report can no longer be deleted.")
        return redirect("reports:my_reports")
    back = reverse("reports:review_list") if is_reviewer(request.user) else reverse("reports:my_reports")
    return confirm_delete(request, report, "Report", back)
