from django.conf import settings
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver


class Profile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    phone = models.CharField(max_length=20, blank=True)
    county = models.CharField(max_length=60, blank=True)
    sub_county = models.CharField(max_length=80, blank=True)

    def __str__(self):
        return f"Profile of {self.user}"

    @property
    def role(self):
        from core.utils import is_reviewer

        if self.user.is_superuser:
            return "Administrator"
        if is_reviewer(self.user):
            return "Reviewer"
        return "Community member"


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_profile(sender, instance, created, **kwargs):
    if created and not kwargs.get("raw"):
        Profile.objects.get_or_create(user=instance)
