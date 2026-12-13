from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone

from core.utils import county_centroid, county_names, is_throttled, register_hit

from .models import MAP_STATUSES, SAMPLE_TRACKING_CODES, WaterSourceReport
from .stats import SOURCE_LABELS, STATUS_LABELS


def track(request):
    code = (request.GET.get("code") or "").strip().upper()
    report, updates = None, []
    if code:
        if is_throttled(request, "track", limit=30):
            messages.error(request, "Too many lookups. Please try again later.")
        else:
            register_hit(request, "track", window=3600)
            report = WaterSourceReport.objects.filter(tracking_code=code).first()
            if report:
                updates = report.updates.filter(is_public=True).order_by("-created_at")
    existing = set(
        WaterSourceReport.objects.filter(tracking_code__in=SAMPLE_TRACKING_CODES[:2]).values_list(
            "tracking_code", flat=True
        )
    )
    hints = [item for item in SAMPLE_TRACKING_CODES[:2] if item in existing]
    return render(
        request,
        "reports/track.html",
        {"code": code, "report": report, "updates": updates, "searched": bool(code), "hints": hints},
    )


def map_view(request):
    return render(
        request,
        "reports/map.html",
        {
            "counties": county_names(),
            "status_choices": [(key, label) for key, label in WaterSourceReport.STATUS_CHOICES if key in MAP_STATUSES],
            "source_choices": WaterSourceReport.SOURCE_CHOICES,
        },
    )


def map_data(request):
    qs = WaterSourceReport.objects.mappable()
    for field in ("status", "county", "source_type"):
        value = request.GET.get(field)
        if value:
            qs = qs.filter(**{field: value})
    rows = qs.values(
        "status", "source_type", "county", "ward", "latitude", "longitude", "verified_at"
    ).order_by("-created_at")[:500]
    features = []
    for row in rows:
        lat, lng = row["latitude"], row["longitude"]
        if lat is None or lng is None:
            centroid = county_centroid(row["county"])
            if not centroid:
                continue
            lat, lng = centroid
        verified = (
            timezone.localtime(row["verified_at"]).strftime("%d %b %Y") if row["verified_at"] else "Not yet verified"
        )
        features.append(
            {
                "lat": round(lat, 2),
                "lng": round(lng, 2),
                "status": row["status"],
                "status_label": STATUS_LABELS.get(row["status"], row["status"]),
                "source": SOURCE_LABELS.get(row["source_type"], row["source_type"]),
                "county": row["county"],
                "ward": row["ward"],
                "verified": verified,
            }
        )
    return JsonResponse({"count": len(features), "reports": features})
