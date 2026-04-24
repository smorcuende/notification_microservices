"""FastAPI API Gateway para notificaciones de pedidos."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="Notification Service",
    description="API para notificaciones de pedidos creados",
    version="v1"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}


@app.post("/api/v1/notifications/order-created")
async def create_order_notification(payload: dict):
    """
    Recibe evento de pedido creado.
    
    TODO:
    - Validar payload con Pydantic schema
    - Comprobar idempotencia en PostgreSQL
    - Guardar NotificationRequest
    - Publicar en RabbitMQ
    - Retornar 202
    """
    return {"message": "TODO: Implementar endpoint"}


@app.get("/api/v1/notifications/{notification_id}")
async def get_notification(notification_id: str):
    """Obtener estado de una notificación."""
    # TODO: Consultar Redis y/o PostgreSQL
    return {"message": "TODO: Implementar endpoint"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
