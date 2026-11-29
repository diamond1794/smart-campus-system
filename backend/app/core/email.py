import logging
import smtplib
import ssl
from email.message import EmailMessage

from app.core.config import settings

logger = logging.getLogger(__name__)


class MailDeliveryError(Exception):
    """SMTP configuration or delivery failed."""


def send_otp_email(email: str, code: str, purpose: str) -> None:
    if not settings.smtp_username or not settings.smtp_app_password:
        raise MailDeliveryError("Gmail SMTP is not configured")

    if purpose == "email_verification":
        subject = "Verify your STU Smart Campus email"
        action = "finish creating your student account"
    else:
        subject = "Reset your STU Smart Campus password"
        action = "reset your password"
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.smtp_from_email or settings.smtp_username
    message["To"] = email
    message.set_content(
        f"Your verification code is {code}.\n\n"
        f"Use it within {settings.otp_expiry_minutes} minutes to {action}. "
        "If you did not request this, you can ignore this message."
    )

    smtp = None
    try:
        context = ssl.create_default_context()
        smtp = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15)
        smtp.ehlo()
        smtp.starttls(context=context)
        smtp.ehlo()
        smtp.login(settings.smtp_username.strip(), settings.smtp_app_password.replace(" ", ""))
        refused = smtp.send_message(message)
        if refused:
            raise smtplib.SMTPRecipientsRefused(refused)
    except (OSError, smtplib.SMTPException) as exc:
        logger.warning("OTP email delivery failed (%s)", type(exc).__name__)
        raise MailDeliveryError("Could not send email right now") from exc
    finally:
        if smtp is not None:
            try:
                smtp.quit()
            except smtplib.SMTPServerDisconnected:
                # Some SMTP servers close the socket after accepting DATA. Do not
                # turn an already accepted verification message into a signup error.
                logger.debug("SMTP connection closed during graceful shutdown")
            except (OSError, smtplib.SMTPException) as exc:
                logger.debug("SMTP connection cleanup failed (%s)", type(exc).__name__)
