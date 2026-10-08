from __future__ import annotations

from typing import TYPE_CHECKING
import smtplib
import ssl
from email.message import EmailMessage
from datetime import datetime

if TYPE_CHECKING:
    from core import Application

class EmailManager:
    def __init__(self, app: Application):
        self.app = app

    async def get_available_account(self) -> SmtpAccountModel | None:
        """Select an active SMTP account that has monthly remaining quota."""
        from base.models.smtp_model import SmtpAccountModel
        from sqlalchemy import select
        
        current_month = datetime.now().strftime("%Y-%m")
        
        async with self.app.db.get_session() as session:
            stmt = select(SmtpAccountModel).filter_by(is_active=True).order_by(SmtpAccountModel.created_at)
            res = await session.execute(stmt)
            accounts = list(res.scalars().all())
            
            for acc in accounts:
                # Reset counter if month has changed
                if acc.last_reset_month != current_month:
                    acc.last_reset_month = current_month
                    acc.sent_this_month = 0
                    session.add(acc)
                    await session.commit()
                
                # Check limits
                if acc.sent_this_month < acc.max_per_month:
                    return acc
            return None

    async def send_message(self, to: str | list[str], subject: str, body: str, options: dict | None = None, provider: str | None = None):
        """Send an email using configured SMTP accounts, Amazon SES, Postfix, or custom module delegation via MailService."""
        # Si mail_service est initialisé sur Application, déléguer pour bénéficier du multi-backend
        mail_facade = getattr(self.app, "mail_service", None)
        if mail_facade:
            from core.mail.message import MailMessage
            recipients = to if isinstance(to, list) else [to]
            is_html = (options and options.get("is_html")) or ("<html" in body.lower() or "<p>" in body.lower())
            msg = MailMessage(
                subject=subject,
                sender=(options.get("from") or options.get("sender")) if options else None,
                to=recipients,
                text_body=None if is_html else body,
                html_body=body if is_html else None,
                cc=options.get("cc") if options else None,
                bcc=options.get("bcc") if options else None,
                reply_to=options.get("reply_to") if options else None,
            )
            return await mail_facade.send(msg, provider=provider)

        email_mode = getattr(self.app.config, "EMAIL_MODE", "smtp")
        if email_mode == "custom_module":
            target_module = getattr(self.app.config, "CUSTOM_EMAIL_MODULE", "")
            if not target_module:
                raise ValueError("Aucun module personnalisé n'est configuré pour l'envoi d'email.")
            payload = {
                "to": to,
                "subject": subject,
                "body": body,
                "options": options or {}
            }
            return await self.app.hook_manager.action.execute(target_module, "email_send", payload)

        from base.models.smtp_model import SmtpAccountModel
        from sqlalchemy import select
        
        acc = await self.get_available_account()
        if not acc:
            raise ValueError("Aucun compte SMTP actif n'est disponible (limite d'envoi atteinte ou aucun compte configuré).")
            
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = acc.from_email
        msg["To"] = ", ".join(to) if isinstance(to, list) else to
        msg.set_content(body)
        
        # Connect and send
        def _send():
            if acc.encryption == "ssl":
                context = ssl.create_default_context()
                server = smtplib.SMTP_SSL(acc.host, acc.port, context=context)
            else:
                server = smtplib.SMTP(acc.host, acc.port)
                if acc.encryption == "tls":
                    server.starttls()
            
            if acc.username and acc.password:
                server.login(acc.username, acc.password)
                
            server.send_message(msg)
            server.quit()
            
        # Run in executor to prevent blocking the event loop
        import asyncio
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, _send)
        
        # Increment sent count
        async with self.app.db.get_session() as session:
            stmt = select(SmtpAccountModel).filter_by(smtp_id=acc.smtp_id)
            res = await session.execute(stmt)
            db_acc = res.scalars().first()
            if db_acc:
                db_acc.sent_this_month += 1
                await session.commit()