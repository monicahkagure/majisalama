from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

from core.utils import generate_tracking_code

SAMPLE_TRACKING_CODES = ["MS-4K7P2X", "MS-9T3WQ6", "MS-6H2NZ8", "MS-3R8YD5"]
MAP_STATUSES = ("under_review", "verified", "action_taken")
VERIFIED_STATUSES = ("verified", "action_taken", "closed")


def suggest_priority(illness_reported, problems):
    if illness_reported:
        return "high"
    if {"contamination", "sewage"} & set(problems or []):
        return "medium"
    return "low"


class ReportQuerySet(models.QuerySet):
    def stale(self):
        cutoff = timezone.now() - timedelta(days=settings.REPORT_STALE_DAYS)
        return self.filter(illness_reported=True, status="submitted", created_at__lt=cutoff)

    def mappable(self):
        return self.filter(status__in=MAP_STATUSES)


class WaterSourceReport(models.Model):
    SOURCE_CHOICES = [
        ("borehole", "Borehole"),
        ("well", "Well"),
        ("spring", "Spring"),
        ("river", "River or stream"),
        ("piped", "Piped water"),
        ("rainwater", "Rainwater tank"),
        ("vendor", "Vendor or tanker"),
        ("other", "Other"),
    ]
    STATUS_CHOICES = [
        ("submitted", "Submitted"),
        ("under_review", "Under review"),
        ("verified", "Verified"),
        ("action_taken", "Action taken"),
        ("closed", "Closed"),
        ("rejected", "Rejected"),
    ]
    PRIORITY_CHOICES = [("low", "Low"), ("medium", "Medium"), ("high", "High")]
    PROBLEM_CHOICES = [
        ("smell", "Bad smell"),
        ("colour", "Unusual colour"),
        ("cloudy", "Cloudiness"),
        ("taste", "Strange taste"),
        ("contamination", "Visible contamination"),
        ("sewage", "Livestock or sewage nearby"),
        ("other", "Other"),
    ]

    tracking_code = models.CharField(max_length=12, unique=True, editable=False)
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="water_reports"
    )
    reporter_name = models.CharField(max_length=120, blank=True)
    reporter_phone = models.CharField(max_length=20, blank=True)
    reporter_email = models.EmailField(blank=True)
    source_type = models.CharField(max_length=20, choices=SOURCE_CHOICES)
    county = models.CharField(max_length=60)
    sub_county = models.CharField(max_length=80, blank=True)
    ward = models.CharField(max_length=80, blank=True)
    village = models.CharField("Village or landmark", max_length=150, blank=True)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    description = models.TextField()
    observed_problems = models.JSONField(default=list, blank=True)
    illness_reported = models.BooleanField(default=False)
    affected_count = models.PositiveIntegerField(null=True, blank=True)
    date_observed = models.DateField(default=timezone.localdate)
    photo = models.ImageField(upload_to="reports/%Y/%m/", null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="submitted")
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default="low")
    is_anonymous = models.BooleanField(default=False)
    is_sample = models.BooleanField(default=False)
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ReportQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status"]), models.Index(fields=["county"])]

    def __str__(self):
        return f"{self.tracking_code} ({self.get_source_type_display()}, {self.county})"

    def save(self, *args, **kwargs):
        if not self.tracking_code:
            self.tracking_code = generate_tracking_code(
                lambda code: WaterSourceReport.objects.filter(tracking_code=code).exists()
            )
        if self.status in VERIFIED_STATUSES and not self.verified_at:
            self.verified_at = timezone.now()
        super().save(*args, **kwargs)

    @property
    def problems_display(self):
        labels = dict(self.PROBLEM_CHOICES)
        return ", ".join(labels.get(code, code) for code in (self.observed_problems or []))

    @property
    def location_label(self):
        return ", ".join(part for part in (self.village, self.ward, self.sub_county, self.county) if part)

    @property
    def public_location(self):
        return ", ".join(part for part in (self.ward, self.county) if part)

    @property
    def needs_attention(self):
        cutoff = timezone.now() - timedelta(days=settings.REPORT_STALE_DAYS)
        return self.illness_reported and self.status == "submitted" and self.created_at < cutoff

    @property
    def is_editable_by_owner(self):
        return self.status == "submitted"


class ReportPhoto(models.Model):
    report = models.ForeignKey(WaterSourceReport, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField(upload_to="reports/extra/%Y/%m/")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Photo for {self.report.tracking_code}"


class ReportUpdate(models.Model):
    report = models.ForeignKey(WaterSourceReport, on_delete=models.CASCADE, related_name="updates")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="report_updates"
    )
    note = models.TextField(blank=True)
    old_status = models.CharField(max_length=20, blank=True)
    new_status = models.CharField(max_length=20, blank=True)
    is_public = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Update on {self.report.tracking_code}"

    @property
    def new_status_label(self):
        return dict(WaterSourceReport.STATUS_CHOICES).get(self.new_status, "")

    @property
    def public_text(self):
        return self.note or f"Status changed to {self.new_status_label}."


class Assignment(models.Model):
    report = models.ForeignKey(WaterSourceReport, on_delete=models.CASCADE, related_name="assignments")
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="assignments"
    )
    assignee_name = models.CharField("Assignee (name or office)", max_length=120, blank=True)
    due_date = models.DateField(null=True, blank=True)
    outcome = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.report.tracking_code} -> {self.assignee}"

    @property
    def assignee(self):
        if self.assigned_to_id:
            return self.assigned_to.get_full_name() or self.assigned_to.username
        return self.assignee_name or "Unassigned"
