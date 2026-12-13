import json
import secrets
from functools import lru_cache, wraps

from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.views import redirect_to_login
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.paginator import Paginator
from django.core.validators import RegexValidator
from django.db.models import Q
from django.shortcuts import redirect, render
from django.utils.text import slugify
from PIL import Image

CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
phone_validator = RegexValidator(r"^\+?[0-9 ]{9,15}$", "Enter a valid phone number.")


class BootstrapFormMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, (forms.CheckboxInput, forms.CheckboxSelectMultiple, forms.RadioSelect)):
                css = "form-check-input"
            elif isinstance(widget, forms.Select):
                css = "form-select"
            else:
                css = "form-control"
            widget.attrs["class"] = (widget.attrs.get("class", "") + " " + css).strip()


def is_reviewer(user):
    if not user.is_authenticated:
        return False
    cached = getattr(user, "_ms_is_reviewer", None)
    if cached is None:
        cached = user.is_superuser or user.groups.filter(name=settings.REVIEWER_GROUP_NAME).exists()
        user._ms_is_reviewer = cached
    return cached


def reviewer_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not is_reviewer(request.user):
            messages.error(request, "You need reviewer access to open that page.")
            return redirect("core:home")
        return view(request, *args, **kwargs)

    return wrapper


def reviewer_users():
    User = get_user_model()
    return (
        User.objects.filter(is_active=True)
        .filter(Q(is_superuser=True) | Q(groups__name=settings.REVIEWER_GROUP_NAME))
        .distinct()
        .order_by("username")
    )


def paginate(request, queryset, per_page=12):
    return Paginator(queryset, per_page).get_page(request.GET.get("page"))


def _throttle_keys(request, scope):
    if not request.session.session_key:
        request.session.save()
    return [
        f"throttle:{scope}:ip:{request.META.get('REMOTE_ADDR', 'unknown')}",
        f"throttle:{scope}:sid:{request.session.session_key}",
    ]


def is_throttled(request, scope, limit=None):
    limit = limit or settings.THROTTLE_LIMIT
    return any(cache.get(key, 0) >= limit for key in _throttle_keys(request, scope))


def register_hit(request, scope, window=None):
    window = window or settings.THROTTLE_WINDOW_SECONDS
    for key in _throttle_keys(request, scope):
        cache.add(key, 0, window)
        try:
            cache.incr(key)
        except ValueError:
            cache.set(key, 1, window)


def generate_tracking_code(exists):
    while True:
        code = "MS-" + "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
        if not exists(code):
            return code


def unique_slug(model, text, instance=None):
    base = slugify(text)[:50] or "item"
    slug, number = base, 2
    queryset = model.objects.all()
    if instance is not None and instance.pk:
        queryset = queryset.exclude(pk=instance.pk)
    while queryset.filter(slug=slug).exists():
        slug = f"{base}-{number}"
        number += 1
    return slug


def validate_image_file(file):
    name = getattr(file, "name", "") or ""
    extension = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if extension not in settings.ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError("Upload a JPG, PNG or WEBP image.")
    if file.size > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
        raise ValidationError(f"Images must be smaller than {settings.MAX_UPLOAD_SIZE_MB} MB.")
    try:
        Image.open(file).verify()
    except Exception:
        raise ValidationError("This file is not a valid image.")
    file.seek(0)


@lru_cache(maxsize=1)
def load_locations():
    path = settings.BASE_DIR / "static" / "data" / "kenya_locations.json"
    return json.loads(path.read_text(encoding="utf-8"))


def county_names():
    return [county["name"] for county in load_locations()["counties"]]


def county_centroid(name):
    for county in load_locations()["counties"]:
        if county["name"] == name:
            return county["lat"], county["lng"]
    return None


def mask_name(name):
    return " ".join(part[0] + "***" for part in (name or "").split())


def mask_phone(phone):
    phone = (phone or "").strip()
    return f"{phone[:4]} *** {phone[-2:]}" if len(phone) >= 7 else ("***" if phone else "")


def csv_safe(value):
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def send_tracking_email(email, report):
    if not email:
        return
    body = (
        "Thank you for reporting a water source to MajiSalama.\n\n"
        f"Your tracking code is: {report.tracking_code}\n\n"
        "Keep this code. Open the Track a report page on the MajiSalama site and enter it "
        "to see the status and any public updates.\n\n"
        "This is general guidance only. If anyone has symptoms, please seek care at a health facility."
    )
    send_mail("Your MajiSalama tracking code", body, settings.DEFAULT_FROM_EMAIL, [email], fail_silently=True)


def notify_reviewers(report):
    recipients = list(settings.REVIEWER_NOTIFY_EMAILS) or list(
        reviewer_users().exclude(email="").values_list("email", flat=True)
    )
    if not recipients:
        return
    body = (
        f"A high-priority water source report needs attention.\n\n"
        f"Tracking code: {report.tracking_code}\n"
        f"Source: {report.get_source_type_display()}\n"
        f"Location: {report.ward}, {report.sub_county}, {report.county}\n"
        f"Illness reported: {'Yes' if report.illness_reported else 'No'}\n\n"
        "Sign in and open the reviewer dashboard to follow up."
    )
    send_mail(
        f"High-priority water report {report.tracking_code}",
        body,
        settings.DEFAULT_FROM_EMAIL,
        recipients,
        fail_silently=True,
    )


def form_page(request, form, title, back_url, formset=None, submit_label="Save"):
    return render(
        request,
        "partials/crud_form.html",
        {"form": form, "formset": formset, "title": title, "back_url": back_url, "submit_label": submit_label},
    )


def confirm_delete(request, obj, title, back_url):
    if request.method == "POST":
        obj.delete()
        messages.success(request, f"{title} deleted.")
        return redirect(back_url)
    return render(
        request,
        "partials/confirm_delete.html",
        {"object_label": str(obj), "title": title, "cancel_url": back_url},
    )
