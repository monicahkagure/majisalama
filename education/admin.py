from django.contrib import admin

from .models import Article, Category, Choice, FAQ, Question, Quiz


class ChoiceInline(admin.TabularInline):
    model = Choice
    extra = 2


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "order")
    search_fields = ("name",)


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "is_published", "author", "updated_at")
    list_filter = ("category", "is_published")
    search_fields = ("title", "title_sw", "summary", "body")


@admin.register(FAQ)
class FAQAdmin(admin.ModelAdmin):
    list_display = ("question", "order", "is_published")
    list_filter = ("is_published",)
    search_fields = ("question", "answer")


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    list_display = ("title", "is_active")
    search_fields = ("title",)


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ("text", "quiz", "is_active")
    list_filter = ("quiz", "is_active")
    search_fields = ("text",)
    inlines = [ChoiceInline]
