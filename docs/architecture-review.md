# Servicio de notificaciones para pedidos creados

## Objetivo

Diseñar un flujo robusto para notificar la creación de un pedido en un e-commerce usando:

- FastAPI como API Gateway o punto de entrada HTTP
- RabbitMQ como broker y cola de trabajo
- Celery como motor de procesamiento asíncrono
- PostgreSQL como persistencia de negocio y auditoría
- Redis como almacén operativo de estado de envío y rate limiting
- Kubernetes como plataforma de despliegue

La intención de este documento es validar que el flujo tenga sentido antes de pasar al modelado de dominio, tablas, colas y contratos definitivos.

## Alcance funcional inicial

Caso de uso inicial: cuando un pedido se crea en el e-commerce, el sistema de notificaciones debe registrar la solicitud y procesarla de forma asíncrona para enviar una notificación.

Canal inicial:

- email

## Flujo propuesto

### Opción recomendada

1. El sistema e-commerce llama al API Gateway con el evento `order.created`.
2. FastAPI valida autenticación, esquema y reglas mínimas de negocio.
3. FastAPI registra la solicitud en PostgreSQL con estado `received`.
4. FastAPI publica un mensaje en RabbitMQ con un identificador de notificación y metadatos del evento.
5. Un worker Celery consume el mensaje desde RabbitMQ.
6. Antes de enviar, el worker consulta Redis para comprobar el rate limit del usuario destino con una política de máximo 5 emails por minuto.
7. Si el usuario supera el límite, el worker deja el envío en estado operativo `pending` en Redis y reprograma el trabajo con delay.
8. Si el usuario no supera el límite, el worker actualiza Redis a `pending`, compone el email y ejecuta el envío.
9. El resultado del procesamiento se refleja en Redis con estado `success` o `failed` y también se persiste en PostgreSQL para auditoría e histórico.
10. Si el envío falla, Celery aplica reintentos con backoff.
11. Si se supera el máximo de reintentos, el mensaje pasa a una dead-letter queue o queda marcado como fallo terminal para reproceso manual.

## Flujo propuesto en Mermaid

```mermaid
flowchart TD
  A[E-commerce emite order.created] --> B[FastAPI recibe request]
  B --> C{Payload y auth validos}
  C -- no --> C1[Respuesta 4xx]
  C -- si --> D{event_id duplicado}
  D -- si --> D1[Respuesta idempotente 200/202]
  D -- no --> E[PostgreSQL: NotificationRequest received]

  subgraph RB[RabbitMQ Broker]
    direction TB
    EX[Exchange notifications]
    Q1[Main Queue\nnotification.email.order.created]
    Q2[DLQ\nnotification.email.order.created.dlq]
    EX --> Q1
  end

  E --> EX
  EX --> G[Respuesta 202 Accepted]

  Q1 --> H[Celery worker consume mensaje]
  H --> I[Redis: status pending]
  I --> J{Rate limit usuario <= 5 emails/min}
  J -- no --> K[Redis: mantener pending]
  K --> L[Celery: requeue con delay]
  L --> Q1

  J -- si --> M[Enviar email proveedor SMTP/API]
  M --> N{Envio exitoso}
  N -- si --> O[Redis: status success]
  O --> P[PostgreSQL: sent + attempt success]

  N -- no --> Q[Redis: status failed]
  Q --> R{Quedan reintentos}
  R -- si --> S[PostgreSQL: attempt retry]
  S --> T[Celery retry con backoff]
  T --> Q1
  R -- no --> Q2
  Q2 --> V[PostgreSQL: dead_letter + error final]
```

## Diagrama visual de arquitectura

```mermaid
flowchart LR
  subgraph K8S[Kubernetes Cluster]
    direction LR

    subgraph EDGE[Entry]
      EC[E-commerce]
      API[FastAPI API Gateway]
    end

    subgraph ASYNC[Async Processing]
      subgraph RB2[RabbitMQ Broker]
        direction TB
        EX2[Exchange notifications]
        QMAIN[Queue main\nnotification.email.order.created]
        QDLQ[Queue DLQ\nnotification.email.order.created.dlq]
        EX2 --> QMAIN
      end
      WK[Celery Worker]
    end

    subgraph STATE[State and Persistence]
      REDIS[(Redis\nstatus: pending/success/failed\nrate limit: 5 emails/min/user)]
      POSTGRES[(PostgreSQL\naudit + history)]
    end
  end

  MAIL[Email Provider SMTP/API]

  EC -->|POST order.created| API
  API -->|validate + idempotency| POSTGRES
  API -->|publish| EX2
  API -->|202 Accepted| EC

  QMAIN -->|consume| WK
  WK -->|set/read status| REDIS
  WK -->|rate limit check| REDIS
  WK -->|send email| MAIL
  MAIL -->|delivery result| WK

  WK -->|success/failed| REDIS
  WK -->|attempt + final state| POSTGRES
  WK -->|retry with backoff| QMAIN
  WK -->|max retries exceeded| QDLQ
  QDLQ -->|dead_letter record| POSTGRES

  classDef edge fill:#f4f8ff,stroke:#5b8def,color:#1f3b73,stroke-width:1px;
  classDef async fill:#fff6e8,stroke:#d08a00,color:#6b4e00,stroke-width:1px;
  classDef state fill:#eefbf1,stroke:#2f9e44,color:#1f5f2f,stroke-width:1px;
  classDef ext fill:#fef1f2,stroke:#c92a2a,color:#7a1f1f,stroke-width:1px;

  class EC,API edge;
  class EX2,QMAIN,QDLQ,WK async;
  class REDIS,POSTGRES state;
  class MAIL ext;
```

## Diagrama ejecutivo (presentación)

```mermaid
flowchart LR
  A[E-commerce] -->|order.created| B[FastAPI]
  B -->|encola evento| C[RabbitMQ]
  C -->|procesa| D[Celery Worker]

  D -->|envia email| E[Proveedor Email]
  D -->|estado operativo| F[Redis]
  D -->|auditoria e historico| G[PostgreSQL]

  C -->|fallo terminal| H[DLQ]
  H -->|registro de error final| G

  classDef core fill:#eef6ff,stroke:#2b6cb0,color:#1a365d,stroke-width:1px;
  classDef proc fill:#fff9e6,stroke:#b7791f,color:#744210,stroke-width:1px;
  classDef data fill:#edfdf3,stroke:#2f855a,color:#22543d,stroke-width:1px;
  classDef ext fill:#fff5f5,stroke:#c53030,color:#742a2a,stroke-width:1px;

  class A,B,C core;
  class D,H proc;
  class F,G data;
  class E ext;
```

### Por qué esta opción tiene sentido

- desacopla la recepción HTTP del envío real
- protege al e-commerce de latencias del canal de notificación
- permite reintentos controlados
- aplica control anti-spam por usuario antes del envío
- permite consultar el estado operativo del envío en Redis con baja latencia
- deja trazabilidad persistente en PostgreSQL
- escala horizontalmente bien en Kubernetes

## Responsabilidad de cada componente

### FastAPI

Responsabilidades:

- exponer endpoint de entrada para `order.created`
- validar payload y autenticación
- aplicar idempotencia de entrada
- persistir la solicitud inicial
- normalizar el destinatario de email para rate limiting
- publicar el mensaje al broker
- devolver respuesta rápida al productor

No debería:

- enviar la notificación directamente
- contener lógica pesada de plantillas o integraciones externas

### RabbitMQ

Responsabilidades:

- desacoplar productor y consumidor
- encolar solicitudes de notificación
- permitir routing futuro por tipo de evento o canal
- soportar DLQ y políticas de redelivery

Recomendación inicial:

- exchange tipo `topic`
- routing key `order.created`
- cola principal `notification.email.order.created`
- cola DLQ `notification.email.order.created.dlq`

### Celery

Responsabilidades:

- consumir trabajos asíncronos
- aplicar reintentos, backoff y timeouts
- coordinar la lógica de composición y envío
- consultar y actualizar el estado operativo en Redis
- aplicar el rate limiting antes de invocar el proveedor de email
- registrar métricas técnicas de ejecución

Nota importante:

Celery puede usar RabbitMQ como broker. Redis no se plantea como segundo broker, sino como datastore operativo para estado de envío y reglas de protección anti-spam.

### PostgreSQL

Responsabilidades:

- guardar solicitudes recibidas
- almacenar el histórico del ciclo de vida
- persistir intentos de envío y errores
- dar soporte a auditoría, reporting y reproceso

### Redis

Usos recomendados:

- guardar el estado operativo del envío: `pending`, `success`, `failed`
- aplicar rate limiting por usuario con máximo 5 emails por minuto
- exponer consultas rápidas de estado para operación o soporte
- mantener claves con TTL para evitar crecimiento infinito

Claves sugeridas:

- `notif:status:{event_id}` -> hash con estado, destinatario, timestamps y último error
- `notif:ratelimit:user:{user_id}:{yyyyMMddHHmm}` -> contador por ventana de 1 minuto

Decisión de diseño:

- Redis será la fuente de verdad operativa para consultas rápidas de estado
- PostgreSQL será la fuente de verdad histórica y auditable
- el worker debe escribir en ambos almacenes para no perder trazabilidad

Tradeoff:

Si Redis se pierde, el estado operativo reciente puede desaparecer. Por eso no conviene usar Redis como único almacenamiento de estado de negocio.

### Kubernetes

Responsabilidades:

- desplegar cada componente de forma independiente
- escalar API y workers por separado
- aislar configuración y secretos
- facilitar health checks, observabilidad y despliegues progresivos

## Contrato de entrada sugerido

Payload inicial orientativo:

```json
{
  "event_type": "order.created",
  "event_id": "evt_01HSX...",
  "occurred_at": "2026-04-22T10:30:00Z",
  "tenant_id": "store_es",
  "order": {
    "order_id": "ord_12345",
    "customer_id": "cus_999",
    "customer_email": "cliente@example.com",
    "total_amount": 149.95,
    "currency": "EUR",
    "items_count": 3
  },
  "notification": {
    "channels": ["email"],
    "template_code": "order_created_v1",
    "locale": "es-ES"
  },
  "metadata": {
    "source": "checkout-service",
    "correlation_id": "corr_abc123"
  }
}
```

## Idempotencia

Este punto es crítico. Un evento `order.created` puede llegar duplicado por reintentos del emisor o por problemas de red.

Recomendación:

- considerar `event_id` como clave de idempotencia principal
- añadir restricción única en PostgreSQL para `event_id`
- usar Redis como acelerador de lectura y estado operativo, no como única evidencia histórica

Flujo recomendado:

1. FastAPI recibe el evento.
2. Comprueba si `event_id` ya existe.
3. Si existe y está aceptado, devuelve una respuesta idempotente.
4. Si no existe, inserta registro y publica el mensaje.

## Modelo lógico inicial

Antes del modelado físico, estas entidades tienen sentido:

### NotificationRequest

- id
- event_id
- event_type
- tenant_id
- source
- correlation_id
- payload
- status
- created_at
- updated_at

### NotificationAttempt

- id
- notification_request_id
- channel
- provider
- redis_status_key
- attempt_number
- status
- error_code
- error_message
- started_at
- finished_at

### NotificationTemplate

- id
- template_code
- channel
- locale
- version
- is_active
- content or template_reference

### NotificationDelivery

- id
- notification_request_id
- channel
- recipient
- rate_limit_bucket
- provider_message_id
- delivery_status
- sent_at
- delivered_at

## Estados sugeridos

Estados de `NotificationRequest`:

- `received`
- `queued`
- `processing`
- `sent`
- `failed`
- `dead_letter`

Estados de `NotificationAttempt`:

- `started`
- `success`
- `pending`
- `retry`
- `failed`

Estados operativos en Redis:

- `pending`
- `success`
- `failed`

## Flujo de estados

```mermaid
flowchart LR
    A[Evento order.created] --> B[FastAPI valida request]
    B --> C[Persistir NotificationRequest received]
    C --> D[Publicar en RabbitMQ]
    D --> E[Worker Celery consume]
  E --> F{Rate limit <= 5/min}
  F -- no --> G[Redis pending y requeue]
  G --> E
  F -- si --> H[Redis pending]
  H --> I{Envio correcto}
  I -- si --> J[Redis success y Postgres sent]
  I -- no --> K{Quedan reintentos}
  K -- si --> L[Redis failed temporal y retry]
  L --> E
  K -- no --> M[Redis failed y Postgres dead_letter]
```

## Diseño de colas recomendado

Fase 1, simple y suficiente:

- un exchange `notifications`
- una cola principal `notification.email.order.created`
- una cola DLQ `notification.email.order.created.dlq`

Como solo se implementará email, no hace falta introducir colas por canal adicionales en esta fase.

## Despliegue en Kubernetes

### Workloads mínimos

- Deployment para `api-gateway`
- Deployment para `notification-worker`
- StatefulSet o chart gestionado para RabbitMQ
- StatefulSet o servicio gestionado para PostgreSQL
- Deployment o servicio gestionado para Redis

### Recursos Kubernetes

- ConfigMap para configuración no sensible
- Secret para credenciales
- Service interno por componente
- Ingress solo para FastAPI
- HPA para FastAPI y workers
- PodDisruptionBudget para componentes críticos si el entorno lo requiere

### Sondas recomendadas

- FastAPI: `liveness`, `readiness`
- Celery worker: `liveness` con heartbeat o comando ligero
- RabbitMQ/Postgres/Redis: preferiblemente helm charts maduros con probes ya definidas

## Observabilidad

Mínimo recomendable desde el inicio:

- logs estructurados con `correlation_id`
- métricas de colas y reintentos
- métricas de rate limiting por usuario
- número de envíos en `pending`, `success` y `failed` en Redis
- tiempo desde recepción hasta envío
- ratio de éxito y fallo de email
- trazabilidad por `event_id`

## Riesgos y decisiones a validar

### 1. FastAPI como API Gateway

Tiene sentido si el alcance real es un servicio de entrada HTTP pequeño. Si va a actuar como gateway corporativo con auth avanzada, rate limiting, routing global y políticas transversales, quizá convenga un API Gateway dedicado delante y dejar FastAPI como servicio de aplicación.

### 2. RabbitMQ y Celery juntos

Sí tiene sentido. Celery necesita broker y RabbitMQ encaja bien para colas fiables. Aquí no hay redundancia problemática.

### 3. RabbitMQ más Redis

Sí tiene sentido en este caso porque Redis tendrá dos funciones concretas: estado operativo de envío y rate limiting anti-spam.

Riesgo:

Hay que diseñar bien la sincronización Redis/PostgreSQL para evitar que el estado rápido y el estado histórico diverjan.

### 4. Persistir antes de publicar

Es la opción más segura para auditoría, pero abre la pregunta de consistencia entre base de datos y publicación en broker. A medio plazo, el patrón Outbox sería el enfoque más sólido.

## Recomendación arquitectónica final

Para una primera versión, la arquitectura más sensata es:

1. FastAPI recibe y valida `order.created`.
2. PostgreSQL guarda la solicitud y asegura idempotencia.
3. FastAPI publica a RabbitMQ en la cola de email.
4. Celery consume desde RabbitMQ y consulta Redis para comprobar el límite de 5 emails por minuto por usuario.
5. Redis guarda el estado operativo del envío con `pending`, `success` o `failed`.
6. PostgreSQL registra solicitudes, intentos y resultado histórico.
7. Kubernetes despliega API y workers de forma separada.

## Siguiente paso recomendado

Si esta revisión te encaja, el siguiente paso debería ser el modelado de:

- bounded context del servicio de notificaciones
- tablas iniciales en PostgreSQL
- contrato del evento `order.created`
- topología de RabbitMQ para email
- claves y TTLs de Redis para estado y rate limiting
- manifiestos base de Kubernetes o Helm chart inicial

## Preguntas que conviene cerrar antes del modelado

1. ¿El e-commerce emitirá eventos por HTTP o ya existe un bus de eventos previo?
2. ¿Queremos auditoría completa del payload original por requisitos legales o de soporte?
3. ¿El rate limiting se aplicará por `customer_id`, por email destino o por ambos?
4. ¿Necesitamos multitenancy real desde la primera versión?
5. ¿Vamos a introducir el patrón Outbox desde el inicio o aceptamos una versión inicial más simple?
