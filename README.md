# LGTM OpenTelemetry Demo Lab

A local Docker Compose observability lab for demonstrating how OpenTelemetry telemetry flows through the OpenTelemetry Collector into Grafana, Loki, Tempo, and Prometheus.

The demo is built around a small checkout flow:

```text
demo-ui -> api-gateway -> checkout-service -> payment-service
```

Use it to show how a product event becomes:

- metrics in Prometheus
- logs in Loki
- traces in Tempo
- dashboards and investigation views in Grafana

Stack: Docker Compose, Python/Flask, OpenTelemetry, OpenTelemetry Collector, Grafana, Loki, Tempo, and Prometheus.

## Who This Is For

This project is useful for:

- product managers learning how observability explains customer-impacting failures
- engineers learning OpenTelemetry and the LGTM stack locally
- teams evaluating vendor-neutral telemetry through the OpenTelemetry Collector

No Kubernetes is required. The lab runs locally with Docker Compose.

## Prerequisites

Install and verify:

- Rancher Desktop or Docker Desktop
- Docker Engine with a running server
- Docker Compose

On Windows with Rancher Desktop, this lab assumes Rancher Desktop is using `moby/dockerd`.

Verify:

```powershell
docker version
docker compose version
```

Both commands should succeed.

## Quick Start

Clone the repo and enter the project directory:

```powershell
git clone <repo-url>
cd lgtm-otel-lab
```

From the project directory:

```powershell
docker compose up --build -d
```

Open the Observability Lab UI:

[http://127.0.0.1:8088](http://127.0.0.1:8088)

Open Grafana:

[http://localhost:3000](http://localhost:3000)

Grafana anonymous admin access is enabled for this local lab only. No password is required.

All Docker Compose ports are bound to `127.0.0.1` so the lab is reachable only from your local machine by default. Do not remove the localhost bindings or expose anonymous Grafana on a shared network.

## Screenshots

Observability Lab UI:

![Observability Lab UI](documents/images/demo-ui.png)

Mobile Observability Lab UI:

![Mobile Observability Lab UI](documents/images/demo-ui-mobile.png)

Grafana dashboard:

![Grafana dashboard](documents/images/grafana-dashboard.png)

## Demo URLs

| Tool | URL | Purpose |
| --- | --- | --- |
| Observability Lab UI | http://127.0.0.1:8088 | Run checkout scenarios |
| Grafana Dashboard | http://localhost:3000/d/lgtm-otel-lab/lgtm-opentelemetry-lab | View request rate, errors, latency, logs |
| Grafana Explore | http://localhost:3000/explore | Investigate traces, logs, metrics |
| Prometheus | http://localhost:9090 | Query metrics directly |
| Loki | http://localhost:3100/ready | Logs backend health |
| Tempo | http://localhost:3200 | Traces backend API |
| API Gateway | http://localhost:8080/healthz | Service health |

## Additional Documentation

Use these docs when walking through the repo or preparing a demo:

- [Code Flow](documents/code-flow.md)
- [API Documentation](documents/api-documentation.md)
- [Demo Script](documents/demo-script.md)
- [Observability Guide](documents/observability-guide.md)

## PM Demo Workflow

Use this flow when showing observability to a non-engineering audience.

1. Open the Observability Lab UI:

   ```text
   http://127.0.0.1:8088
   ```

2. Click **Checkout**.

   Explain: this is a healthy customer checkout.

3. Click **Payment Failure**.

   The UI shows:

   - failed checkout
   - order ID
   - trace ID
   - latency

4. Open the Grafana dashboard:

   ```text
   http://localhost:3000/d/lgtm-otel-lab/lgtm-opentelemetry-lab
   ```

5. Point out:

   - **Gateway Request Rate** shows traffic by scenario and outcome.
   - **Gateway Error Rate** rises when payment failures happen.
   - **Gateway Latency p95** rises when slow payment is triggered.
   - **Correlated JSON Logs** show logs with trace IDs.
   - **Trace Investigation Guide** tells users how to inspect one failed request.

6. Open Grafana Explore:

   ```text
   http://localhost:3000/explore
   ```

7. Select **Tempo** and search by the trace ID from the UI.

8. In the trace waterfall, inspect the failed payment span:

   ```text
   api-gateway -> checkout-service -> payment-service
   ```

9. Switch to **Loki** and query logs for the same trace ID:

   ```logql
   {service_name=~"api-gateway|checkout-service|payment-service"} | json | trace_id="TRACE_ID"
   ```

The story to tell:

```text
Metric tells us customers are impacted.
Trace shows where the request failed.
Logs explain why it failed.
```

## Observability Lab UI Actions

The UI at `http://127.0.0.1:8088` has these actions:

| Button | What it does | What to observe |
| --- | --- | --- |
| Checkout | Successful checkout | Request rate increases, no error spike |
| Slow Payment | Payment succeeds after delay | p95 latency rises |
| Payment Failure | Payment service rejects authorization | Error rate rises, failed trace/logs appear |
| Random Traffic | Random latency and occasional failures | Mixed success/error behavior |

Each checkout result shows a trace ID. Use that trace ID in Grafana Explore with Tempo.

## Architecture

```text
browser
  |
  v
demo-ui
  |
  v
api-gateway -> checkout-service -> payment-service
     |              |                  |
     | OTLP traces, metrics, logs      |
     +--------------+------------------+
                    |
                    v
             OpenTelemetry Collector
              |          |          |
              v          v          v
          Prometheus    Tempo      Loki
              \          |          /
               \         |         /
                v        v        v
                    Grafana
```

## Components

### Observability Lab UI

Static HTML/CSS/JavaScript served by Nginx.

Purpose:

- provides a product-like checkout demo surface
- calls the API gateway through `/api/*`
- displays order ID, trace ID, latency, and scenario result

### Application Services

All services are Python/Flask apps:

- `api-gateway`
- `checkout-service`
- `payment-service`

They use OpenTelemetry SDKs and instrumentation for:

- Flask server spans
- Requests client spans
- custom business spans
- custom metrics
- OTLP logs

### OpenTelemetry Collector

The Collector is the telemetry gateway.

Services send vendor-neutral OTLP telemetry to the Collector. The Collector then routes:

- traces to Tempo
- metrics to a Prometheus scrape endpoint
- logs to Loki

This keeps application code backend-neutral.

### Grafana

Grafana is the UI for:

- dashboards
- Tempo trace investigation
- Loki log search
- Prometheus metric queries

Grafana datasources and dashboard are provisioned automatically at startup.

## Working With Grafana

### Dashboard

Open:

```text
http://localhost:3000/d/lgtm-otel-lab/lgtm-opentelemetry-lab
```

Use the dashboard for aggregate behavior:

- request rate
- error rate
- latency
- recent correlated logs
- investigation instructions

### Explore

Open:

```text
http://localhost:3000/explore
```

Use Explore for investigation.

Select **Tempo** to search for a trace ID.

Select **Loki** to search logs:

```logql
{service_name=~"api-gateway|checkout-service|payment-service"} | json
```

Select **Prometheus** to query metrics:

```promql
lgtm_lab_gateway_checkout_requests_total
```

## Command Line Traffic

The UI is preferred for demos, but scripts are available.

Normal checkout:

```powershell
.\scripts\generate-traffic.ps1 -Mode normal -Count 20
```

Slow payment:

```powershell
.\scripts\generate-traffic.ps1 -Mode slow -Count 10
```

Payment failure:

```powershell
.\scripts\generate-traffic.ps1 -Mode fail -Count 10
```

Random traffic:

```powershell
.\scripts\generate-traffic.ps1 -Mode random -Count 30 -DelayMs 150
```

Log spike:

```powershell
curl.exe -X POST "http://localhost:8080/log-spike?lines=200"
```

Log spike is intentionally kept out of the main UI because it is not a customer checkout action. Use it when you specifically want to demonstrate Loki log volume and filtering.

## Validation Commands

Check Compose config:

```powershell
docker compose config
```

Check containers:

```powershell
docker compose ps
```

Check Observability Lab UI:

```powershell
curl.exe -I http://localhost:8088
```

Check API gateway:

```powershell
curl.exe http://localhost:8088/api/healthz
```

Check metrics:

```powershell
curl.exe "http://localhost:9090/api/v1/query?query=lgtm_lab_gateway_checkout_requests_total"
```

Check Loki labels:

```powershell
curl.exe http://localhost:3100/loki/api/v1/labels
```

Check Tempo search:

```powershell
curl.exe "http://localhost:3200/api/search?limit=5"
```

## Stop And Clean Up

Stop containers:

```powershell
docker compose down
```

Stop containers and remove local telemetry data:

```powershell
docker compose down -v
```

## Troubleshooting

### Observability Lab UI Does Not Load

Check that the `demo-ui` container is running:

```powershell
docker compose ps demo-ui
```

Try:

```text
http://127.0.0.1:8088
```

If the page still does not load:

```powershell
docker compose logs demo-ui
```

### Checkout Buttons Fail

Check the API gateway:

```powershell
curl.exe http://localhost:8088/api/healthz
```

If that fails:

```powershell
docker compose ps api-gateway checkout-service payment-service
docker compose logs api-gateway
```

### Grafana Shows No Recent Data

Confirm the dashboard time range is recent, such as **Last 15 minutes** or **Last 1 hour**.

Run new traffic from the UI, then wait a few seconds for batching and scraping.

### Trace ID Does Not Appear In Tempo

Wait 5 to 10 seconds after the request, then search again in Grafana Explore with Tempo.

Check the Collector and Tempo:

```powershell
docker compose logs otel-collector
docker compose logs tempo
```

### PowerShell Invoke-WebRequest Issues

Some Windows PowerShell environments throw local `Invoke-WebRequest` errors. This repo uses `curl.exe` in README examples and uses .NET `HttpClient` in the PowerShell traffic script.

## Project Structure

```text
.
|-- docker-compose.yml
|-- README.md
|-- configs
|   |-- grafana
|   |   |-- dashboards
|   |   `-- provisioning
|   |-- loki.yml
|   |-- otel-collector.yaml
|   |-- prometheus.yml
|   `-- tempo.yml
|-- documents
|   |-- api-documentation.md
|   |-- code-flow.md
|   |-- demo-script.md
|   |-- images
|   `-- observability-guide.md
|-- scripts
|   |-- generate-traffic.ps1
|   `-- generate-traffic.sh
`-- services
    |-- demo-ui
    `-- python
```

## Development Notes

After editing app services:

```powershell
docker compose up --build -d api-gateway checkout-service payment-service
```

After editing the Observability Lab UI:

```powershell
docker compose up --build -d demo-ui
```

After editing Grafana provisioning or dashboards:

```powershell
docker compose restart grafana
```

If Grafana keeps an old provisioned dashboard, reset local Grafana state:

```powershell
docker compose down -v
docker compose up --build -d
```

## Production Notes

This is a local learning lab, not a production deployment.

For a real organization:

- use approved base images
- use authenticated Grafana access
- route telemetry to shared or managed backends
- run collectors as a managed telemetry gateway
- enforce retention, access controls, and resource limits
- store dashboard and collector config in version control
- avoid backend-specific code in application services

The local app containers in this lab run as non-root users. Keep that pattern when adapting the demo to internal base images.
