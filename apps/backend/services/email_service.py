import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import httpx
from core.config import get_settings


def send_email(to_email: str, subject: str, html_body: str, text_body: str) -> dict[str, str]:
    settings = get_settings()

    if settings.EMAIL_PROVIDER == "resend" and settings.RESEND_API_KEY:
        resp = httpx.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {settings.RESEND_API_KEY}", "Content-Type": "application/json"},
            json={"from": settings.SMTP_FROM, "to": [to_email], "subject": subject, "html": html_body, "text": text_body},
            timeout=15.0,
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"Email delivery failed: {resp.text}")
        return {"status": "sent", "provider": "resend"}

    if not settings.SMTP_USER or not settings.SMTP_PASS:
        raise RuntimeError("SMTP credentials are not configured.")

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = settings.SMTP_FROM
    msg["To"] = to_email
    msg.attach(MIMEText(text_body, "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    if settings.SMTP_PORT == 465:
        with smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as server:
            server.login(settings.SMTP_USER, settings.SMTP_PASS)
            server.sendmail(settings.SMTP_USER, [to_email], msg.as_string())
    else:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as server:
            server.starttls()
            server.login(settings.SMTP_USER, settings.SMTP_PASS)
            server.sendmail(settings.SMTP_USER, [to_email], msg.as_string())

    return {"status": "sent", "provider": "smtp"}


def send_verification_email(to_email: str, full_name: str, otp_code: str, verify_url: str) -> dict[str, str]:
    subject = f"Verify your Learnova account — Code {otp_code}"
    text_body = (
        f"Hi {full_name},\n\n"
        f"Welcome to Learnova! Your verification code is: {otp_code}\n\n"
        f"Or verify directly using this link: {verify_url}\n\n"
        "This code expires in 30 minutes."
    )
    html_body = f"""
    <div style="font-family:Inter,Arial,sans-serif;max-width:520px;margin:0 auto;padding:28px;border:1px solid #e2e8f0;border-radius:16px;background:#ffffff;color:#0f172a;">
      <div style="font-size:20px;font-weight:700;color:#4f46e5;margin-bottom:8px;">Learnova</div>
      <p style="font-size:14px;color:#475569;margin-top:0;">Upload Anything. Learn Everything. Prepare Smarter.</p>
      <hr style="border:none;border-top:1px solid #e2e8f0;margin:20px 0;" />
      <p style="font-size:15px;">Hi <strong>{full_name}</strong>,</p>
      <p style="font-size:14px;line-height:1.6;">Use the verification code below to activate your Learnova account:</p>
      <div style="text-align:center;margin:24px 0;">
        <span style="display:inline-block;padding:14px 28px;font-size:28px;font-weight:800;letter-spacing:6px;background:#eef2ff;color:#4338ca;border-radius:12px;">{otp_code}</span>
      </div>
      <p style="font-size:13px;color:#64748b;">Or click to verify automatically:</p>
      <p style="text-align:center;margin:18px 0;">
        <a href="{verify_url}" style="display:inline-block;padding:12px 24px;background:#4f46e5;color:#ffffff;text-decoration:none;border-radius:10px;font-weight:600;font-size:14px;">Verify Email Address</a>
      </p>
      <p style="font-size:12px;color:#94a3b8;margin-top:24px;">If you didn't request this, you can safely ignore this email.</p>
    </div>
    """
    return send_email(to_email, subject, html_body, text_body)


def send_password_reset_email(to_email: str, full_name: str, otp_code: str, reset_url: str) -> dict[str, str]:
    subject = f"Reset your Learnova password — Code {otp_code}"
    text_body = (
        f"Hi {full_name},\n\n"
        f"Your Learnova password reset code is: {otp_code}\n"
        f"Reset link: {reset_url}\n\n"
        "This code expires in 20 minutes."
    )
    html_body = f"""
    <div style="font-family:Inter,Arial,sans-serif;max-width:520px;margin:0 auto;padding:28px;border:1px solid #e2e8f0;border-radius:16px;background:#ffffff;color:#0f172a;">
      <div style="font-size:20px;font-weight:700;color:#4f46e5;margin-bottom:8px;">Learnova Password Reset</div>
      <p style="font-size:15px;">Hi <strong>{full_name}</strong>,</p>
      <p style="font-size:14px;line-height:1.6;">Enter this code to reset your password:</p>
      <div style="text-align:center;margin:24px 0;">
        <span style="display:inline-block;padding:14px 28px;font-size:28px;font-weight:800;letter-spacing:6px;background:#fef2f2;color:#b91c1c;border-radius:12px;">{otp_code}</span>
      </div>
      <p style="text-align:center;margin:18px 0;">
        <a href="{reset_url}" style="display:inline-block;padding:12px 24px;background:#0f172a;color:#ffffff;text-decoration:none;border-radius:10px;font-weight:600;font-size:14px;">Reset Password</a>
      </p>
      <p style="font-size:12px;color:#94a3b8;">Expires in 20 minutes.</p>
    </div>
    """
    return send_email(to_email, subject, html_body, text_body)
