from collections import Counter
from datetime import timedelta

from django.db.models import Count, Q
from django.db.models.functions import TruncWeek
from django.utils import timezone
from django.utils.dateparse import parse_date

from core.utils import county_names

from .models import WaterSourceReport as Report

SOURCE_LABELS = dict(Report.SOURCE_CHOICES)
STATUS_LABELS = dict(Report.STATUS_CHOICES)


def _date(value):
    try:
        return parse_date(value or "")
    except ValueError:
        return None


def filter_options():
    return {
        "status_choices": Report.STATUS_CHOICES,
        "priority_choices": Report.PRIORITY_CHOICES,
        "source_choices": Report.SOURCE_CHOICES,
        "counties": county_names(),
    }


def filter_reports(qs, params):
    q = (params.get("q") or "").strip()
    if q:
        qs = qs.filter(
            Q(tracking_code__icontains=q)
            | Q(county__icontains=q)
            | Q(sub_county__icontains=q)
            | Q(ward__icontains=q)
            | Q(village__icontains=q)
            | Q(description__icontains=q)
        )
    for field in ("status", "priority", "county", "source_type"):
        value = params.get(field)
        if value:
            qs = qs.filter(**{field: value})
    illness = params.get("illness")
    if illness == "yes":
        qs = qs.filter(illness_reported=True)
    elif illness == "no":
        qs = qs.filter(illness_reported=False)
    if params.get("attention") == "1":
        qs = qs.stale()
    date_from, date_to = _date(params.get("date_from")), _date(params.get("date_to"))
    if date_from:
        qs = qs.filter(created_at__date__gte=date_from)
    if date_to:
        qs = qs.filter(created_at__date__lte=date_to)
    if params.get("real") == "1":
        qs = qs.filter(is_sample=False)
    return qs


def _chart(qs, field, labels=None, limit=None):
    rows = (
        qs.exclude(**{field: ""})
        .order_by()
        .values(field)
        .annotate(total=Count("id"))
        .order_by("-total", field)
    )
    rows = list(rows[:limit] if limit else rows)
    labels = labels or {}
    return {
        "labels": [labels.get(row[field], row[field]) for row in rows],
        "values": [row["total"] for row in rows],
    }


def _status_chart(counts):
    return {
        "labels": [label for _, label in Report.STATUS_CHOICES],
        "values": [counts.get(key, 0) for key, _ in Report.STATUS_CHOICES],
    }


def _timeline(qs, weeks=12):
    start = timezone.now() - timedelta(weeks=weeks)
    rows = (
        qs.filter(created_at__gte=start)
        .order_by()
        .annotate(week=TruncWeek("created_at"))
        .values("week")
        .annotate(total=Count("id"))
        .order_by("week")
    )
    return {
        "labels": [row["week"].strftime("%d %b") for row in rows],
        "values": [row["total"] for row in rows],
    }


def _status_counts(qs):
    return dict(qs.order_by().values_list("status").annotate(total=Count("id")))


def dashboard_data(qs):
    counts = _status_counts(qs)
    return {
        "cards": {
            "total": sum(counts.values()),
            "new": counts.get("submitted", 0),
            "under_review": counts.get("under_review", 0),
            "verified": counts.get("verified", 0),
            "closed": counts.get("closed", 0),
        },
        "chart_data": {
            "status": _status_chart(counts),
            "county": _chart(qs, "county", limit=8),
            "source": _chart(qs, "source_type", SOURCE_LABELS),
            "timeline": _timeline(qs),
        },
        "top_areas": list(
            qs.exclude(ward="")
            .order_by()
            .values("county", "ward")
            .annotate(total=Count("id"))
            .order_by("-total", "county")[:5]
        ),
        "illness_count": qs.filter(illness_reported=True).count(),
        "stale_count": qs.stale().count(),
    }


def public_totals():
    qs = Report.objects.exclude(status="rejected")
    return {
        "total": qs.count(),
        "verified": qs.filter(verified_at__isnull=False).count(),
        "counties": qs.exclude(county="").values("county").distinct().count(),
    }


def public_statistics():
    qs = Report.objects.exclude(status="rejected")
    counts = _status_counts(qs)
    problems = Counter()
    for items in qs.values_list("observed_problems", flat=True):
        problems.update(items or [])
    labels = dict(Report.PROBLEM_CHOICES)
    ranked = problems.most_common()
    return {
        "totals": {
            **public_totals(),
            "action_taken": counts.get("action_taken", 0),
            "illness": qs.filter(illness_reported=True).count(),
        },
        "chart_data": {
            "status": _status_chart(counts),
            "county": _chart(qs, "county", limit=10),
            "source": _chart(qs, "source_type", SOURCE_LABELS),
            "timeline": _timeline(qs),
            "problems": {
                "labels": [labels.get(code, code) for code, _ in ranked],
                "values": [total for _, total in ranked],
            },
        },
    }
