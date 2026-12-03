import base64
import json
import os
import runpy
import unittest
from pathlib import Path
from unittest.mock import patch

mailer = runpy.run_path(Path(__file__).with_name("email-health-report.py"))
RUN_URL = "https://github.com/slavisasrdic-debug/Dent-Vitalis-web/actions/runs/123"
HOME = {
    "label": "Naslovnica i HTTPS",
    "path": "/",
    "status": "OK",
    "detail": "HTTP 200 i sadržaj DentVitalisa.",
}
FAILED = {
    "label": "Tokeni i sesija",
    "path": "/form-tokens",
    "status": "PAD",
    "detail": "HTTP 404 umjesto 200.",
}
UNCONFIRMED = {
    "label": "Kontaktni popup na mobitelu",
    "path": "/hr",
    "status": "NEPOTVRĐENO",
    "detail": "Preglednik je zaustavljen na provjeri pristupa.",
}


def encode(*checks):
    report = {
        "started": "2026-12-03T07:15:00.000Z",
        "revision": "test-revision",
        "checks": checks,
    }
    return base64.b64encode(json.dumps(report, ensure_ascii=False).encode()).decode()


class ReportTest(unittest.TestCase):
    def render(self, encoded, result="success"):
        report, reason = mailer["decode_report"](encoded, result)
        return mailer["format_report"](report, reason, RUN_URL)

    def test_healthy_report_summarizes_without_listing_passing_checks(self):
        contact = {
            "label": "Kontakt i obrazac (HR)",
            **{k: HOME[k] for k in ("path", "status", "detail")},
        }
        subject, plain, html = self.render(encode(HOME, contact))
        self.assertTrue(subject.startswith("OK — DentVitalis"))
        self.assertTrue(plain.startswith("OK — Sve provjere prošle"))
        for body in (plain, html):
            self.assertIn("2 od 2", body)
            self.assertIn("naslovnica i HTTPS, kontaktne stranice", body)
            self.assertNotIn(HOME["detail"], body)
            self.assertIn("03.12.2026. 08:15", body)
            self.assertIn("test-revision", body)
            self.assertIn(RUN_URL, body)
        self.assertIn("#166534", html)
        self.assertIn('name="viewport"', html)

    def test_failure_leads_and_unconfirmed_checks_are_separate(self):
        subject, plain, html = self.render(encode(HOME, UNCONFIRMED, FAILED), "failure")
        self.assertTrue(subject.startswith("PROBLEM"))
        self.assertTrue(plain.startswith("PROBLEM"))
        for body in (plain, html):
            self.assertLess(
                body.index(FAILED["detail"]), body.index("Nepotvrđene provjere")
            )
            self.assertLess(
                body.index("Nepotvrđene provjere"), body.index(UNCONFIRMED["detail"])
            )
            self.assertNotIn(HOME["detail"], body)
            self.assertIn(FAILED["path"], body)
        self.assertIn("#991b1b", html)

    def test_unconfirmed_report_shows_reason_and_escapes_text(self):
        check = {**UNCONFIRMED, "detail": "Ograničenje <automatizirani preglednik>."}
        subject, plain, html = self.render(encode(HOME, check), "failure")
        self.assertTrue(subject.startswith("NEPOTVRĐENO"))
        self.assertTrue(plain.startswith("NEPOTVRĐENO"))
        self.assertIn(check["detail"], plain)
        self.assertIn("&lt;automatizirani preglednik&gt;", html)
        self.assertIn("#854d0e", html)

    def test_missing_and_unreadable_report_use_unconfirmed_status(self):
        for value, reason in (
            ("", "Provjera je završila pogreškom prije izrade izvještaja."),
            ("invalid-base64!", "Rezultat iz GitHub Actionsa nije čitljiv."),
        ):
            with self.subTest(value=value):
                subject, plain, html = self.render(value, "failure")
                self.assertTrue(subject.startswith("NEPOTVRĐENO"))
                for body in (plain, html):
                    self.assertIn(reason, body)
                    self.assertIn("Vrijeme izvještaja", body)
                    self.assertNotIn("Aktivna revizija", body)
                    self.assertIn(RUN_URL, body)

    def test_message_sends_both_parts_to_two_recipients(self):
        settings = {
            "MONITOR_GMAIL_SENDER": "sender@example.com",
            "MONITOR_MAILBOX": "primary@example.com",
            "MONITOR_ADDITIONAL_MAILBOX": "secondary@example.com",
            "MONITOR_GMAIL_APP_PASSWORD": "fake appp assw ord1",
            "REPORT_BASE64": encode(HOME),
            "REPORT_RUN_URL": RUN_URL,
        }
        with patch.dict(os.environ, settings, clear=True), patch(
            "smtplib.SMTP_SSL"
        ) as smtp, patch("builtins.print"):
            send = smtp.return_value.__enter__.return_value.send_message
            send.return_value = {}
            self.assertEqual(mailer["main"](), 0)
            message = send.call_args.args[0]
            self.assertEqual(message["To"], settings["MONITOR_MAILBOX"])
            self.assertEqual(message["Cc"], settings["MONITOR_ADDITIONAL_MAILBOX"])
            self.assertEqual(
                [part.get_content_type() for part in message.iter_parts()],
                ["text/plain", "text/html"],
            )
            send.return_value = {
                settings["MONITOR_ADDITIONAL_MAILBOX"]: (550, b"refused")
            }
            self.assertEqual(mailer["main"](), 1)


if __name__ == "__main__":
    unittest.main()
