from django.conf import settings
from django.db import models
from django.db.models import Case, IntegerField, Q, When
from django.utils import timezone


class AdvisoryQuerySet(models.QuerySet):
    def active(self):
        now = timezone.now()
        return (
            self.filter(is_published=True, valid_from__lte=now)
            .filter(Q(valid_until__isnull=True) | Q(valid_until__gte=now))
            .annotate(
                rank=Case(
                    When(severity="urgent", then=0),
                    When(severity="warning", then=1),
                    default=2,
                    output_field=IntegerField(),
                )
            )
            .order_by("rank", "-valid_from")
        )


class Advisory(models.Model):
    SEVERITY_CHOICES = [("info", "Information"), ("warning", "Warning"), ("urgent", "Urgent")]

    title = models.CharField(max_length=160)
    body = models.TextField()
    severity = models.CharField(max_length=10, choices=SEVERITY_CHOICES, default="info")
    county = models.CharField(max_length=60, blank=True, help_text="Leave empty for all counties")
    valid_from = models.DateTimeField(default=timezone.now)
    valid_until = models.DateTimeField(null=True, blank=True)
    is_published = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="advisories"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    objects = AdvisoryQuerySet.as_manager()

    class Meta:
        ordering = ["-valid_from"]
        verbose_name_plural = "advisories"

    def __str__(self):
        return self.title

    @property
    def is_active(self):
        now = timezone.now()
        return self.is_published and self.valid_from <= now and (not self.valid_until or self.valid_until >= now)
