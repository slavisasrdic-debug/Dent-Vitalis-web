import base64
import os
import re
import smtplib
import ssl
import sys
from email.message import EmailMessage

MAILBOX = re.compile(r"[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+")
FALLBACK_REPORT = (
    "DentVitalis — NEPOTVRĐENO\n"
    "Dnevna provjera nije proizvela izvještaj. Provjeri zapis GitHub Actionsa."
)


def main():
    sender = os.environ.get("MONITOR_GMAIL_SENDER", "").strip()
    recipient = os.environ.get("MONITOR_MAILBOX", "").strip()
    password = os.environ.get("MONITOR_GMAIL_APP_PASSWORD", "").replace(" ", "")
    if (
        not MAILBOX.fullmatch(sender)
        or not MAILBOX.fullmatch(recipient)
        or not re.fullmatch(r"[A-Za-z0-9]{16}", password)
    ):
        print("Dostava nije konfigurirana. Provjeri postavke Gmaila i GitHuba.", file=sys.stderr)
        return 2

    encoded_report = os.environ.get("REPORT_BASE64", "")
    try:
        report = base64.b64decode(encoded_report, validate=True).decode("utf-8").strip()
    except ValueError:
        print("Izvještaj iz GitHub Actionsa nije valjan.", file=sys.stderr)
        return 1
    if not report:
        report = FALLBACK_REPORT

    message = EmailMessage()
    message["From"] = sender
    message["To"] = recipient
    message["Subject"] = report.splitlines()[0]
    message.set_content(report)

    try:
        with smtplib.SMTP_SSL(
            "smtp.gmail.com", 465, timeout=10, context=ssl.create_default_context()
        ) as smtp:
            smtp.login(sender, password)
            smtp.send_message(message)
    except smtplib.SMTPAuthenticationError:
        print("Gmail je odbio prijavu. Provjeri pošiljatelja i lozinku za aplikaciju.", file=sys.stderr)
        return 1
    except smtplib.SMTPRecipientsRefused:
        print("Gmail je odbio adresu primatelja.", file=sys.stderr)
        return 1
    except smtplib.SMTPResponseException as error:
        print(f"Gmail je odbio SMTP zahtjev (status {error.smtp_code}).", file=sys.stderr)
        return 1
    except OSError:
        print("Veza s Gmailom nije uspostavljena ili je prekinuta.", file=sys.stderr)
        return 1

    print("Gmail je prihvatio izvještaj za dostavu.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
