import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException

from app import LoginData, calculate_attendance_analytics, get_attendance
from scraper import AttendanceError, LoginError


class AttendanceApiTests(unittest.TestCase):
    def test_blank_username_is_rejected_before_scraping(self):
        with patch("app.run_in_threadpool") as scrape:
            with self.assertRaises(HTTPException) as raised:
                asyncio.run(get_attendance(LoginData(username=" ", password="secret")))

        self.assertEqual(raised.exception.status_code, 422)
        self.assertEqual(raised.exception.detail, "Enter your college username.")
        scrape.assert_not_called()

    def test_login_failure_has_a_clear_client_error(self):
        with patch(
            "app.run_in_threadpool",
            new=AsyncMock(side_effect=LoginError("The portal rejected the login."))
        ):
            with self.assertRaises(HTTPException) as raised:
                asyncio.run(get_attendance(LoginData(username="student", password="secret")))

        self.assertEqual(raised.exception.status_code, 401)
        self.assertEqual(raised.exception.detail, "The portal rejected the login.")

    def test_portal_failure_has_a_clear_upstream_error(self):
        with patch(
            "app.run_in_threadpool",
            new=AsyncMock(side_effect=AttendanceError("The report did not load."))
        ):
            with self.assertRaises(HTTPException) as raised:
                asyncio.run(get_attendance(LoginData(username="student", password="secret")))

        self.assertEqual(raised.exception.status_code, 502)
        self.assertEqual(raised.exception.detail, "The report did not load.")

    def test_success_returns_subject_data_and_weighted_overall(self):
        subjects = [
            {"subject": "Math", "held": 4, "attended": 3, "percentage": 99.0},
            {"subject": "Science", "held": 6, "attended": 3, "percentage": 89.0}
        ]
        with patch("app.run_in_threadpool", new=AsyncMock(return_value=subjects)):
            result = asyncio.run(
                get_attendance(LoginData(username=" student ", password="secret"))
            )

        self.assertEqual(result["overall"], 60.0)
        self.assertEqual(result["total_subjects"], 2)
        self.assertEqual(result["total_held"], 10)
        self.assertEqual(result["total_attended"], 6)
        self.assertEqual(result["analytics"]["percentage"], 60.0)
        self.assertEqual(result["analytics"]["recovery_periods"], 6)
        self.assertEqual(result["analytics"]["projected_percentage"], 75.0)
        self.assertEqual(result["subjects"][0]["analytics"]["status"], "safe")
        self.assertEqual(result["subjects"][0]["percentage"], 75.0)
        self.assertEqual(result["subjects"][1]["analytics"]["status"], "shortage")
        self.assertEqual(result["subjects"][1]["analytics"]["recovery_periods"], 6)
        self.assertEqual(result["subjects"][1]["percentage"], 50.0)
        self.assertEqual(
            [
                {key: value for key, value in item.items() if key != "analytics"}
                for item in result["subjects"]
            ],
            [
                {"subject": "Math", "held": 4, "attended": 3, "percentage": 75.0},
                {"subject": "Science", "held": 6, "attended": 3, "percentage": 50.0}
            ]
        )

    def test_safe_skip_calculation_uses_period_counts_at_boundary(self):
        analytics = calculate_attendance_analytics(attended=77, total=100)

        self.assertEqual(analytics["percentage"], 77.0)
        self.assertEqual(analytics["safe_skip_periods"], 2)
        self.assertIsNone(analytics["recovery_periods"])
        self.assertEqual(analytics["status"], "safe")

    def test_exactly_75_percent_is_safe_but_has_no_skip_buffer(self):
        analytics = calculate_attendance_analytics(attended=3, total=4)

        self.assertEqual(analytics["percentage"], 75.0)
        self.assertEqual(analytics["safe_skip_periods"], 0)
        self.assertEqual(analytics["status"], "safe")

    def test_below_target_calculates_recovery_and_projection(self):
        analytics = calculate_attendance_analytics(attended=7, total=10)

        self.assertEqual(analytics["percentage"], 70.0)
        self.assertEqual(analytics["safe_skip_periods"], 0)
        self.assertEqual(analytics["recovery_periods"], 2)
        self.assertEqual(analytics["projected_percentage"], 75.0)
        self.assertEqual(analytics["status"], "shortage")

    def test_rounded_display_percentage_does_not_make_shortage_safe(self):
        analytics = calculate_attendance_analytics(attended=18749, total=25000)

        self.assertEqual(analytics["percentage"], 75.0)
        self.assertEqual(analytics["safe_skip_periods"], 0)
        self.assertEqual(analytics["recovery_periods"], 4)
        self.assertEqual(analytics["projected_percentage"], 75.0)
        self.assertEqual(analytics["status"], "shortage")

    def test_zero_periods_have_no_attendance_status_or_projection(self):
        analytics = calculate_attendance_analytics(attended=0, total=0)

        self.assertIsNone(analytics["percentage"])
        self.assertIsNone(analytics["safe_skip_periods"])
        self.assertIsNone(analytics["recovery_periods"])
        self.assertIsNone(analytics["projected_percentage"])
        self.assertEqual(analytics["status"], "no_data")


if __name__ == "__main__":
    unittest.main()
