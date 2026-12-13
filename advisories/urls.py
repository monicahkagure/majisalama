from django.urls import path

from . import views

app_name = "advisories"

urlpatterns = [
    path("", views.advisory_list, name="list"),
    path("manage/", views.advisory_manage, name="manage"),
    path("manage/new/", views.advisory_create, name="create"),
    path("manage/<int:pk>/edit/", views.advisory_edit, name="edit"),
    path("manage/<int:pk>/delete/", views.advisory_delete, name="delete"),
]
