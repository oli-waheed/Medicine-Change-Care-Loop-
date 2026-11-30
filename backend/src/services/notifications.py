"""Feature 019: e-mail delivery behind a provider interface.

The prototype only has ``LocalOutboxProvider``: each message is written as an
``.eml`` file into a local folder, so nothing is ever sent to a real address.
A real provider may be added only after security and organisational approval
(constitution 1.2.0).
"""

import hashlib
import re
from email.message import EmailMessage
from pathlib import Path
from typing import Protocol

SENDER = "medicine-change-care-loop@sim-hospital.example.invalid"


class NotificationError(RuntimeError):
    """A temporary delivery failure; the delivery is retried later."""


class NotificationProvider(Protocol):
    def send(self, recipient: str, subject: str, body: str) -> str:
        """Deliver one message; return a reference (e.g. the outbox file)."""


class LocalOutboxProvider:
    def __init__(self, folder: Path) -> None:
        self.folder = Path(folder)

    def send(self, recipient: str, subject: str, body: str) -> str:
        message = EmailMessage()
        message["From"] = SENDER
        message["To"] = recipient
        message["Subject"] = subject
        message.set_content(body)
        digest = hashlib.sha256(f"{recipient}|{subject}".encode()).hexdigest()[:12]
        safe = re.sub(r"[^A-Za-z0-9.-]", "_", recipient)
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            path = self.folder / f"{safe}-{digest}.eml"
            path.write_bytes(bytes(message))
        except OSError as error:
            raise NotificationError(f"The outbox could not be written: {error}") from error
        return str(path)
