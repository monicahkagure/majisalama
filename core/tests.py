from django.contrib.auth.models import Group, User
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from core.sample_data import load_sample_data
from core.utils import mask_name, mask_phone


class PublicPagesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        load_sample_data()

    def setUp(self):
        cache.clear()

    def test_public_pages_load_without_login(self):
        names = [
            "core:home", "core:about", "core:privacy", "core:contact", "core:statistics",
            "education:category_list", "education:article_list", "education:faq_list", "education:quiz",
            "reports:map", "reports:track", "reports:create", "advisories:list",
        ]
        for name in names:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_map_data_is_public_safe(self):
        data = self.client.get(reverse("reports:map_data")).json()
        self.assertGreater(data["count"], 0)
        for item in data["reports"]:
            self.assertNotIn("phone", item)
            self.assertNotIn("name", item)

    def test_tracker_hints_and_lookup(self):
        response = self.client.get(reverse("reports:track"))
        self.assertContains(response, "MS-4K7P2X")
        response = self.client.get(reverse("reports:track"), {"code": "MS-4K7P2X"})
        self.assertContains(response, "MS-4K7P2X")

    def test_contact_honeypot_does_not_save(self):
        self.client.post(
            reverse("core:contact"),
            {"name": "Bot", "email": "b@example.com", "subject": "Hi", "message": "spam spam spam spam", "website": "x"},
        )
        from core.models import ContactMessage

        self.assertEqual(ContactMessage.objects.count(), 0)


class DemoAreaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        load_sample_data()

    def test_demo_pages_are_open_and_read_only(self):
        for name in ["demo:dashboard", "demo:review_list", "demo:advisories", "demo:content"]:
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 200, name)
            self.assertContains(response, "Demo mode: read-only sample data")

    def test_demo_detail_masks_contact_details(self):
        from reports.models import WaterSourceReport

        report = WaterSourceReport.objects.exclude(reporter_phone="").filter(is_sample=True).first()
        response = self.client.get(reverse("demo:review_detail", args=[report.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, report.reporter_phone)

    def test_demo_post_is_rejected(self):
        response = self.client.post(reverse("demo:dashboard"), {"x": "1"}, follow=True)
        self.assertContains(response, "read-only")

    def test_real_reviewer_pages_need_login(self):
        for name in ["reports:review_list", "reports:dashboard", "reports:export_csv", "advisories:manage"]:
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 302, name)
            self.assertIn("/accounts/login/", response["Location"])

    def test_non_reviewer_is_blocked(self):
        User.objects.create_user("member", password="secret~+removed!")
        self.client.login(username="member", password="secret~+removed!")
        response = self.client.get(reverse("reports:dashboard"))
        self.assertRedirects(response, reverse("core:home"), fetch_redirect_response=False)


class SampleDataTests(TestCase):
    def test_loader_is_idempotent(self):
        from reports.models import WaterSourceReport

        load_sample_data()
        first = WaterSourceReport.objects.count()
        load_sample_data()
        self.assertEqual(first, 30)
        self.assertEqual(WaterSourceReport.objects.count(), first)

    def test_reviewers_group_creation(self):
        from core.sample_data import ensure_reviewers_group

        group = ensure_reviewers_group()
        self.assertTrue(group.permissions.exists())
        self.assertTrue(Group.objects.filter(name="Reviewers").exists())


class MaskingTests(TestCase):
    def test_masks(self):
        self.assertEqual(mask_name("Grace Chebet"), "G*** C***")
        self.assertEqual(mask_phone("0712345678"), "0712 *** 78")
