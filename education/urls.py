from django.urls import path

from . import views

app_name = "education"

urlpatterns = [
    path("", views.category_list, name="category_list"),
    path("articles/", views.article_list, name="article_list"),
    path("articles/<slug:slug>/", views.article_detail, name="article_detail"),
    path("manage/articles/new/", views.article_create, name="article_create"),
    path("manage/articles/<slug:slug>/edit/", views.article_edit, name="article_edit"),
    path("manage/articles/<slug:slug>/delete/", views.article_delete, name="article_delete"),
    path("manage/categories/new/", views.category_create, name="category_create"),
    path("manage/categories/<slug:slug>/edit/", views.category_edit, name="category_edit"),
    path("manage/categories/<slug:slug>/delete/", views.category_delete, name="category_delete"),
    path("faqs/", views.faq_list, name="faq_list"),
    path("manage/faqs/new/", views.faq_create, name="faq_create"),
    path("manage/faqs/<int:pk>/edit/", views.faq_edit, name="faq_edit"),
    path("manage/faqs/<int:pk>/delete/", views.faq_delete, name="faq_delete"),
    path("quiz/", views.quiz, name="quiz"),
    path("quiz/result/", views.quiz_result, name="quiz_result"),
    path("manage/questions/", views.question_list, name="question_list"),
    path("manage/questions/new/", views.question_create, name="question_create"),
    path("manage/questions/<int:pk>/edit/", views.question_edit, name="question_edit"),
    path("manage/questions/<int:pk>/delete/", views.question_delete, name="question_delete"),
]
