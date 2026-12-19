"""Password-reset email sender. Console test mode by default."""
import smtplib
from email.message import EmailMessage
from .config import Config

def smtp_configured():
    return bool(Config.SMTP_HOST and Config.SMTP_USER and Config.SMTP_PASS)

def send_password_reset_email(to_email, reset_url):
    subject = "Reset your Wanderly password"
    text = (
        f"Hello,\n\nWe received a request to reset your Wanderly password.\n\n"
        f"Open this link to choose a new password (valid for {Config.RESET_TOKEN_TTL_MINUTES} minutes):\n"
        f"{reset_url}\n\nIf you did not request this, you can ignore this email.\n\n— Wanderly"
    )
    html = (
        "<p>Hello,</p><p>We received a request to reset your Wanderly password.</p>"
        f"<p><a href=\"{reset_url}\">Click here to reset your password</a> "
        f"(valid for {Config.RESET_TOKEN_TTL_MINUTES} minutes).</p>"
        "<p>If you did not request this, you can ignore this email.</p><p>— Wanderly</p>"
    )

    if not smtp_configured():
        print("\n📧 [TEST MODE] Password reset email (SMTP not configured)", flush=True)
        print(f"   To: {to_email}", flush=True)
        print(f"   Subject: {subject}", flush=True)
        print(f"   Reset URL: {reset_url}\n", flush=True)
        return {"delivered": False, "test_mode": True}

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = Config.SMTP_FROM
    msg["To"] = to_email
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")

    with smtplib.SMTP(Config.SMTP_HOST, Config.SMTP_PORT) as server:
        server.starttls()
        server.login(Config.SMTP_USER, Config.SMTP_PASS)
        server.send_message(msg)
    return {"delivered": True, "test_mode": False}
