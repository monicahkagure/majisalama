from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm, UserCreationForm
from django.core.exceptions import ValidationError

from core.utils import BootstrapFormMixin, county_names, phone_validator

from .models import Profile

User = get_user_model()


def county_choices():
    return [("", "Select county")] + [(name, name) for name in county_names()]


class RegisterForm(BootstrapFormMixin, UserCreationForm):
    email = forms.EmailField()
    first_name = forms.CharField(max_length=60, required=False, label="Your name")
    phone = forms.CharField(max_length=20, required=False, validators=[phone_validator])
    county = forms.ChoiceField(required=False)

    field_order = ["username", "first_name", "email", "phone", "county", "password1", "password2"]

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "email")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["county"].choices = county_choices()

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("An account with this email already exists.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.first_name = self.cleaned_data.get("first_name", "")
        if commit:
            user.save()
            profile, _ = Profile.objects.get_or_create(user=user)
            profile.phone = self.cleaned_data.get("phone", "")
            profile.county = self.cleaned_data.get("county", "")
            profile.save()
        return user


class LoginForm(BootstrapFormMixin, AuthenticationForm):
    pass


class StyledPasswordChangeForm(BootstrapFormMixin, PasswordChangeForm):
    pass


class UserDetailsForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = User
        fields = ("first_name", "email")
        labels = {"first_name": "Your name"}

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if email and User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise ValidationError("Another account already uses this email.")
        return email


class ProfileForm(BootstrapFormMixin, forms.ModelForm):
    county = forms.ChoiceField(required=False)

    class Meta:
        model = Profile
        fields = ("phone", "county", "sub_county")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["county"].choices = county_choices()
        self.fields["phone"].validators.append(phone_validator)
