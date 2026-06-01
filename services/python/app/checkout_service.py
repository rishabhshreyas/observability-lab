import os
import time

import requests
from flask import Flask, jsonify, request
from opentelemetry import metrics, trace
from opentelemetry.trace import Status, StatusCode

from app.common.observability import configure_observability, get_logger, instrument_flask_app

SERVICE_NAME = os.getenv("SERVICE_NAME", "checkout-service")
PAYMENT_URL = os.getenv("PAYMENT_URL", "http://payment-service:8080")
ALLOWED_MODES = {"normal", "slow", "fail", "random"}

configure_observability(SERVICE_NAME)
logger = get_logger(__name__)
tracer = trace.get_tracer(__name__)
meter = metrics.get_meter(__name__)
checkout_requests = meter.create_counter("checkout.requests", unit="1")
checkout_duration = meter.create_histogram("checkout.duration", unit="ms")

app = Flask(__name__)
instrument_flask_app(app)


@app.get("/healthz")
def healthz():
    return {"status": "ok", "service": SERVICE_NAME}


@app.post("/checkout")
def checkout():
    payload = request.get_json(silent=True) or {}
    order_id = payload.get("order_id", "unknown")
    mode = payload.get("mode", "normal")
    started = time.perf_counter()

    if mode not in ALLOWED_MODES:
        return jsonify({"error": "invalid mode", "allowed_modes": sorted(ALLOWED_MODES)}), 400

    with tracer.start_as_current_span("checkout.reserve-and-pay") as span:
        span.set_attribute("checkout.mode", mode)
        span.set_attribute("checkout.order_id", order_id)
        logger.info("inventory reserved", extra={"order_id": order_id, "mode": mode})

        try:
            response = requests.post(f"{PAYMENT_URL}/pay", json={"order_id": order_id, "mode": mode}, timeout=7)
            duration_ms = (time.perf_counter() - started) * 1000
            outcome = "success" if response.ok else "error"
            attrs = {"mode": mode, "outcome": outcome}
            checkout_requests.add(1, attrs)
            checkout_duration.record(duration_ms, attrs)

            if not response.ok:
                span.set_status(Status(StatusCode.ERROR, response.text[:200]))
                logger.error("payment rejected", extra={"order_id": order_id, "mode": mode, "status_code": response.status_code})
                return jsonify({"order_id": order_id, "status": "payment_failed", "payment": response.json()}), 502

            logger.info("order submitted", extra={"order_id": order_id, "mode": mode, "duration_ms": round(duration_ms, 2)})
            return jsonify({"order_id": order_id, "status": "submitted", "payment": response.json()})
        except requests.RequestException as exc:
            duration_ms = (time.perf_counter() - started) * 1000
            checkout_requests.add(1, {"mode": mode, "outcome": "error"})
            checkout_duration.record(duration_ms, {"mode": mode, "outcome": "error"})
            span.record_exception(exc)
            span.set_status(Status(StatusCode.ERROR, str(exc)))
            logger.exception("payment call crashed", extra={"order_id": order_id, "mode": mode})
            return jsonify({"order_id": order_id, "status": "payment_unavailable"}), 503
