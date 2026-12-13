from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.utils import (
    BootstrapFormMixin,
    county_names,
    phone_validator,
    reviewer_users,
    validate_image_file,
)

from .models import Assignment, WaterSourceReport

KENYA_BOUNDS = {"lat": (-4.9, 5.6), "lng": (33.8, 42.0)}


class MultipleFileInput(forms.FileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(attrs={"accept": "image/*"}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        clean_one = super().clean
        if isinstance(data, (list, tuple)):
            files = [clean_one(item, initial) for item in data if item]
        else:
            files = [clean_one(data, initial)] if data else []
        for file in files:
            validate_image_file(file)
        return files


class ReportForm(BootstrapFormMixin, forms.ModelForm):
    observed_problems = forms.MultipleChoiceField(
        choices=WaterSourceReport.PROBLEM_CHOICES, required=False, widget=forms.CheckboxSelectMultiple
    )
    county = forms.ChoiceField(choices=[])
    extra_photos = MultipleFileField(required=False, label="More photos (up to 3)")
    website = forms.CharField(
        required=False,
        label="Leave this field empty",
        widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off"}),
    )

    class Meta:
        model = WaterSourceReport
        fields = [
            "is_anonymous",
            "reporter_name",
            "reporter_phone",
            "reporter_email",
            "source_type",
            "county",
            "sub_county",
            "ward",
            "village",
            "latitude",
            "longitude",
            "description",
            "observed_problems",
            "illness_reported",
            "affected_count",
            "date_observed",
            "photo",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "date_observed": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "sub_county": forms.Select(choices=[("", "Select sub-county")]),
            "ward": forms.Select(choices=[("", "Select ward")]),
            "photo": forms.FileInput(attrs={"accept": "image/*"}),
        }
        labels = {
            "is_anonymous": "Report anonymously",
            "reporter_name": "Your name (optional)",
            "reporter_phone": "Phone number (optional)",
            "reporter_email": "Email (optional)",
            "affected_count": "Approximate number of people affected",
            "illness_reported": "Has anyone become ill after using this water?",
            "date_observed": "Date you noticed the problem",
            "photo": "Photo (optional)",
        }
        help_texts = {
            "is_anonymous": "Your name, phone and email will not be stored or shown to reviewers.",
            "reporter_email": "Used to send your tracking code. Not stored if you report anonymously.",
            "description": "Describe what you saw, smelled or tasted, and who uses this water.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["county"].choices = [("", "Select county")] + [(name, name) for name in county_names()]
        for name in ("sub_county", "ward"):
            value = self.data.get(self.add_prefix(name)) if self.is_bound else getattr(self.instance, name, "")
            self.fields[name].widget.attrs["data-initial"] = value or ""
            self.fields[name].required = False
        self.fields["photo"].validators.append(validate_image_file)
        self.fields["reporter_phone"].validators.append(phone_validator)

    def clean_description(self):
        description = self.cleaned_data["description"].strip()
        if len(description) < 15:
            raise ValidationError("Please describe the problem in a little more detail.")
        return description

    def clean_date_observed(self):
        value = self.cleaned_data["date_observed"]
        if value > timezone.localdate():
            raise ValidationError("The date cannot be in the future.")
        return value

    def clean_extra_photos(self):
        files = self.cleaned_data.get("extra_photos") or []
        if len(files) > 3:
            raise ValidationError("You can attach up to 3 extra photos.")
        return files

    def clean(self):
        data = super().clean()
        lat, lng = data.get("latitude"), data.get("longitude")
        if (lat is None) != (lng is None):
            raise ValidationError("Provide both latitude and longitude, or leave both empty.")
        if lat is not None:
            if not KENYA_BOUNDS["lat"][0] <= lat <= KENYA_BOUNDS["lat"][1]:
                self.add_error("latitude", "This latitude is outside Kenya.")
            if not KENYA_BOUNDS["lng"][0] <= lng <= KENYA_BOUNDS["lng"][1]:
                self.add_error("longitude", "This longitude is outside Kenya.")
        if not data.get("illness_reported"):
            data["affected_count"] = None
        return data


class ReportUpdateForm(BootstrapFormMixin, forms.Form):
    status = forms.ChoiceField(choices=WaterSourceReport.STATUS_CHOICES)
    priority = forms.ChoiceField(choices=WaterSourceReport.PRIORITY_CHOICES)
    note = forms.CharField(widget=forms.Textarea(attrs={"rows": 3}), required=False, max_length=1500)
    is_public = forms.BooleanField(required=False, label="Show this note on the public tracker")

    def __init__(self, *args, report=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.report = report

    def clean(self):
        data = super().clean()
        if (
            self.report
            and not (data.get("note") or "").strip()
            and data.get("status") == self.report.status
            and data.get("priority") == self.report.priority
        ):
            raise ValidationError("Change the status or priority, or add a note.")
        return data


class AssignmentForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Assignment
        fields = ("assigned_to", "assignee_name", "due_date", "outcome")
        widgets = {
            "due_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "outcome": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["assigned_to"].queryset = reviewer_users()
        self.fields["assigned_to"].label_from_instance = lambda user: user.get_full_name() or user.username
        self.fields["assigned_to"].required = False

    def clean(self):
        data = super().clean()
        if not data.get("assigned_to") and not (data.get("assignee_name") or "").strip():
            raise ValidationError("Choose a reviewer or enter a name or office.")
        return data


class AssignmentOutcomeForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Assignment
        fields = ("due_date", "outcome")
        widgets = {
            "due_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "outcome": forms.Textarea(attrs={"rows": 2}),
        }
