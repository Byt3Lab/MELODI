from __future__ import annotations

from typing import TYPE_CHECKING, Any
from datetime import datetime
import smtplib
import ssl
from email.message import EmailMessage

from core.mail.provider import MailProvider
from core.mail.message import MailMessage
from core.mail.exceptions import SendException, ConnectionException

if TYPE_CHECKING:
    from core import Application


class MultiSmtpMailProvider(MailProvider):
    """
    Fournisseur d'e-mail basé sur la rotation de comptes SMTP gérés en base de données
    (SmtpAccountModel) avec gestion des quotas mensuels et multi-serveurs.
    """

    def __init__(self, app: "Application"):
        self.app = app

    async def connect(self) -> None:
        pass

    async def disconnect(self) -> None:
        pass

    async def get_available_account(self) -> Any:
        try:
            from modules.melodi_mail.models.smtp_model import SmtpAccountModel
        except ImportError:
            return None
        from sqlalchemy import select

        current_month = datetime.now().strftime("%Y-%m")

        async with self.app.db.get_session() as session:
            stmt = select(SmtpAccountModel).filter_by(is_active=True).order_by(SmtpAccountModel.created_at)
            res = await session.execute(stmt)
            accounts = list(res.scalars().all())

            for acc in accounts:
                if acc.last_reset_month != current_month:
                    acc.last_reset_month = current_month
                    acc.sent_this_month = 0
                    session.add(acc)
                    await session.commit()

                if acc.sent_this_month < acc.max_per_month:
                    return acc
            return None

    async def verify_connection(self) -> bool:
        acc = await self.get_available_account()
        if not acc:
            return False

        def _test():
            try:
                if acc.encryption == "ssl":
                    ctx = ssl.create_default_context()
                    s = smtplib.SMTP_SSL(acc.host, acc.port, context=ctx, timeout=5)
                else:
                    s = smtplib.SMTP(acc.host, acc.port, timeout=5)
                    if acc.encryption == "tls":
                        s.starttls()
                if acc.username and acc.password:
                    s.login(acc.username, acc.password)
                s.quit()
                return True
            except Exception:
                return False

        import asyncio
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, _test)

    async def send(self, message: MailMessage) -> None:
        acc = await self.get_available_account()
        if not acc:
            raise SendException("Aucun compte SMTP actif n'est disponible (limite d'envoi atteinte ou aucun compte configuré).")

        try:
            from modules.melodi_mail.models.smtp_model import SmtpAccountModel
        except ImportError:
            SmtpAccountModel = None
        from sqlalchemy import select

        msg = EmailMessage()
        msg["Subject"] = message.subject
        msg["From"] = message.sender or acc.from_email
        msg["To"] = ", ".join(message.to) if isinstance(message.to, list) else str(message.to)
        if message.cc:
            msg["Cc"] = ", ".join(message.cc) if isinstance(message.cc, list) else str(message.cc)
        if message.reply_to:
            msg["Reply-To"] = message.reply_to

        if message.html_body and message.text_body:
            msg.set_content(message.text_body)
            msg.add_alternative(message.html_body, subtype="html")
        elif message.html_body:
            msg.set_content(message.html_body, subtype="html")
        else:
            msg.set_content(message.text_body or "")

        for att in (message.attachments or []):
            maintype, subtype = att.mime_type.split("/", 1) if "/" in att.mime_type else ("application", "octet-stream")
            msg.add_attachment(att.content, maintype=maintype, subtype=subtype, filename=att.filename)

        def _send():
            if acc.encryption == "ssl":
                context = ssl.create_default_context()
                server = smtplib.SMTP_SSL(acc.host, acc.port, context=context, timeout=30)
            else:
                server = smtplib.SMTP(acc.host, acc.port, timeout=30)
                if acc.encryption == "tls":
                    server.starttls()

            if acc.username and acc.password:
                server.login(acc.username, acc.password)

            server.send_message(msg)
            server.quit()

        import asyncio
        loop = asyncio.get_running_loop()
        try:
            await loop.run_in_executor(None, _send)
        except Exception as exc:
            raise SendException(f"Erreur d'envoi SMTP ({acc.name}): {exc}") from exc

        # Increment sent count
        async with self.app.db.get_session() as session:
            stmt = select(SmtpAccountModel).filter_by(smtp_id=acc.smtp_id)
            res = await session.execute(stmt)
            db_acc = res.scalars().first()
            if db_acc:
                db_acc.sent_this_month += 1
                await session.commit()

    async def send_many(self, messages: list[MailMessage]) -> None:
        for m in messages:
            await self.send(m)
