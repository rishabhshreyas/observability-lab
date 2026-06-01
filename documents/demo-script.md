# Demo Script

Use this script when presenting the lab to product managers or teams that are new to observability.

## Setup Before The Demo

Start the stack:

```powershell
docker compose up --build -d
```

Open:

- Observability Lab UI: `http://127.0.0.1:8088`
- Grafana dashboard: `http://localhost:3000/d/lgtm-otel-lab/lgtm-opentelemetry-lab`
- Grafana Explore: `http://localhost:3000/explore`

Keep the dashboard time range on **Last 1 hour** and auto-refresh on **5s**.

## Talk Track

### 1. Show The Product Action

Open the Observability Lab UI and point to the product checkout surface.

Say:

```text
This is a small checkout journey. The customer does not care which service failed.
They only know whether checkout was fast, slow, or broken.
```

Click **Checkout**.

Point out:

- status is successful
- order ID is created
- trace ID is shown
- recent attempts table updates

### 2. Show A Slow But Successful Request

Click **Slow Payment**.

Say:

```text
This is not an outage. The checkout still succeeds, but it is slow enough to affect customer experience.
```

Open the Grafana dashboard.

Point out:

- request rate increased
- error rate did not spike
- latency p95 moved upward

### 3. Show A Failed Transaction

Go back to the Observability Lab UI and click **Payment Failure**.

Copy the trace ID.

Say:

```text
Now we have one failed customer transaction. The trace ID is the handle we use to investigate exactly what happened.
```

Open Grafana Explore and select **Tempo**.

Search the trace ID.

Point out:

- the request crossed api-gateway, checkout-service, and payment-service
- the failing span is in payment authorization
- upstream services report failure because the payment service declined the transaction

### 4. Correlate Logs With The Same Trace

In Grafana Explore, switch to **Loki**.

Run:

```logql
{service_name=~"api-gateway|checkout-service|payment-service"} | json | trace_id="TRACE_ID"
```

Say:

```text
Metrics showed customer impact. The trace showed where the request failed.
The logs explain what the services said during that exact request.
```

### 5. Show Realistic Noise

Return to the Observability Lab UI and click **Random Traffic** a few times.

Say:

```text
Real systems are rarely one clean failure. Random traffic gives us mixed latency and occasional failures,
which is closer to the kind of pattern teams investigate in production.
```

## Optional Advanced Step: Log Spike

Run:

```powershell
curl.exe -X POST "http://localhost:8080/log-spike?lines=200"
```

Then open Loki in Grafana Explore and query:

```logql
{service_name="api-gateway"} | json | message="synthetic log spike"
```

Use this only if you want to show that logs are useful but can become noisy without good filtering.

## Close With This Summary

```text
Metrics tell us something changed.
Traces show where one request spent time or failed.
Logs explain local service details.
The OpenTelemetry Collector keeps the services vendor-neutral while routing telemetry to the backend.
```
