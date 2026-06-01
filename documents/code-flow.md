# Code Flow

This document explains how the repo is organized and how one demo action moves through the UI, services, OpenTelemetry Collector, and LGTM backends.

## Folder Structure

```text
.
|-- docker-compose.yml
|-- README.md
|-- configs
|   |-- otel-collector.yaml
|   |-- prometheus.yml
|   |-- loki.yml
|   |-- tempo.yml
|   `-- grafana
|       |-- dashboards
|       `-- provisioning
|-- documents
|   |-- api-documentation.md
|   |-- code-flow.md
|   `-- observability-guide.md
|-- scripts
|   |-- generate-traffic.ps1
|   `-- generate-traffic.sh
`-- services
    |-- demo-ui
    `-- python
        `-- app
            |-- api_gateway.py
            |-- checkout_service.py
            |-- payment_service.py
            `-- common
                `-- observability.py
```

## What Each Area Does

`docker-compose.yml` defines the local runtime. It starts the Observability Lab UI, three Python services, OpenTelemetry Collector, Prometheus, Loki, Tempo, and Grafana.

`configs/` contains backend configuration:

- `otel-collector.yaml` receives vendor-neutral OTLP telemetry and routes it to each backend.
- `prometheus.yml` scrapes the Collector metrics endpoint.
- `loki.yml` configures the local log backend.
- `tempo.yml` configures the local trace backend.
- `grafana/` provisions datasources and the dashboard automatically.

`services/demo-ui/` is the Observability Lab UI. It is static HTML, CSS, and JavaScript served by Nginx. Nginx also proxies `/api/*` calls to `api-gateway`.

`services/python/` is the shared Python service image. The same Dockerfile runs different Flask modules by changing the Compose command and environment variables.

`scripts/` contains command-line traffic generators for repeatable demos.

`documents/` contains repo documentation for maintainers and demo presenters.

## Runtime Services

The checkout flow has three application services:

```text
demo-ui -> api-gateway -> checkout-service -> payment-service
```

The observability flow is separate from the business response path:

```text
services -> OpenTelemetry Collector -> Prometheus, Loki, Tempo -> Grafana
```

This separation is intentional. Application code emits OpenTelemetry signals. Backend-specific routing lives in Collector configuration.

## Normal Checkout Workflow

1. A user opens `http://127.0.0.1:8088`.
2. The UI calls `POST /api/checkout` with `mode=normal`.
3. Nginx in the `demo-ui` container proxies the call to `api-gateway`.
4. `api_gateway.py` creates or uses the incoming trace context, logs `checkout accepted`, records gateway metrics, and calls `checkout-service`.
5. `checkout_service.py` logs `inventory reserved`, records checkout metrics, and calls `payment-service`.
6. `payment_service.py` creates the `payment.authorize` span, records payment metrics, and returns an authorization result.
7. The response flows back through checkout-service and api-gateway to the UI.
8. The gateway includes `x-trace-id` in the HTTP response, and the UI displays it.
9. Each service exports traces, metrics, and logs to the OpenTelemetry Collector.
10. Grafana reads metrics from Prometheus, logs from Loki, and traces from Tempo.

## Payment Failure Workflow

When the UI sends `mode=fail`:

1. The request follows the same path as a normal checkout.
2. `payment_service.py` marks the `payment.authorize` span as an error.
3. The payment service returns HTTP `402` with `status=declined`.
4. `checkout_service.py` logs `payment rejected` and returns a failed checkout response.
5. `api_gateway.py` logs `checkout failed` and returns HTTP `502` to the UI.
6. Metrics include an `outcome=error` label.
7. Logs include the same `trace_id` as the failed trace.
8. Tempo shows the failed span inside the full request waterfall.

The important demo point is that the same trace ID connects the customer-facing error, the failed payment span, and the related logs.

## Slow Payment Workflow

When the UI sends `mode=slow`:

1. `payment_service.py` sleeps before returning success.
2. The trace waterfall shows most of the time inside `payment.authorize`.
3. The latency histogram records a longer duration.
4. The Grafana p95 latency panel rises after Prometheus scrapes the metric.

This is useful for showing that a request can be successful but still harmful to user experience.

## Random Traffic Workflow

When the UI sends `mode=random`:

1. Payment latency varies between requests.
2. Some payments fail intentionally.
3. The dashboard shows mixed success and error outcomes.
4. Tempo and Loki can be used to inspect individual examples.

This is useful when a demo needs more realistic noise than a single deterministic failure.

## Log Spike Workflow

When a script or direct API call sends `POST /log-spike`:

1. `api_gateway.py` emits a configured number of warning logs.
2. Logs are exported to the Collector through OTLP.
3. The Collector forwards logs to Loki.
4. Grafana can query the warnings in Explore or show recent correlated logs on the dashboard.

This scenario demonstrates log volume without changing checkout behavior.

## Code Entry Points

`services/demo-ui/public/app.js` handles button clicks, calls the gateway API, and renders trace IDs and demo guidance.

`services/demo-ui/nginx.conf` serves the UI and proxies browser API calls to `api-gateway`.

`services/python/app/api_gateway.py` is the public service boundary for the demo. It owns the external checkout API, trace ID response header, gateway metrics, and log spike endpoint.

`services/python/app/checkout_service.py` represents order orchestration. It reserves inventory in the demo story and calls payment.

`services/python/app/payment_service.py` simulates authorization, slow payment, random latency, and declined payments.

`services/python/app/common/observability.py` centralizes OpenTelemetry setup. It configures traces, metrics, logs, Flask instrumentation, requests instrumentation, JSON logging, and the `x-trace-id` response header.

## Demo Presenter Story

Use this sequence when walking through the system:

1. Start with a successful checkout to establish the happy path.
2. Trigger payment failure and copy the trace ID.
3. Show the Grafana dashboard error rate rising.
4. Open Grafana Explore, select Tempo, and search the trace ID.
5. Point to the failing `payment.authorize` span.
6. Switch to Loki and query logs for the same trace ID.
7. Explain the relationship:

```text
Metrics tell us something is wrong.
Traces show where it happened.
Logs explain the local details.
```
