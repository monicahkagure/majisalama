from datetime import date

from django.contrib.auth.models import Group, User
from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from reports.models import ReportUpdate, WaterSourceReport

REPORT_DATA = {
    "source_type": "borehole",
    "county": "Kericho",
    "sub_county": "Ainamoi",
    "ward": "Kapsoit",
    "village": "Near the market",
    "description": "The water smells bad and looks cloudy since Monday.",
    "observed_problems": ["smell", "cloudy"],
    "date_observed": date.today().isoformat(),
}


class ReportFlowTests(TestCase):
    def setUp(self):
        cache.clear()
        group, _ = Group.objects.get_or_create(name="Reviewers")
        self.reviewer = User.objects.create_user("rev", email="rev@example.com", password="secret~+removed!")
        self.reviewer.groups.add(group)

    def submit(self, **extra):
        data = {**REPORT_DATA, **extra}
        return self.client.post(reverse("reports:create"), data)

    def test_anonymous_submission_creates_tracking_code(self):
        response = self.submit(is_anonymous="on", reporter_name="Hidden", reporter_email="x@example.com")
        report = WaterSourceReport.objects.get()
        self.assertRedirects(response, reverse("reports:success", args=[report.tracking_code]))
        self.assertRegex(report.tracking_code, r"^MS-[A-Z0-9]{6}$")
        self.assertEqual(report.reporter_name, "")
        self.assertEqual(report.reporter_email, "")
        self.assertIsNone(report.reporter)

    def test_email_receives_tracking_code(self):
        self.submit(reporter_email="me@example.com")
        report = WaterSourceReport.objects.get()
        self.assertTrue(any(report.tracking_code in m.body for m in mail.outbox))

    def test_illness_report_is_high_priority_and_notifies_reviewers(self):
        self.submit(illness_reported="on", affected_count="4")
        report = WaterSourceReport.objects.get()
        self.assertEqual(report.priority, "high")
        self.assertTrue(any("High-priority" in m.subject for m in mail.outbox))

    def test_honeypot_blocks_submission(self):
        self.submit(website="spam")
        self.assertEqual(WaterSourceReport.objects.count(), 0)

    def test_future_date_rejected(self):
        response = self.submit(date_observed="2999-01-01")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(WaterSourceReport.objects.count(), 0)

    def test_throttling_after_limit(self):
        for _ in range(5):
            self.submit()
        response = self.submit()
        self.assertEqual(response.status_code, 429)
        self.assertEqual(WaterSourceReport.objects.count(), 5)

    def test_owner_can_edit_only_while_submitted(self):
        owner = User.objects.create_user("owner", password="secret~+removed!")
        report = WaterSourceReport.objects.create(reporter=owner, county="Kericho", source_type="well", description="Some description here")
        self.client.login(username="owner", password="secret~+removed!")
        self.assertEqual(self.client.get(reverse("reports:edit", args=[report.pk])).status_code, 200)
        report.status = "under_review"
        report.save()
        response = self.client.get(reverse("reports:edit", args=[report.pk]))
        self.assertRedirects(response, reverse("reports:my_reports"))

    def test_reporter_cannot_see_others_reports(self):
        other = User.objects.create_user("other", password="secret~+removed!")
        report = WaterSourceReport.objects.create(reporter=other, county="Kericho", source_type="well", description="Some description here")
        User.objects.create_user("me", password="secret~+removed!")
        self.client.login(username="me", password="secret~+removed!")
        self.assertEqual(self.client.get(reverse("reports:my_report", args=[report.pk])).status_code, 404)

    def test_reviewer_update_and_public_tracker(self):
        self.submit()
        report = WaterSourceReport.objects.get()
        self.client.login(username="rev", password="secret~+removed!")
        response = self.client.post(
            reverse("reports:review_detail", args=[report.pk]),
            {"action": "update", "status": "verified", "priority": "medium", "note": "Checked on site.", "is_public": "on"},
        )
        self.assertRedirects(response, reverse("reports:review_detail", args=[report.pk]))
        report.refresh_from_db()
        self.assertEqual(report.status, "verified")
        self.assertIsNotNone(report.verified_at)
        self.assertEqual(ReportUpdate.objects.filter(report=report, is_public=True).count(), 1)
        self.client.logout()
        tracker = self.client.get(reverse("reports:track"), {"code": report.tracking_code})
        self.assertContains(tracker, "Checked on site.")

    def test_internal_notes_are_not_public(self):
        report = WaterSourceReport.objects.create(county="Kericho", source_type="well", description="Some description here")
        ReportUpdate.objects.create(report=report, note="Internal only note", is_public=False)
        tracker = self.client.get(reverse("reports:track"), {"code": report.tracking_code})
        self.assertNotContains(tracker, "Internal only note")

    def test_csv_export_for_reviewer(self):
        self.submit()
        self.client.login(username="rev", password="secret~+removed!")
        response = self.client.get(reverse("reports:export_csv"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv")
        self.assertIn("tracking_code", response.content.decode())
