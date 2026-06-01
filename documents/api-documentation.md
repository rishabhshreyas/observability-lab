# API Documentation

The demo exposes three public API endpoints through `api-gateway`. The Observability Lab UI calls them through the Nginx proxy at `/api/*`, and developers can also call the gateway directly.

## Base URLs

| Caller | Base URL | Notes |
| --- | --- | --- |
| Browser UI | `http://127.0.0.1:8088/api` | Preferred for local demos |
| Direct gateway access | `http://localhost:8080` | Useful for curl and scripts |
| Compose network | `http://api-gateway:8080` | Used by containers |

Internal service endpoints are documented later, but the gateway endpoints are the stable public demo contract.

## API 1: Health Check

```http
GET /healthz
```

Checks whether the service is running.

### Example

```powershell
curl.exe http://localhost:8080/healthz
```

### Response

```json
{
  "status": "ok",
  "service": "api-gateway"
}
```

### Status Codes

| Status | Meaning |
| --- | --- |
| `200` | Service is healthy |

## API 2: Checkout

```http
GET /checkout?mode=normal
POST /checkout
```

Starts a checkout transaction. This is the main endpoint used by the Observability Lab UI.

### Supported Modes

| Mode | Behavior |
| --- | --- |
| `normal` | Successful checkout and payment |
| `slow` | Successful checkout with delayed payment authorization |
| `fail` | Payment authorization fails |
| `random` | Random latency and occasional payment failures |

### Request Body

For `POST /checkout`:

```json
{
  "mode": "normal",
  "order_id": "optional-order-id"
}
```

`order_id` is optional. If it is omitted, the gateway creates a UUID.

### Query Parameters

For `GET /checkout`:

| Parameter | Required | Description |
| --- | --- | --- |
| `mode` | No | One of `normal`, `slow`, `fail`, or `random`. Defaults to `normal`. |
| `order_id` | No | Optional caller-supplied order ID. |

### Examples

Successful checkout:

```powershell
curl.exe -X POST http://localhost:8080/checkout `
  -H "Content-Type: application/json" `
  -d "{\"mode\":\"normal\"}"
```

Payment failure:

```powershell
curl.exe -X POST http://localhost:8080/checkout `
  -H "Content-Type: application/json" `
  -d "{\"mode\":\"fail\"}"
```

Slow payment:

```powershell
curl.exe "http://localhost:8080/checkout?mode=slow"
```

### Success Response

```json
{
  "order_id": "8b3d7a5c-7a2e-4d7d-a0c5-35b50fef9e28",
  "status": "confirmed",
  "details": {
    "order_id": "8b3d7a5c-7a2e-4d7d-a0c5-35b50fef9e28",
    "status": "submitted",
    "payment": {
      "order_id": "8b3d7a5c-7a2e-4d7d-a0c5-35b50fef9e28",
      "status": "authorized",
      "amount": 42.0,
      "currency": "USD"
    }
  }
}
```

### Failure Response

```json
{
  "order_id": "8b3d7a5c-7a2e-4d7d-a0c5-35b50fef9e28",
  "status": "failed",
  "downstream": {
    "order_id": "8b3d7a5c-7a2e-4d7d-a0c5-35b50fef9e28",
    "status": "payment_failed",
    "payment": {
      "order_id": "8b3d7a5c-7a2e-4d7d-a0c5-35b50fef9e28",
      "status": "declined",
      "reason": "synthetic payment failure"
    }
  }
}
```

### Response Headers

| Header | Description |
| --- | --- |
| `x-trace-id` | OpenTelemetry trace ID for the request. Use this in Grafana Explore with Tempo and Loki. |

### Status Codes

| Status | Meaning |
| --- | --- |
| `200` | Checkout completed |
| `400` | Invalid request, such as an unsupported `mode` |
| `502` | Downstream service returned a business failure, such as payment declined |
| `503` | Gateway could not reach checkout-service |

## API 3: Log Spike

```http
POST /log-spike
```

Emits synthetic warning logs from `api-gateway`. This is useful for showing Loki log ingestion and filtering.

### Request Body

```json
{
  "lines": 100
}
```

`lines` is optional. The gateway clamps it between `1` and `1000`.

### Query Parameters

| Parameter | Required | Description |
| --- | --- | --- |
| `lines` | No | Number of warning log lines to emit. Defaults to `100`. |

### Example

```powershell
curl.exe -X POST "http://localhost:8080/log-spike?lines=200"
```

### Response

```json
{
  "status": "emitted",
  "spike_id": "c8182f1f-20e7-4f3e-9d91-99b3b261bdf7",
  "lines": 200
}
```

### Status Codes

| Status | Meaning |
| --- | --- |
| `200` | Logs were emitted |
| `400` | Invalid request, such as non-numeric `lines` |

## Internal Service APIs

These endpoints are used between containers. They are not intended as the primary interface for demos.

### Checkout Service

```http
POST /checkout
```

Container URL:

```text
http://checkout-service:8080/checkout
```

Request:

```json
{
  "order_id": "8b3d7a5c-7a2e-4d7d-a0c5-35b50fef9e28",
  "mode": "normal"
}
```

Success response:

```json
{
  "order_id": "8b3d7a5c-7a2e-4d7d-a0c5-35b50fef9e28",
  "status": "submitted",
  "payment": {
    "order_id": "8b3d7a5c-7a2e-4d7d-a0c5-35b50fef9e28",
    "status": "authorized",
    "amount": 42.0,
    "currency": "USD"
  }
}
```

### Payment Service

```http
POST /pay
```

Container URL:

```text
http://payment-service:8080/pay
```

Request:

```json
{
  "order_id": "8b3d7a5c-7a2e-4d7d-a0c5-35b50fef9e28",
  "mode": "normal"
}
```

Failure response for `mode=fail`:

```json
{
  "order_id": "8b3d7a5c-7a2e-4d7d-a0c5-35b50fef9e28",
  "status": "declined",
  "reason": "synthetic payment failure"
}
```

## Contract Notes

- The gateway is the stable public boundary for the demo.
- Trace context is propagated automatically by OpenTelemetry instrumentation.
- The `x-trace-id` response header is intentionally exposed so demo users can investigate one transaction in Grafana.
- Application code does not contain Grafana, Loki, Tempo, or Prometheus client logic. It emits OpenTelemetry signals and lets the Collector route them.
