from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse

from core.sample_data import load_sample_data
from education.models import Article, Category


class EducationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        load_sample_data()

    def test_sample_content_counts(self):
        from education.models import Question

        self.assertEqual(Category.objects.count(), 4)
        self.assertGreaterEqual(Article.objects.count(), 8)
        self.assertGreaterEqual(Question.objects.count(), 10)

    def test_article_page_has_disclaimer(self):
        article = Article.objects.first()
        response = self.client.get(article.get_absolute_url())
        self.assertContains(response, "General guidance only")

    def test_article_search(self):
        response = self.client.get(reverse("education:article_list"), {"q": "chlorine"})
        self.assertContains(response, "chlorine")

    def test_quiz_flow(self):
        response = self.client.get(reverse("education:quiz"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["questions"]), 5)
        result = self.client.post(reverse("education:quiz_result"), {})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.context["score"], 0)
        self.assertEqual(result.context["total"], 5)

    def test_anonymous_cannot_create_article(self):
        response = self.client.get(reverse("education:article_create"))
        self.assertEqual(response.status_code, 302)

    def test_reviewer_can_create_and_delete_article(self):
        group, _ = Group.objects.get_or_create(name="Reviewers")
        user = User.objects.create_user("rev", password="secret~+removed!")
        user.groups.add(group)
        self.client.login(username="rev", password="secret~+removed!")
        category = Category.objects.first()
        response = self.client.post(
            reverse("education:article_create"),
            {"title": "Test guide", "summary": "Short summary", "category": category.pk, "body": "Body text here", "is_published": "on"},
        )
        article = Article.objects.get(title="Test guide")
        self.assertRedirects(response, article.get_absolute_url())
        self.client.post(reverse("education:article_delete", args=[article.slug]))
        self.assertFalse(Article.objects.filter(title="Test guide").exists())
