"""Configurable SMTP email service for verification and password reset."""

from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import logging
import smtplib

from app.core.config import settings

logger = logging.getLogger(__name__)


def is_smtp_configured() -> bool:
    """Return True if required SMTP host and user settings are provided."""
    return bool(
        settings.SMTP_HOST
        and settings.SMTP_HOST != "smtp.example.com"
        and settings.SMTP_USER
        and settings.SMTP_USER != "placeholder@example.com"
    )


def send_email(
    *,
    to_email: str,
    subject: str,
    body_text: str,
    body_html: str | None = None,
) -> bool:
    """Send an email using configured SMTP settings, or log securely in dev mode."""
    if not is_smtp_configured():
        logger.info(
            "SMTP not configured. [DEV MODE SIMULATION] To: %s | Subject: %s | Content: %s",
            to_email,
            subject,
            body_text.replace("\n", " "),
        )
        return False

    message = MIMEMultipart("alternative")
    message["Subject"] = subject
    message["From"] = f"{settings.SMTP_FROM_NAME} <{settings.SMTP_FROM_EMAIL}>"
    message["To"] = to_email

    message.attach(MIMEText(body_text, "plain", "utf-8"))
    if body_html:
        message.attach(MIMEText(body_html, "html", "utf-8"))

    try:
        if settings.SMTP_PORT == 465:
            server = smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10)
        else:
            server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10)
            if settings.SMTP_TLS:
                server.starttls()

        if settings.SMTP_USER and settings.SMTP_PASSWORD:
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)

        server.send_message(message)
        server.quit()
        logger.info("Successfully delivered email to %s (Subject: %s)", to_email, subject)
        return True
    except Exception as exc:
        logger.error(
            "Failed to send email to %s via %s:%s - Error: %s",
            to_email,
            settings.SMTP_HOST,
            settings.SMTP_PORT,
            str(exc),
        )
        return False


def send_verification_email(
    *,
    to_email: str,
    full_name: str,
    code: str,
) -> dict[str, str | bool]:
    """Dispatch email verification code to user."""
    subject = "Verify your Shikhbe Shobai LMS account"
    body_text = (
        f"Hello {full_name},\n\n"
        f"Thank you for registering on Shikhbe Shobai LMS.\n\n"
        f"Your 6-digit email verification code is: {code}\n\n"
        f"This code will expire in {settings.VERIFICATION_CODE_EXPIRE_MINUTES} minutes.\n"
        "If you did not register for this account, please ignore this email.\n\n"
        "— Team Shikhbe Shobai"
    )

    body_html = f"""<!DOCTYPE html>
<html>
<body style="font-family: sans-serif; line-height: 1.6; color: #1f2937;">
  <div style="max-width: 540px; margin: 0 auto; padding: 24px; border: 1px solid #e5e7eb; rounded: 12px;">
    <h2 style="color: #6b4226;">Welcome to Shikhbe Shobai LMS</h2>
    <p>Hello <strong>{full_name}</strong>,</p>
    <p>Please use the following 6-digit verification code to activate your student account:</p>
    <div style="background-color: #f3f4f6; padding: 16px; text-align: center; font-size: 28px; font-weight: bold; letter-spacing: 6px; color: #6b4226; margin: 20px 0; border-radius: 8px;">
      {code}
    </div>
    <p style="font-size: 13px; color: #6b7280;">This code expires in {settings.VERIFICATION_CODE_EXPIRE_MINUTES} minutes. If you did not register, ignore this email.</p>
  </div>
</body>
</html>"""

    delivered = send_email(
        to_email=to_email,
        subject=subject,
        body_text=body_text,
        body_html=body_html,
    )

    return {
        "delivered": delivered,
        "mode": "smtp" if delivered else "dev_simulation",
    }


def send_password_reset_email(
    *,
    to_email: str,
    full_name: str,
    code: str,
) -> dict[str, str | bool]:
    """Dispatch password reset code to user."""
    subject = "Password Reset Instructions — Shikhbe Shobai LMS"
    body_text = (
        f"Hello {full_name},\n\n"
        "We received a request to reset your Shikhbe Shobai account password.\n\n"
        f"Your 6-digit password reset code is: {code}\n\n"
        f"This code will expire in {settings.PASSWORD_RESET_CODE_EXPIRE_MINUTES} minutes.\n"
        "If you did not request this, your password remains unchanged. Please secure your account.\n\n"
        "— Team Shikhbe Shobai"
    )

    body_html = f"""<!DOCTYPE html>
<html>
<body style="font-family: sans-serif; line-height: 1.6; color: #1f2937;">
  <div style="max-width: 540px; margin: 0 auto; padding: 24px; border: 1px solid #e5e7eb; border-radius: 12px;">
    <h2 style="color: #6b4226;">Password Reset Request</h2>
    <p>Hello <strong>{full_name}</strong>,</p>
    <p>Use the following 6-digit code to complete your password reset:</p>
    <div style="background-color: #f3f4f6; padding: 16px; text-align: center; font-size: 28px; font-weight: bold; letter-spacing: 6px; color: #6b4226; margin: 20px 0; border-radius: 8px;">
      {code}
    </div>
    <p style="font-size: 13px; color: #6b7280;">This code expires in {settings.PASSWORD_RESET_CODE_EXPIRE_MINUTES} minutes. Never share this code with anyone.</p>
  </div>
</body>
</html>"""

    delivered = send_email(
        to_email=to_email,
        subject=subject,
        body_text=body_text,
        body_html=body_html,
    )

    return {
        "delivered": delivered,
        "mode": "smtp" if delivered else "dev_simulation",
    }
