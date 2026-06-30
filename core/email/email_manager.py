from __future__ import annotations

from typing import TYPE_CHECKING, Callable

if TYPE_CHECKING:
    from core import Application
    from core.module import Module

import smtplib
from email.message import EmailMessage
class EmailManager:
    def __init__(self, app: Application):
        self.app = app
        self.smtp_configs = {}
        self.from_deliveries = {}
        self.config = {}

    async def send_message(self, to: str|list[str], subject: str, body: str, options:dict|None=None):
        msg = EmailMessage()
        msg.set_content()
        with smtplib.SMTP("localhost", 25) as smtp:
            smtp.send_message()