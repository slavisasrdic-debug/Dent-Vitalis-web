import base64
import json
import os
import re
import smtplib
import ssl
import sys
from datetime import datetime
from email.message import EmailMessage
from html import escape
from zoneinfo import ZoneInfo

MAILBOX = re.compile(r"[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+")
ZAGREB = ZoneInfo("Europe/Zagreb")
HEADINGS = {
    "OK": ("Sve provjere prošle", "#166534"),
    "PROBLEM": ("Jedna ili više provjera nisu prošle", "#991b1b"),
    "NEPOTVRĐENO": ("Provjera nije dovršena", "#854d0e"),
}
CHECK_AREAS = {
    "Aktivna revizija": "aktivna revizija",
    "Naslovnica i HTTPS": "naslovnica i HTTPS",
    "Kontakt i obrazac": "kontaktne stranice",
    "Tokeni obrasca i sesija": "sesija i rute obrasca",
    "PHP ruta obrasca prije slanja": "sesija i rute obrasca",
    "Obrazac na desktopu": "obrazac na računalu i mobitelu",
    "Kontaktni popup na mobitelu": "obrazac na računalu i mobitelu",
    "Upute tražilicama": "robots.txt i sitemap",
    "Sitemap": "robots.txt i sitemap",
    "Hrvatski XML cjenik": "XML cjenik",
}


def decode_report(encoded, checks_result):
    if not encoded:
        reason = {
            "cancelled": "GitHub Actions je prekinuo provjeru prije izvještaja.",
            "failure": "Provjera je završila pogreškom prije izrade izvještaja.",
            "skipped": "GitHub Actions je preskočio provjeru.",
        }.get(checks_result, "Dnevna provjera nije proizvela izvještaj.")
        return None, reason

    try:
        report = json.loads(base64.b64decode(encoded, validate=True).decode("utf-8"))
    except ValueError:
        return None, "Rezultat iz GitHub Actionsa nije čitljiv."
    checks = report.get("checks") if isinstance(report, dict) else None
    if (
        not isinstance(checks, list)
        or not checks
        or any(
            not isinstance(check, dict)
            or check.get("status") not in ("OK", "PAD", "NEPOTVRĐENO")
            or not all(
                isinstance(check.get(field), str)
                for field in ("label", "path", "detail")
            )
            for check in checks
        )
    ):
        return None, "Izvještaj nema potpune rezultate provjera."
    return report, ""


def report_time(report):
    try:
        started = datetime.fromisoformat((report or {}).get("started", ""))
        if started.tzinfo is not None:
            return f"Vrijeme provjere {started.astimezone(ZAGREB):%d.%m.%Y. %H:%M} (Europe/Zagreb)"
    except (TypeError, ValueError):
        pass
    return f"Vrijeme izvještaja {datetime.now(ZAGREB):%d.%m.%Y. %H:%M} (Europe/Zagreb)"


def format_report(report, fallback_reason, run_url):
    checks = report["checks"] if report else []
    failed = [check for check in checks if check["status"] == "PAD"]
    unconfirmed = [check for check in checks if check["status"] == "NEPOTVRĐENO"]
    if failed:
        status = "PROBLEM"
    elif unconfirmed or not report:
        status = "NEPOTVRĐENO"
    else:
        status = "OK"

    heading, color = HEADINGS[status]
    title = f"{status} — {heading}"
    subject = f"{status} — DentVitalis — {heading}"
    plain = [title, ""]
    body = [
        f'<h1 style="margin:0;padding:16px;background-color:{color};'
        f'color:#fff;font-size:21px;line-height:1.35">{escape(title)}</h1>',
        '<div style="padding:16px">',
    ]

    if status == "OK":
        count = f"Prošlo {len(checks)} od {len(checks)} provjera."
        labels = (check["label"].split(" (", 1)[0] for check in checks)
        areas = ", ".join(
            dict.fromkeys(CHECK_AREAS.get(label, label) for label in labels)
        )
        summary = f"Provjereno — {areas}."
        plain.extend([count, summary, ""])
        body.extend([f"<p><strong>{count}</strong></p>", f"<p>{escape(summary)}</p>"])

    if not report:
        plain.extend([fallback_reason, ""])
        body.append(f"<p>{escape(fallback_reason)}</p>")

    for section, items in (("", failed), ("Nepotvrđene provjere", unconfirmed)):
        if not items:
            continue
        if section:
            plain.append(section)
            body.append(f'<h2 style="font-size:17px">{section}</h2>')
        body.append('<ul style="padding-left:22px">')
        for check in items:
            label, path, detail = (
                check[field] for field in ("label", "path", "detail")
            )
            plain.append(f"- {label} ({path}) — {detail}")
            body.append(
                f'<li style="margin-bottom:8px;overflow-wrap:anywhere">'
                f"<strong>{escape(label)}</strong> <code>{escape(path)}</code>"
                f"<br>{escape(detail)}</li>"
            )
        plain.append("")
        body.append("</ul>")

    metadata = [report_time(report)]
    revision = report.get("revision") if report else None
    if isinstance(revision, str) and revision:
        metadata.append(f"Aktivna revizija {revision}")
    plain.extend(metadata)
    body.append("<p>" + "<br>".join(escape(line) for line in metadata) + "</p>")
    if run_url:
        plain.extend(["", "Puni GitHub Actions zapis", run_url])
        body.append(
            f'<p><a href="{escape(run_url, quote=True)}">Puni GitHub Actions zapis</a></p>'
        )
    html = (
        '<!doctype html><html lang="hr"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "</head><body>"
        '<div style="max-width:580px;margin:0 auto;font:16px/1.5 Arial,sans-serif;color:#17212b">'
        + "".join(body)
        + "</div></div></body></html>"
    )
    return subject, "\n".join(plain), html


def main():
    sender = os.environ.get("MONITOR_GMAIL_SENDER", "").strip()
    recipient = os.environ.get("MONITOR_MAILBOX", "").strip()
    additional_recipient = os.environ.get("MONITOR_ADDITIONAL_MAILBOX", "").strip()
    password = os.environ.get("MONITOR_GMAIL_APP_PASSWORD", "").replace(" ", "")
    if (
        not MAILBOX.fullmatch(sender)
        or not MAILBOX.fullmatch(recipient)
        or (additional_recipient and not MAILBOX.fullmatch(additional_recipient))
        or not re.fullmatch(r"[A-Za-z0-9]{16}", password)
    ):
        print(
            "Dostava nije konfigurirana. Provjeri postavke Gmaila i GitHuba.",
            file=sys.stderr,
        )
        return 2

    report, fallback_reason = decode_report(
        os.environ.get("REPORT_BASE64", ""), os.environ.get("CHECKS_RESULT", "")
    )
    subject, plain, html = format_report(
        report, fallback_reason, os.environ.get("REPORT_RUN_URL", "")
    )

    message = EmailMessage()
    message["From"] = sender
    message["To"] = recipient
    if additional_recipient and additional_recipient.casefold() != recipient.casefold():
        message["Cc"] = additional_recipient
    message["Subject"] = subject
    message.set_content(plain)
    message.add_alternative(html, subtype="html")

    try:
        with smtplib.SMTP_SSL(
            "smtp.gmail.com", 465, timeout=10, context=ssl.create_default_context()
        ) as smtp:
            smtp.login(sender, password)
            if smtp.send_message(message):
                print(
                    "Gmail je odbio slanje jednom ili više primatelja.", file=sys.stderr
                )
                return 1
    except smtplib.SMTPAuthenticationError:
        print(
            "Gmail je odbio prijavu. Provjeri pošiljatelja i lozinku za aplikaciju.",
            file=sys.stderr,
        )
        return 1
    except smtplib.SMTPRecipientsRefused:
        print("Gmail je odbio adresu primatelja.", file=sys.stderr)
        return 1
    except smtplib.SMTPResponseException as error:
        print(
            f"Gmail je odbio SMTP zahtjev (status {error.smtp_code}).", file=sys.stderr
        )
        return 1
    except OSError:
        print("Veza s Gmailom nije uspostavljena ili je prekinuta.", file=sys.stderr)
        return 1

    print("Gmail je prihvatio izvještaj za dostavu.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
