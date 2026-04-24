# Estructura del Proyecto

## Directorios principales

```
notification_microservices/
├── api_gateway/              # FastAPI - Punto de entrada HTTP
│   ├── routes/               # Endpoints de la API
│   ├── models/               # Modelos SQLAlchemy
│   ├── services/             # Lógica de negocio
│   └── main.py              # Punto de entrada FastAPI
│
├── worker/                   # Celery - Procesamiento asíncrono
│   ├── tasks/                # Tareas Celery
│   ├── services/             # Servicios para tasks (email, etc.)
│   └── main.py              # Configuración y inicio de Celery
│
├── shared/                   # Código compartido entre servicios
│   ├── schemas/              # Modelos Pydantic (validación)
│   ├── config/               # Configuración y settings
│   ├── utils/                # Utilidades (logging, helpers)
│   └── database/             # Inicialización de BD y sesiones
│
├── config/                   # Configuraciones de infraestructura
│   └── migrations/           # Migraciones de Alembic
│
├── docker/                   # Dockerfiles
│   ├── api_gateway.Dockerfile
│   └── worker.Dockerfile
│
├── docs/                     # Documentación
│   ├── architecture-review.md
│   └── contract-order-created-v1.md
│
├── tests/                    # Tests
│   ├── integration/
│   ├── unit/
│   └── conftest.py
│
├── docker-compose.yml        # Orquestación local
├── requirements.txt          # Dependencias Python
├── .env.example             # Plantilla de variables de entorno
├── .gitignore               # Archivos a ignorar en Git
└── README.md                # Este archivo
```

## Descripción por carpeta

### api_gateway/
- **Responsabilidad**: Exponer endpoint HTTP y validar requests.
- **Qué hace**: Recibe `order.created`, valida, guarda en PostgreSQL e inserta en RabbitMQ.
- **main.py**: Aplicación FastAPI.
- **routes/**: Endpoints (ej: POST /api/v1/notifications/order-created).
- **models/**: ORM SQLAlchemy para NotificationRequest, etc.
- **services/**: Lógica de inserción en BD, publicación en RabbitMQ, idempotencia.

### worker/
- **Responsabilidad**: Procesar notificaciones de forma asíncrona.
- **Qué hace**: Consume desde RabbitMQ, aplica rate limit en Redis, envía email, persiste resultado.
- **main.py**: Configuración de Celery (broker, backend, etc.).
- **tasks/**: Tareas Celery (ej: send_email_notification).
- **services/**: Servicios auxiliares (email provider, rate limiting, Redis).

### shared/
- **Responsabilidad**: Código común para ambos servicios.
- **Qué contiene**:
  - **schemas/**: Modelos Pydantic (OrderCreatedPayload, NotificationResponse).
  - **config/**: Settings (base de datos, Redis, RabbitMQ).
  - **utils/**: Helpers (logging, ID generation, etc.).
  - **database/**: SQLAlchemy engine, session factory, Base ORM.

### config/
- **migrations/**: Scripts de Alembic para evolucionar el esquema.

### docker/
- **api_gateway.Dockerfile**: Imagen para FastAPI.
- **worker.Dockerfile**: Imagen para Celery Worker.

### tests/
- **integration/**: Tests end-to-end (flujo completo).
- **unit/**: Tests de servicios y funciones aisladas.
- **conftest.py**: Fixtures compartidas de pytest.

## Siguiente paso

Ejecutar:
```bash
docker-compose up
```

Esto levantará:
- FastAPI en http://localhost:8000
- PostgreSQL en localhost:5433
- Redis en localhost:6380
- RabbitMQ en localhost:5672 (AMQP) y http://localhost:15672 (UI)
- Celery worker escuchando en RabbitMQ

Nota:
- Internamente en Docker, la conexión a PostgreSQL sigue siendo `postgres:5432`.
- El puerto `5433` aplica solo para conexiones desde el host.
- Internamente en Docker, la conexión a Redis sigue siendo `redis:6379`.
- El puerto `6380` aplica solo para conexiones desde el host.

## Setup rápido

```bash
# Clonar
git clone <repo>
cd notification_microservices

# Copiar .env
cp .env.example .env

# Levantar servicios
docker-compose up

# En otra terminal, si necesitas instalar deps locales
pip install -r requirements.txt
```
