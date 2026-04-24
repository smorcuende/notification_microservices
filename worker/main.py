"""Celery Worker para procesamiento de notificaciones."""

from celery import Celery
import os

# Configuración
BROKER_URL = os.getenv("CELERY_BROKER_URL", "amqp://guest:guest@rabbitmq:5672//")
RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", "redis://redis:6379/0")

# Instancia de Celery
app = Celery(
    "notification_worker",
    broker=BROKER_URL,
    backend=RESULT_BACKEND
)

# Configuración
app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 min
    task_soft_time_limit=25 * 60,  # 25 min
)


@app.task(name="send_email_notification", bind=True, max_retries=3)
def send_email_notification(self, event_id, customer_email, template_code):
    """
    Tarea principal: enviar notificación por email.
    
    TODO:
    - Obtener estado operativo de Redis
    - Aplicar rate limiting (máx 5/min por usuario)
    - Composición de email desde template
    - Envío via SMTP/Email provider
    - Actualizar estado en Redis
    - Persistir resultado en PostgreSQL
    - Reintentar si falla
    """
    try:
        print(f"Enviando notificación {event_id} a {customer_email} con template {template_code}")
        # TODO: Implementar lógica real
        return {"status": "success", "event_id": event_id}
    except Exception as exc:
        print(f"Error en tarea: {exc}")
        # Reintentar con backoff
        raise self.retry(exc=exc, countdown=60)


if __name__ == "__main__":
    app.start()
