# Contrato de Evento: order.created v1

## Propósito

Define el contrato que el e-commerce debe cumplir al notificar la creación de un pedido al servicio de notificaciones.

## HTTP

```
POST /api/v1/notifications/order-created
Content-Type: application/json
Authorization: Bearer {token}
```

## Payload: Request

```json
{
  "event_id": "evt_01HSX4Z0R1PH73T9JWFQTHBA1E",
  "event_type": "order.created",
  "occurred_at": "2026-04-22T10:30:45.123Z",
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
    "template_code": "order_created_v1",
    "locale": "es-ES"
  },
  "metadata": {
    "source": "checkout-service",
    "correlation_id": "corr_abc123xyz"
  }
}
```

## Campo por campo

| Campo | Tipo | Obligatorio | Descripción | Validación | Ejemplo |
|-------|------|------------|-------------|-----------|---------|
| `event_id` | string | ✓ | Identificador único del evento para idempotencia. Formato ULID. | Único en BD, no nulo | `evt_01HSX4Z0R1PH73T9JWFQTHBA1E` |
| `event_type` | string | ✓ | Tipo de evento. Solo acepta valor fijo. | Debe ser exactamente `order.created` | `order.created` |
| `occurred_at` | string (ISO 8601) | ✓ | Timestamp UTC cuando ocurrió el evento. | Formato UTC con zona (Z), no puede ser futura | `2026-04-22T10:30:45.123Z` |
| `tenant_id` | string | ✓ | Identificador del cliente/tienda. | Alfanumérico, máximo 50 caracteres | `store_es` |
| `order.order_id` | string | ✓ | Identificador único del pedido. | Alfanumérico, máximo 100 caracteres | `ord_12345` |
| `order.customer_id` | string | ✓ | Identificador único del cliente. | Alfanumérico, máximo 100 caracteres | `cus_999` |
| `order.customer_email` | string | ✓ | Email destino de la notificación. | Formato email válido RFC 5322 | `cliente@example.com` |
| `order.total_amount` | number | ✓ | Importe total del pedido. | Mayor que 0, máximo 2 decimales | `149.95` |
| `order.currency` | string | ✓ | Código de moneda ISO 4217. | Exactamente 3 caracteres en mayúsculas | `EUR` |
| `order.items_count` | integer | ✓ | Número de items. | Entero >= 1 | `3` |
| `notification.template_code` | string | ✓ | Código de plantilla de email. | Alfanumérico guiones, máximo 50 caracteres | `order_created_v1` |
| `notification.locale` | string | ✓ | Idioma/localización. | Formato IETF BCP 47 | `es-ES` |
| `metadata.source` | string | ✓ | Servicio que emite el evento. | Alfanumérico guiones, máximo 50 caracteres | `checkout-service` |
| `metadata.correlation_id` | string | ✓ | ID de correlación para trazabilidad. | Alfanumérico, máximo 50 caracteres | `corr_abc123xyz` |

## Respuestas

### 202 Accepted (Éxito)

```json
{
  "notification_id": "notif_01HSX4Z1A2B3C4D5E6F7G8H9I0",
  "event_id": "evt_01HSX4Z0R1PH73T9JWFQTHBA1E",
  "status": "queued",
  "message": "Notification queued for processing"
}
```

| Campo | Tipo | Descripción |
|-------|------|-------------|
| `notification_id` | string | ID interno generado por el servicio para rastrear esta notificación. |
| `event_id` | string | Echo del event_id recibido. |
| `status` | string | Estado actual: siempre `queued` en esta respuesta. |
| `message` | string | Mensaje descriptivo. |

### 202 Accepted (Idempotente - ya procesado)

Si llega un `event_id` duplicado, la respuesta es la misma 202, pero con el status actual del primer evento:

```json
{
  "notification_id": "notif_01HSX4Z1A2B3C4D5E6F7G8H9I0",
  "event_id": "evt_01HSX4Z0R1PH73T9JWFQTHBA1E",
  "status": "sent",
  "message": "Notification already processed (idempotent response)"
}
```

### 400 Bad Request

Payload malformado o campos faltantes:

```json
{
  "error": "bad_request",
  "message": "Validation failed",
  "details": [
    {
      "field": "order.customer_email",
      "error": "invalid_format",
      "message": "Must be a valid email address"
    }
  ]
}
```

### 401 Unauthorized

Token no válido:

```json
{
  "error": "unauthorized",
  "message": "Invalid or missing Bearer token"
}
```

### 422 Unprocessable Entity

Datos válidos pero negocio rechaza:

```json
{
  "error": "unprocessable_entity",
  "message": "Cannot process notification",
  "details": {
    "reason": "order_total_too_low",
    "description": "Total must be at least 10 EUR"
  }
}
```

### 429 Too Many Requests

Rate limit a nivel HTTP (no de usuario, a nivel de IP o API key):

```json
{
  "error": "rate_limit_exceeded",
  "message": "Too many requests",
  "retry_after": 60
}
```

### 500 Internal Server Error

Error del servidor:

```json
{
  "error": "internal_error",
  "message": "An unexpected error occurred",
  "correlation_id": "corr_abc123xyz"
}
```

## Comportamiento de idempotencia

1. **Primera llamada con `event_id` único**: Inserta en BD, devuelve 202 con status `queued`.
2. **Segunda llamada con mismo `event_id`**: No inserta otra fila, devuelve 202 con el status actual (puede ser `queued`, `sent`, `failed`, etc.).
3. **Tercera y posteriores**: Igual que la segunda.

Beneficio: el e-commerce puede reintentar sin riesgo de duplicar notificaciones.

## Campos que FastAPI genera (no los envía e-commerce)

- `notification_id`: generado por el servicio como ULID.
- `created_at`: timestamp UTC del servidor.
- `updated_at`: timestamp UTC del servidor.

## Claves para rate limiting

El servicio aplica **máximo 5 emails por minuto** al usuario. La clave es:

```
notif:ratelimit:user:{tenant_id}:{customer_email}:{yyyyMMddHHmm}
```

Ejemplo:
```
notif:ratelimit:user:store_es:cliente@example.com:202604221030
```

Esto significa: máximo 5 notificaciones a `cliente@example.com` en la ventana 22/04/2026 10:30.

Si se supera, Celery requeue el trabajo con delay hasta la siguiente ventana (10:31).

## Versioning

- Versión actual: **v1**
- Próxima versión será **v2** si hay cambios que rompan compatibilidad.
- Durante la transición, ambas versiones coexisten en endpoints distintos.
- **Deprecation policy**: v1 se marca como deprecated con 6 meses de aviso antes de desactivar.

## Ejemplos de uso

### Caso 1: Nuevo pedido creado (éxito)

**Request:**
```bash
curl -X POST http://notification-service/api/v1/notifications/order-created \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer eyJhbGc..." \
  -d '{
    "event_id": "evt_01HSX4Z0R1PH73T9JWFQTHBA1E",
    "event_type": "order.created",
    "occurred_at": "2026-04-22T10:30:45.123Z",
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
      "template_code": "order_created_v1",
      "locale": "es-ES"
    },
    "metadata": {
      "source": "checkout-service",
      "correlation_id": "corr_abc123xyz"
    }
  }'
```

**Response 202:**
```json
{
  "notification_id": "notif_01HSX4Z1A2B3C4D5E6F7G8H9I0",
  "event_id": "evt_01HSX4Z0R1PH73T9JWFQTHBA1E",
  "status": "queued",
  "message": "Notification queued for processing"
}
```

### Caso 2: Reintento con mismo event_id (idempotencia)

**Request:** Idéntico al anterior.

**Response 202:**
```json
{
  "notification_id": "notif_01HSX4Z1A2B3C4D5E6F7G8H9I0",
  "event_id": "evt_01HSX4Z0R1PH73T9JWFQTHBA1E",
  "status": "sent",
  "message": "Notification already processed (idempotent response)"
}
```

### Caso 3: Email inválido (error de validación)

**Request:** Con `customer_email` = "no-es-email"

**Response 400:**
```json
{
  "error": "bad_request",
  "message": "Validation failed",
  "details": [
    {
      "field": "order.customer_email",
      "error": "invalid_format",
      "message": "Must be a valid email address"
    }
  ]
}
```

## Preguntas resueltas en este contrato

1. ✓ ¿Qué payload exacto envía e-commerce?
2. ✓ ¿Qué campos son obligatorios?
3. ✓ ¿Cómo se aplica idempotencia?
4. ✓ ¿Cuál es la clave de rate limiting (por usuario, ventana de tiempo)?
5. ✓ ¿Qué respuestas devuelve el API?
6. ✓ ¿Cómo se versionan los cambios futuros?

## Siguiente paso

Una vez apruebes este contrato, procederemos a:
1. Esquema PostgreSQL
2. Claves y TTL Redis
3. Estructura RabbitMQ
