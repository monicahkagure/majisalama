from django.conf import settings
from django.db import models
from django.urls import reverse

from core.utils import unique_slug


class Category(models.Model):
    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=90, unique=True, blank=True)
    description = models.CharField(max_length=240, blank=True)
    icon = models.CharField(max_length=8, blank=True, help_text="One emoji, optional")
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(Category, self.name, self)
        super().save(*args, **kwargs)


class Article(models.Model):
    title = models.CharField(max_length=160)
    title_sw = models.CharField("Swahili title", max_length=160, blank=True)
    slug = models.SlugField(max_length=170, unique=True, blank=True)
    summary = models.CharField(max_length=300)
    summary_sw = models.CharField("Swahili summary", max_length=300, blank=True)
    body = models.TextField(help_text="Use '## ' for headings, '- ' for bullets and '1. ' for numbered steps.")
    image = models.ImageField(upload_to="articles/", blank=True, null=True)
    category = models.ForeignKey(Category, null=True, on_delete=models.SET_NULL, related_name="articles")
    is_published = models.BooleanField(default=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="articles"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(Article, self.title, self)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("education:article_detail", kwargs={"slug": self.slug})

    @property
    def reading_minutes(self):
        return max(1, round(len(self.body.split()) / 200))


class FAQ(models.Model):
    question = models.CharField(max_length=240)
    answer = models.TextField()
    order = models.PositiveSmallIntegerField(default=0)
    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "FAQ"
        verbose_name_plural = "FAQs"

    def __str__(self):
        return self.question


class Quiz(models.Model):
    title = models.CharField(max_length=120)
    description = models.CharField(max_length=240, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = "quizzes"

    def __str__(self):
        return self.title


class Question(models.Model):
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="questions")
    text = models.CharField(max_length=300)
    explanation = models.TextField()
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.text


class Choice(models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name="choices")
    text = models.CharField(max_length=200)
    is_correct = models.BooleanField(default=False)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.text
