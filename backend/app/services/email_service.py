"""
Email Dispatcher Service
Handles HTML transactional emails and OTP delivery via SMTP with graceful local logging
"""

import logging
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional
from app.core.config import settings

logger = logging.getLogger("auth_app.email")


def generate_otp_email_html(otp_code: str, purpose: str = "email_verification") -> str:
    """Generate modern, responsive HTML email template for Shikhbe Shobai LMS."""
    purpose_title = (
        "Email Address Verification"
        if purpose == "email_verification"
        else "Password Reset Verification"
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{purpose_title}</title>
</head>
<body style="margin: 0; padding: 0; background-color: #faf6f0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; color: #231a12;">
  <table width="100%" border="0" cellspacing="0" cellpadding="0" style="background-color: #faf6f0; padding: 40px 16px;">
    <tr>
      <td align="center">
        <table width="100%" max-width="540" border="0" cellspacing="0" cellpadding="0" style="max-width: 540px; background-color: #ffffff; border-radius: 16px; overflow: hidden; box-shadow: 0 4px 24px rgba(107, 66, 38, 0.08); border: 1px solid #ebd9c8;">
          <!-- Top Accent Brand Bar -->
          <tr>
            <td style="height: 6px; background: linear-gradient(90deg, #6b4226 0%, #b8621b 50%, #2f6b55 100%);"></td>
          </tr>
          <!-- Body Content -->
          <tr>
            <td style="padding: 36px 32px; text-align: center;">
              <h2 style="margin: 0 0 8px 0; color: #6b4226; font-size: 24px; font-weight: 700;">Shikhbe Shobai LMS</h2>
              <p style="margin: 0 0 24px 0; color: #7f6e62; font-size: 14px;">{purpose_title}</p>
              
              <p style="margin: 0 0 24px 0; color: #493e36; font-size: 15px; line-height: 1.6;">
                Use the one-time verification code below to verify your learner account. This code is confidential and valid for <strong>{settings.OTP_EXPIRE_MINUTES} minutes</strong>.
              </p>
              
              <!-- OTP Box -->
              <div style="background-color: #f6eee5; border: 2px dashed #b8621b; border-radius: 12px; padding: 18px 24px; margin: 24px 0; display: inline-block;">
                <span style="font-family: monospace, Courier; font-size: 34px; letter-spacing: 8px; font-weight: 700; color: #6b4226;">
                  {otp_code}
                </span>
              </div>

              <p style="margin: 24px 0 0 0; color: #a19083; font-size: 13px; line-height: 1.5;">
                If you did not request this code, please safely disregard this email or contact support@shikhbeshobai.com.
              </p>
            </td>
          </tr>
          <!-- Footer -->
          <tr>
            <td style="background-color: #f6eee5; padding: 16px 24px; text-align: center; border-top: 1px solid #ebd9c8;">
              <p style="margin: 0; font-size: 12px; color: #7f6e62;">
                © 2026 Shikhbe Shobai Solutions Ltd. Banani, Dhaka, Bangladesh.
              </p>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""


def send_otp_email(
    recipient_email: str,
    otp_code: str,
    purpose: str = "email_verification",
) -> bool:
    """
    Send OTP verification email.
    If SMTP credentials are provided, dispatches via SMTP.
    Always logs securely to server console for local testing.
    """
    subject = (
        f"Your Shikhbe Shobai Verification Code: {otp_code}"
        if purpose == "email_verification"
        else f"Reset Password Code: {otp_code}"
    )

    # Clean, prominent console logging for local testing
    print(
        f"\n"
        f"============================================================\n"
        f"[EMAIL DISPATCHER - SHIKHBE SHOBAI LMS]\n"
        f"To: {recipient_email}\n"
        f"Subject: {subject}\n"
        f"OTP Verification Code: {otp_code}\n"
        f"Validity: {settings.OTP_EXPIRE_MINUTES} Minutes\n"
        f"============================================================\n",
        flush=True,
    )

    if settings.SMTP_HOST and settings.SMTP_USER and settings.SMTP_PASSWORD:
        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = f"{settings.EMAILS_FROM_NAME} <{settings.EMAILS_FROM_EMAIL}>"
            msg["To"] = recipient_email

            text_content = f"Your Shikhbe Shobai verification code is: {otp_code}. Valid for {settings.OTP_EXPIRE_MINUTES} minutes."
            html_content = generate_otp_email_html(otp_code, purpose)

            msg.attach(MIMEText(text_content, "plain"))
            msg.attach(MIMEText(html_content, "html"))

            if settings.SMTP_PORT == 465:
                server = smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT)
            else:
                server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT)
                server.starttls()

            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)
            server.quit()
            logger.info(f"OTP email delivered to {recipient_email} via SMTP.")
            return True
        except Exception as smtp_exc:
            logger.error(f"Failed to deliver email via SMTP to {recipient_email}: {smtp_exc}")
            return False

    return True
