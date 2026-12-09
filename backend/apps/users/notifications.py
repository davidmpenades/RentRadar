import logging
import threading

from django.conf import settings
from django.core.mail import EmailMessage

from apps.users import selectors

logger = logging.getLogger(__name__)

NOTICE_SUBJECT = "Cuenta pendiente de aprobación"


def pending_account_notice(new_email, recipients):
    # Asunto fijo: el email de quien se registra solo va en el cuerpo
    return EmailMessage(
        subject=NOTICE_SUBJECT,
        body=(
            f"Se ha registrado una cuenta nueva y espera aprobación: {new_email}\n\n"
            "Apruébala desde el panel de administración."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=list(recipients),
    )


def send_within(message, *, deadline_seconds):
    # EMAIL_TIMEOUT acota cada operación del socket, no toda la conversación SMTP
    def deliver():
        try:
            message.send()
        except Exception as error:
            # Solo la clase: el mensaje de un error SMTP puede llevar direcciones
            logger.warning("registration_notice_failed: %s", type(error).__name__)

    worker = threading.Thread(target=deliver, daemon=True)
    worker.start()
    worker.join(deadline_seconds)
    if worker.is_alive():
        logger.warning("registration_notice_pending")
    return worker


def notify_pending_account(new_email):
    # Los destinatarios se leen aquí: el hilo no consulta la base de datos
    recipients = selectors.notice_recipients()
    if not recipients:
        logger.warning("registration_notice_skipped: no active superuser")
        return None
    message = pending_account_notice(new_email, recipients)
    return send_within(message, deadline_seconds=settings.EMAIL_TIMEOUT)
