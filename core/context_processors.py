from django.conf import settings

from .utils import is_reviewer


def site_context(request):
    return {
        "demo_mode": settings.DEMO_MODE,
        "in_demo": settings.DEMO_MODE and request.path.startswith("/demo/"),
        "is_reviewer": is_reviewer(request.user),
    }
