import re

from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

from core.utils import mask_name as _mask_name
from core.utils import mask_phone as _mask_phone

register = template.Library()

STATUS_COLORS = {
    "submitted": "secondary",
    "under_review": "warning",
    "verified": "danger",
    "action_taken": "success",
    "closed": "dark",
    "rejected": "secondary",
}
PRIORITY_COLORS = {"low": "success", "medium": "warning", "high": "danger"}
SEVERITY_COLORS = {"info": "info", "warning": "warning", "urgent": "danger"}


@register.filter
def status_color(value):
    return STATUS_COLORS.get(value, "secondary")


@register.filter
def priority_color(value):
    return PRIORITY_COLORS.get(value, "secondary")


@register.filter
def severity_color(value):
    return SEVERITY_COLORS.get(value, "info")


@register.filter
def mask_name(value):
    return _mask_name(value)


@register.filter
def mask_phone(value):
    return _mask_phone(value)


@register.filter
def widget_name(field):
    return field.field.widget.__class__.__name__


@register.simple_tag(takes_context=True)
def url_replace(context, **kwargs):
    query = context["request"].GET.copy()
    for key, value in kwargs.items():
        query[key] = value
    return query.urlencode()


@register.filter
def render_body(text):
    out, paragraph, items = [], [], []
    kind = None

    def flush():
        nonlocal kind
        if paragraph:
            out.append(f"<p>{escape(' '.join(paragraph))}</p>")
            paragraph.clear()
        if items:
            tag = "ol" if kind == "ol" else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{escape(item)}</li>" for item in items) + f"</{tag}>")
            items.clear()
        kind = None

    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line:
            flush()
        elif line.startswith("## "):
            flush()
            out.append(f'<h2 class="h4 mt-4">{escape(line[3:])}</h2>')
        elif line.startswith("- "):
            if kind != "ul":
                flush()
                kind = "ul"
            items.append(line[2:])
        elif re.match(r"^\d+\.\s", line):
            if kind != "ol":
                flush()
                kind = "ol"
            items.append(re.sub(r"^\d+\.\s+", "", line))
        else:
            if items:
                flush()
            paragraph.append(line)
    flush()
    return mark_safe("".join(out))
