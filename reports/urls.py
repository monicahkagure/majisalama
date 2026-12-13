from django.urls import path

from . import public_views, reviewer_views, views

app_name = "reports"

urlpatterns = [
    path("report/", views.report_create, name="create"),
    path("report/submitted/<str:code>/", views.report_success, name="success"),
    path("report/<int:pk>/edit/", views.report_edit, name="edit"),
    path("report/<int:pk>/delete/", views.report_delete, name="delete"),
    path("my-reports/", views.my_reports, name="my_reports"),
    path("my-reports/<int:pk>/", views.my_report, name="my_report"),
    path("track/", public_views.track, name="track"),
    path("map/", public_views.map_view, name="map"),
    path("map/data/", public_views.map_data, name="map_data"),
    path("review/", reviewer_views.review_list, name="review_list"),
    path("review/dashboard/", reviewer_views.dashboard, name="dashboard"),
    path("review/export/", reviewer_views.export_csv, name="export_csv"),
    path("review/assignment/<int:pk>/", reviewer_views.assignment_update, name="assignment_update"),
    path("review/<int:pk>/", reviewer_views.review_detail, name="review_detail"),
]
