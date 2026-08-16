"""The one SMTP-sending implementation, shared by all three paradigms.

Sends through the configured relay (the M365/Exchange SMTP relay, per
DESIGN.md). There's nothing paradigm-specific about calling smtplib, so
this stays a single plain function rather than three copies.
"""
import smtplib
from email.message import EmailMessage


def send_email(to_address, subject, body, config):
    """Send a plain-text email through the configured SMTP relay.

    Args:
        to_address: Recipient email address.
        subject: Email subject line.
        body: Plain-text email body.
        config: Merged config dict; reads `smtp_relay`, `smtp_port`, and
            optionally `smtp_username`/`smtp_password` and `from_address`.
    """
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = config.get("from_address", "no-reply@itas.ca")
    message["To"] = to_address
    message.set_content(body)

    with smtplib.SMTP(
        config.get("smtp_relay", "smtp.office365.com"),
        config.get("smtp_port", 587),
    ) as smtp:
        smtp.starttls()
        smtp_username = config.get("smtp_username")
        smtp_password = config.get("smtp_password")
        if smtp_username and smtp_password:
            smtp.login(smtp_username, smtp_password)
        smtp.send_message(message)
