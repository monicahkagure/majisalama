import csv

from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.utils import csv_safe, mask_name, mask_phone, notify_reviewers, paginate, reviewer_required

from .forms import AssignmentForm, AssignmentOutcomeForm, ReportUpdateForm
from .models import Assignment, ReportUpdate, WaterSourceReport
from .stats import dashboard_data, filter_options, filter_reports


def reporter_contact(report, mask=False):
    if report.is_anonymous:
        return {"name": "Anonymous reporter", "phone": "", "email": ""}
    name = report.reporter_name
    if not name and report.reporter_id:
        name = report.reporter.get_full_name() or report.reporter.username
    phone, email = report.reporter_phone, report.reporter_email
    if mask:
        name, phone = mask_name(name), mask_phone(phone)
        email = "hidden in demo" if email else ""
    return {"name": name or "Not given", "phone": phone, "email": email}


def build_timeline(report):
    items = [{"when": report.created_at, "kind": "submitted", "text": "Report submitted", "who": "", "public": True}]
    for update in report.updates.select_related("author"):
        text = update.note or f"Status changed to {update.new_status_label}"
        if update.note and update.new_status:
            text += f" (status: {update.new_status_label})"
        who = (update.author.get_full_name() or update.author.username) if update.author_id else "Reviewer team"
        items.append({"when": update.created_at, "kind": "update", "text": text, "who": who, "public": update.is_public})
    for assignment in report.assignments.select_related("assigned_to"):
        text = f"Assigned to {assignment.assignee}"
        if assignment.due_date:
            text += f", due {assignment.due_date:%d %b %Y}"
        if assignment.outcome:
            text += f". Outcome: {assignment.outcome}"
        items.append({"when": assignment.created_at, "kind": "assignment", "text": text, "who": "", "public": False})
    items.sort(key=lambda item: item["when"], reverse=True)
    return items


def detail_context(report, mask=False):
    return {
        "report": report,
        "contact": reporter_contact(report, mask),
        "timeline": build_timeline(report),
        "assignments": report.assignments.select_related("assigned_to"),
        "photos": report.photos.all(),
        "url_ns": "reports",
        "demo": False,
    }


def list_context(request, qs):
    filtered = filter_reports(qs.select_related("reporter"), request.GET)
    page = paginate(request, filtered, 15)
    return {"page_obj": page, "result_count": page.paginator.count, "url_ns": "reports", "demo": False, **filter_options()}


def dashboard_context(request, qs):
    qs = filter_reports(qs, {"real": request.GET.get("real")})
    data = dashboard_data(qs)
    data["stale_reports"] = qs.stale().order_by("created_at")[:5]
    data["recent"] = qs.order_by("-created_at")[:6]
    data.update(url_ns="reports", demo=False)
    return data


def apply_update(report, cleaned, author):
    old_status, old_priority = report.status, report.priority
    report.status, report.priority = cleaned["status"], cleaned["priority"]
    report.save()
    note = (cleaned.get("note") or "").strip()
    changed = old_status != report.status
    if note or changed:
        ReportUpdate.objects.create(
            report=report,
            author=author,
            note=note,
            old_status=old_status if changed else "",
            new_status=report.status if changed else "",
            is_public=bool(cleaned.get("is_public")),
        )
    if report.priority == "high" and old_priority != "high":
        notify_reviewers(report)


@reviewer_required
def review_list(request):
    return render(request, "reports/reviewer_list.html", list_context(request, WaterSourceReport.objects.all()))


@reviewer_required
def dashboard(request):
    return render(request, "reports/dashboard.html", dashboard_context(request, WaterSourceReport.objects.all()))


@reviewer_required
def review_detail(request, pk):
    report = get_object_or_404(WaterSourceReport.objects.select_related("reporter"), pk=pk)
    update_form = ReportUpdateForm(report=report, initial={"status": report.status, "priority": report.priority})
    assign_form = AssignmentForm()
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "update":
            update_form = ReportUpdateForm(request.POST, report=report)
            if update_form.is_valid():
                apply_update(report, update_form.cleaned_data, request.user)
                messages.success(request, "Report updated.")
                return redirect("reports:review_detail", pk=report.pk)
        elif action == "assign":
            assign_form = AssignmentForm(request.POST)
            if assign_form.is_valid():
                assignment = assign_form.save(commit=False)
                assignment.report = report
                assignment.save()
                messages.success(request, "Follow-up assigned.")
                return redirect("reports:review_detail", pk=report.pk)
    context = detail_context(report)
    context.update(update_form=update_form, assign_form=assign_form)
    return render(request, "reports/reviewer_detail.html", context)


@reviewer_required
@require_POST
def assignment_update(request, pk):
    assignment = get_object_or_404(Assignment, pk=pk)
    form = AssignmentOutcomeForm(request.POST, instance=assignment)
    if form.is_valid():
        form.save()
        messages.success(request, "Assignment updated.")
    else:
        messages.error(request, "Could not update the assignment.")
    return redirect("reports:review_detail", pk=assignment.report_id)


@reviewer_required
def export_csv(request):
    qs = filter_reports(WaterSourceReport.objects.all(), request.GET)
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="majisalama-reports.csv"'
    writer = csv.writer(response)
    writer.writerow(
        [
            "tracking_code",
            "created_at",
            "status",
            "priority",
            "source_type",
            "county",
            "sub_county",
            "ward",
            "village",
            "latitude",
            "longitude",
            "illness_reported",
            "affected_count",
            "observed_problems",
            "is_sample",
        ]
    )
    for report in qs.iterator():
        writer.writerow(
            [
                report.tracking_code,
                timezone.localtime(report.created_at).strftime("%Y-%m-%d %H:%M"),
                report.status,
                report.priority,
                report.source_type,
                csv_safe(report.county),
                csv_safe(report.sub_county),
                csv_safe(report.ward),
                csv_safe(report.village),
                report.latitude if report.latitude is not None else "",
                report.longitude if report.longitude is not None else "",
                "yes" if report.illness_reported else "no",
                report.affected_count if report.affected_count is not None else "",
                csv_safe(report.problems_display),
                "yes" if report.is_sample else "no",
            ]
        )
    return response
