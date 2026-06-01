# Observability Guide

This guide explains how the lab's metrics, traces, and logs connect during a demo.

## Signal Summary

| Signal | Backend | What it answers |
| --- | --- | --- |
| Metrics | Prometheus | How often is this happening? How many errors? How slow is it? |
| Traces | Tempo | Which services participated in one request, and where did time or failure occur? |
| Logs | Loki | What did the service say at the moment of the event? |
| Dashboards | Grafana | How do we view and investigate the signals together? |

## OpenTelemetry Collector Role

The services send OTLP telemetry to the OpenTelemetry Collector.

The Collector then routes each signal:

```text
traces  -> Tempo
metrics -> Prometheus scrape endpoint
logs    -> Loki
```

This keeps the application code vendor-agnostic. If the backend changes later, the preferred first change is Collector configuration, not service code.

## Metrics

The Python services create custom counters and histograms. The Collector exposes them in Prometheus format, and Prometheus scrapes them.

Important metric families include:

| Metric | Service | Purpose |
| --- | --- | --- |
| `lgtm_lab_gateway_checkout_requests_total` | api-gateway | Checkout request count by mode and outcome |
| `lgtm_lab_gateway_checkout_duration_milliseconds_bucket` | api-gateway | Gateway checkout latency histogram |
| `lgtm_lab_checkout_requests_total` | checkout-service | Internal checkout count by mode and outcome |
| `lgtm_lab_checkout_duration_milliseconds_bucket` | checkout-service | Internal checkout latency histogram |
| `lgtm_lab_payment_requests_total` | payment-service | Payment authorization count by mode and outcome |
| `lgtm_lab_payment_duration_milliseconds_bucket` | payment-service | Payment authorization latency histogram |

Common labels:

| Label | Meaning |
| --- | --- |
| `mode` | Demo scenario: `normal`, `slow`, `fail`, or `random` |
| `outcome` | `success` or `error` |
| `service_name` | Service emitting the metric |

Useful PromQL examples:

```promql
sum by (mode, outcome) (rate(lgtm_lab_gateway_checkout_requests_total[5m]))
```

```promql
sum(rate(lgtm_lab_gateway_checkout_requests_total{outcome="error"}[5m]))
/
sum(rate(lgtm_lab_gateway_checkout_requests_total[5m]))
```

```promql
histogram_quantile(
  0.95,
  sum by (le, mode) (rate(lgtm_lab_gateway_checkout_duration_milliseconds_bucket[5m]))
)
```

## Traces

One checkout request creates a distributed trace across services.

Expected service path:

```text
api-gateway -> checkout-service -> payment-service
```

Expected business spans:

| Span | Service | Meaning |
| --- | --- | --- |
| `gateway.checkout` | api-gateway | Public checkout request handling |
| `checkout.reserve-and-pay` | checkout-service | Order orchestration and payment call |
| `payment.authorize` | payment-service | Payment authorization |

OpenTelemetry Flask and requests instrumentation also adds HTTP server and client spans. These are useful because they show the network boundaries between services.

For a failed payment, the span to inspect first is usually:

```text
payment.authorize
```

It should show error status and payment failure attributes.

## Logs

Logs are JSON formatted and include trace context when emitted inside a traced request.

Important log fields:

| Field | Meaning |
| --- | --- |
| `service.name` | Service that emitted the log |
| `message` | Human-readable event |
| `trace_id` | Distributed trace ID |
| `span_id` | Current span ID |
| `order_id` | Demo order ID |
| `mode` | Demo scenario |
| `level` | Log level |

Useful Loki queries:

All application logs:

```logql
{service_name=~"api-gateway|checkout-service|payment-service"} | json
```

Logs for one trace:

```logql
{service_name=~"api-gateway|checkout-service|payment-service"} | json | trace_id="TRACE_ID"
```

Failed checkout logs:

```logql
{service_name="api-gateway"} | json | level="ERROR"
```

Log spike warnings:

```logql
{service_name="api-gateway"} | json | message="synthetic log spike"
```

## End-to-End Investigation Recipe

Use this flow after clicking **Payment Failure** in the UI:

1. Copy the trace ID from the UI.
2. Open Grafana dashboard and confirm the gateway error rate changed.
3. Open Grafana Explore.
4. Select the Tempo datasource.
5. Search by the trace ID.
6. Open the trace waterfall.
7. Find `payment.authorize`.
8. Confirm the payment span is marked as an error.
9. Switch Explore to Loki.
10. Run:

```logql
{service_name=~"api-gateway|checkout-service|payment-service"} | json | trace_id="TRACE_ID"
```

11. Read the logs in request order:

```text
checkout accepted
inventory reserved
payment authorization started
payment authorization failed
payment rejected
checkout failed
```

## How Correlation Works

Correlation works because every service participates in the same trace context.

1. The gateway starts or continues a trace.
2. OpenTelemetry requests instrumentation injects trace headers into downstream HTTP calls.
3. Flask instrumentation extracts trace headers in the receiving service.
4. Logs emitted inside the active span include the current `trace_id` and `span_id`.
5. Metrics use labels such as `mode` and `outcome` to show aggregate behavior.

The trace ID is the bridge for one transaction. Metric labels are the bridge for aggregate behavior.

## What To Look For In Demos

For **Checkout**:

- request rate increases
- error rate stays flat
- trace contains all three services
- logs show success messages

For **Slow Payment**:

- p95 latency rises
- trace shows time concentrated in payment-service
- logs still show success

For **Payment Failure**:

- error rate rises
- trace has an error span in payment-service
- logs explain the synthetic payment decline

For **Random Traffic**:

- metrics show mixed outcomes
- traces and logs let you inspect individual examples

For **Log Spike**:

- Loki receives many warning logs
- checkout metrics are not affected because this is not checkout traffic

