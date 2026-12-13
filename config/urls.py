from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

handler404 = "core.views.handler404"
handler500 = "core.views.handler500"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("education/", include("education.urls")),
    path("advisories/", include("advisories.urls")),
]

if settings.DEMO_MODE:
    urlpatterns.append(path("demo/", include("core.demo_urls")))

urlpatterns += [
    path("", include("reports.urls")),
    path("", include("core.urls")),
]

if settings.DEBUG and not settings.USE_CLOUDINARY:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
