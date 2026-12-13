from django.urls import path

from . import demo_views

app_name = "demo"

urlpatterns = [
    path("", demo_views.dashboard, name="dashboard"),
    path("reports/", demo_views.review_list, name="review_list"),
    path("reports/<int:pk>/", demo_views.review_detail, name="review_detail"),
    path("advisories/", demo_views.advisories, name="advisories"),
    path("content/", demo_views.content, name="content"),
]
