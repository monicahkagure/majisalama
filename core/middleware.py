from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


class DemoReadOnlyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if settings.DEMO_MODE and request.path.startswith("/demo/") and request.method not in SAFE_METHODS:
            messages.info(request, "Demo mode is read-only. No changes were made.")
            return redirect(request.path)
        return self.get_response(request)
