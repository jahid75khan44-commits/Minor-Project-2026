import smtplib
import ssl
from email.message import EmailMessage
from urllib.parse import quote

from app.core.config import settings


class EmailDeliveryError(Exception):
    pass


class EmailService:
    @staticmethod
    def is_configured() -> bool:
        return bool(
            settings.SMTP_HOST.strip()
            and settings.SMTP_FROM_EMAIL.strip()
            and settings.SMTP_USE_SSL != settings.SMTP_STARTTLS
            and bool(settings.SMTP_USERNAME) == bool(settings.SMTP_PASSWORD)
        )

    @staticmethod
    def send_password_reset_email(recipient: str, token: str) -> None:
        if not EmailService.is_configured():
            raise EmailDeliveryError("SMTP is not configured.")
        if settings.SMTP_USE_SSL and settings.SMTP_STARTTLS:
            raise EmailDeliveryError("Configure either SMTP SSL or STARTTLS, not both.")
        if bool(settings.SMTP_USERNAME) != bool(settings.SMTP_PASSWORD):
            raise EmailDeliveryError("Both SMTP username and password must be configured.")

        reset_url = (
            f"{settings.FRONTEND_URL.rstrip('/')}/?reset_token={quote(token, safe='')}"
        )
        message = EmailMessage()
        message["Subject"] = "Reset your WeatherGPT password"
        message["From"] = settings.SMTP_FROM_EMAIL
        message["To"] = recipient
        message.set_content(
            "We received a request to reset your WeatherGPT password.\n\n"
            f"Use this link within {settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES} minutes:\n"
            f"{reset_url}\n\n"
            "If you did not request this, you can ignore this email."
        )

        try:
            if settings.SMTP_USE_SSL:
                with smtplib.SMTP_SSL(
                    settings.SMTP_HOST,
                    settings.SMTP_PORT,
                    timeout=10,
                    context=ssl.create_default_context(),
                ) as smtp:
                    if settings.SMTP_USERNAME:
                        smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                    smtp.send_message(message)
            else:
                with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as smtp:
                    if settings.SMTP_STARTTLS:
                        smtp.starttls(context=ssl.create_default_context())
                    if settings.SMTP_USERNAME:
                        smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                    smtp.send_message(message)
        except (OSError, smtplib.SMTPException, UnicodeError, ValueError) as exc:
            raise EmailDeliveryError("Password reset email could not be delivered.") from exc


email_service = EmailService()
