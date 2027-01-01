"""Send email through Gmail, and be exact about whether a message may have left."""

import os
import smtplib
from email.message import EmailMessage

TIMEOUT_SECONDS = 20


class NotSent(Exception):
    """The message certainly did not go out."""


class MaybeSent(Exception):
    """The connection broke while sending, so nobody can know."""


class NoConnection(NotSent):
    """The mail server could not be reached or refused the login."""


def is_configured() -> bool:
    return bool(os.getenv("GMAIL_USER") and os.getenv("GMAIL_APP_PASSWORD"))


class Mailer:
    """One login for a whole batch. Blocking, so call it from a thread."""

    def __init__(self):
        self._server = None

    def _connect(self):
        try:
            server = smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=TIMEOUT_SECONDS)
            server.login(os.environ["GMAIL_USER"], os.environ["GMAIL_APP_PASSWORD"])
        except smtplib.SMTPAuthenticationError as error:
            raise NoConnection("Gmail refused the login. Check GMAIL_USER and GMAIL_APP_PASSWORD.") from error
        except (smtplib.SMTPException, OSError) as error:
            raise NoConnection(f"The mail server could not be reached ({type(error).__name__}).") from error
        return server

    def send(self, to: str, subject: str, body: str) -> None:
        message = EmailMessage()
        try:
            message["From"] = os.environ["GMAIL_USER"]
            message["To"] = to
            message["Subject"] = subject
            message.set_content(body)
        except ValueError as error:
            raise NotSent(f"The address or subject is not valid ({error}).") from error
        if self._server is None:
            self._server = self._connect()
        try:
            self._server.send_message(message)
        except (smtplib.SMTPServerDisconnected, OSError) as error:
            # SMTPException is an OSError, so the refusals below need their own check first.
            if isinstance(error, smtplib.SMTPException) and not isinstance(
                error, smtplib.SMTPServerDisconnected
            ):
                self._reset()
                raise NotSent(_reason(error)) from error
            self._server = None
            raise MaybeSent("The connection broke while sending. Ask the person, or check Gmail.") from error

    def _reset(self) -> None:
        """Clear a refused message, so the next one starts clean."""
        try:
            self._server.rset()
        except (smtplib.SMTPException, OSError):
            self._server = None

    def close(self) -> None:
        if self._server is not None:
            try:
                self._server.quit()
            except (smtplib.SMTPException, OSError):
                # Everything is already sent and recorded; a rude goodbye changes nothing.
                self._server = None


def _reason(error: smtplib.SMTPException) -> str:
    if isinstance(error, smtplib.SMTPRecipientsRefused):
        code, text = next(iter(error.recipients.values()))
    elif isinstance(error, smtplib.SMTPResponseException):
        code, text = error.smtp_code, error.smtp_error
    else:
        return f"The mail server refused the message ({type(error).__name__})."
    words = text.decode("utf-8", "replace") if isinstance(text, bytes) else str(text)
    return f"The mail server refused it: {code} {words[:200]}"
