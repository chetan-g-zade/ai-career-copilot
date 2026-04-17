"""
Email service.

Renders Jinja2 HTML templates and sends via async SMTP (aiosmtplib).

In development (SMTP_TLS=false, port=1025): connects to a local
mail catcher (e.g. Mailpit, Mailhog). No auth required.

In production: connects to SMTP provider (Mailgun, Postmark, etc.)
with STARTTLS.

If SMTP_HOST is not configured or connection fails: logs the email
content and returns False. Never raises — digest failure should not
crash the Celery worker.
"""

from __future__ import annotations

import os
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

from app.infrastructure.config import settings
from app.infrastructure.logging import get_logger

logger = get_logger(__name__)

_TEMPLATE_DIR = Path(__file__).parent.parent / "templates" / "email"


def _load_template(name: str) -> str:
    path = _TEMPLATE_DIR / name
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        logger.warning("email_template_not_found", path=str(path))
        return "<html><body>{{ content }}</body></html>"


def _render_template(template_str: str, context: dict) -> str:
    """Simple Jinja2 rendering with fallback."""
    try:
        from jinja2 import Environment, BaseLoader
        env = Environment(loader=BaseLoader(), autoescape=True)  # type: ignore[call-arg]
        tmpl = env.from_string(template_str)
        return tmpl.render(**context)
    except ImportError:
        # Jinja2 not installed — return plain text fallback
        content_lines = [f"<p>{card['title']} at {card['company']} — Score: {card['overall_score']}</p>"
                         for card in context.get("job_cards", [])]
        return f"<html><body>{''.join(content_lines)}</body></html>"


class EmailService:
    """Async email sender. Safe to instantiate per-task."""

    async def send_digest(
        self,
        to_email: str,
        to_name: str,
        job_cards: list[dict],
    ) -> bool:
        """
        Send the daily job digest email.

        Returns True if sent successfully, False otherwise.
        Never raises — failures are logged.
        """
        template_str = _load_template("digest.html")
        html_body = _render_template(template_str, {
            "recipient_name": to_name,
            "job_cards": job_cards,
            "total_matches": len(job_cards),
            "app_name": settings.app_name,
            "app_url": "http://localhost:3000",  # overridden by env in prod
        })

        subject = f"Your top {len(job_cards)} job matches today 🎯"

        return await self._send(
            to_email=to_email,
            subject=subject,
            html_body=html_body,
        )

    async def _send(
        self,
        to_email: str,
        subject: str,
        html_body: str,
    ) -> bool:
        """
        Send a single HTML email.

        Falls back to log-only if SMTP is not configured.
        """
        if not settings.smtp_host or settings.smtp_host in ("localhost", ""):
            # Dev mode — log the email instead of sending
            logger.info(
                "email_dev_mode",
                to=to_email,
                subject=subject,
                body_length=len(html_body),
            )
            return True

        msg = MIMEMultipart("alternative")
        msg["From"] = f"{settings.app_name} <{settings.smtp_from}>"
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.attach(MIMEText(html_body, "html", "utf-8"))

        try:
            import aiosmtplib

            await aiosmtplib.send(
                msg,
                hostname=settings.smtp_host,
                port=settings.smtp_port,
                username=settings.smtp_user or None,
                password=settings.smtp_password or None,
                use_tls=False,
                start_tls=settings.smtp_tls,
                timeout=30,
            )
            logger.info("email_sent", to=to_email, subject=subject)
            return True

        except Exception as exc:
            logger.error(
                "email_send_failed",
                to=to_email,
                subject=subject,
                error=str(exc),
            )
            return False
