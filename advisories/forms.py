from django import forms
from django.core.exceptions import ValidationError

from core.utils import BootstrapFormMixin, county_names

from .models import Advisory

DATETIME_FORMAT = "%Y-%m-%dT%H:%M"


class AdvisoryForm(BootstrapFormMixin, forms.ModelForm):
    county = forms.ChoiceField(required=False)

    class Meta:
        model = Advisory
        fields = ("title", "body", "severity", "county", "valid_from", "valid_until", "is_published")
        widgets = {
            "body": forms.Textarea(attrs={"rows": 5}),
            "valid_from": forms.DateTimeInput(attrs={"type": "datetime-local"}, format=DATETIME_FORMAT),
            "valid_until": forms.DateTimeInput(attrs={"type": "datetime-local"}, format=DATETIME_FORMAT),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["county"].choices = [("", "All counties")] + [(name, name) for name in county_names()]

    def clean(self):
        data = super().clean()
        start, end = data.get("valid_from"), data.get("valid_until")
        if start and end and end <= start:
            raise ValidationError("The end time must be after the start time.")
        return data
