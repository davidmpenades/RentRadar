import smtplib
import threading

from django.core.mail.backends.base import BaseEmailBackend

# La marca no aparece en ningún identificador: así se busca en los registros
FAILURE_MARK = "zq7x.sospechoso@correo.es"


class RefusingBackend(BaseEmailBackend):
    """Falla como un servidor SMTP que rechaza al destinatario."""

    def send_messages(self, email_messages):
        raise smtplib.SMTPRecipientsRefused({FAILURE_MARK: (550, b"rechazado")})


class WaitingBackend(BaseEmailBackend):
    """Espera a que el test lo libere: simula un servidor lento."""

    release = threading.Event()

    def send_messages(self, email_messages):
        self.release.wait(timeout=10)
        return len(email_messages)
