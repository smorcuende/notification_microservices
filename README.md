# notification_microservices

Servicio de notificaciones para eventos de e-commerce (caso inicial: `order.created`) con arquitectura asíncrona basada en FastAPI, RabbitMQ, Celery, PostgreSQL y Redis.

## Objetivo del proyecto

Cuando se crea un pedido en el e-commerce:

1. El API Gateway recibe y valida el evento.
2. Se aplica idempotencia para evitar duplicados.
3. El evento se publica en RabbitMQ.
4. Celery procesa el envío de email.
5. Redis guarda estado operativo (`pending`, `success`, `failed`) y aplica rate limiting (máx. 5 emails/min por usuario).
6. PostgreSQL persiste histórico y auditoría.

## Stack tecnológico

- FastAPI (API Gateway)
- RabbitMQ (broker + colas)
- Celery (workers asíncronos)
- PostgreSQL (persistencia histórica)
- Redis (estado operativo + rate limiting)
- Docker Compose (entorno local)

## Estado actual

El repositorio está en fase de scaffolding inicial:

- Arquitectura y flujo definidos en documentación.
- Contrato v1 de `order.created` definido.
- Estructura de carpetas y stubs creados.
- Implementación funcional end-to-end en progreso.

## Estructura del proyecto

```text
notification_microservices/
├── api_gateway/                    # FastAPI (stub con health check)
│   ├── routes/
│   ├── models/
│   ├── services/
│   └── main.py
├── worker/                         # Celery (stub con tarea de email)
│   ├── tasks/
│   ├── services/
│   └── main.py
├── shared/                         # Código compartido
│   ├── schemas/
│   ├── config/
│   ├── utils/
│   └── database/
├── config/
├── docker/                         # Dockerfiles para API y Worker
│   ├── api_gateway.Dockerfile
│   └── worker.Dockerfile
├── docs/                           # Documentación
├── tests/
├── docker-compose.yml              # Orquestación local
├── requirements.txt                # Dependencias Python
├── .env.example                    # Plantilla variables de entorno
├── .gitignore                      # Gitignore
└── STRUCTURE.md                    # Detalle de estructura
```

## Documentación clave

- Arquitectura y decisiones: [docs/architecture-review.md](docs/architecture-review.md)
- Contrato HTTP de entrada: [docs/contract-order-created-v1.md](docs/contract-order-created-v1.md)
- Detalle de carpetas: [STRUCTURE.md](STRUCTURE.md)

## Requisitos para ejecutar en local

- Docker 24+
- Docker Compose v2+

Opcional para desarrollo fuera de contenedor:

- Python 3.11+
- pip

## Puesta en marcha local

1. Clonar y entrar al proyecto.

```bash
git clone <repo>
cd notification_microservices
```

2. Levantar infraestructura y servicios usando la plantilla versionada.

```bash
docker compose --env-file .env.example up --build
```

4. Verificar servicios levantados.

- API Gateway: http://localhost:8000
- Health check: http://localhost:8000/health
- RabbitMQ UI: http://localhost:15672
- PostgreSQL: localhost:5433
- Redis: localhost:6380

Nota:

- Dentro de Docker los servicios usan `postgres:5432`.
- Desde tu máquina (host), PostgreSQL está publicado en `localhost:5433`.
- Dentro de Docker los servicios usan `redis:6379`.
- Desde tu máquina (host), Redis está publicado en `localhost:6380`.

5. Detener entorno.

```bash
docker compose down
```

Para borrar volúmenes locales:

```bash
docker compose down -v
```

## Variables de entorno importantes

Las principales variables están en [.env.example](.env.example):

- `DATABASE_URL`
- `REDIS_HOST`, `REDIS_PORT`
- `CELERY_BROKER_URL`
- `CELERY_RESULT_BACKEND`
- `RABBITMQ_HOST`, `RABBITMQ_PORT`
- `RATE_LIMIT_MAX_EMAILS_PER_MINUTE`

## Flujo funcional (resumen)

1. E-commerce envía `order.created` al endpoint HTTP.
2. FastAPI valida, asegura idempotencia y publica en RabbitMQ.
3. Celery consume, aplica rate limit y envía email.
4. Redis actualiza estado operativo.
5. PostgreSQL guarda intentos y estado histórico.
6. Fallos terminales van a DLQ.

## Testing (cuando esté implementado)

```bash
pytest -q
```

## Roadmap inmediato

1. Modelado SQL + claves Redis
2. Schemas Pydantic compartidos
3. Configuración centralizada
4. Implementación end-to-end del flujo

## Licencia

Pendiente de definir.
