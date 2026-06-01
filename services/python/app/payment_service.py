import os
import random
import time

from flask import Flask, jsonify, request
from opentelemetry import metrics, trace
from opentelemetry.trace import Status, StatusCode

from app.common.observability import configure_observability, get_logger, instrument_flask_app

SERVICE_NAME = os.getenv("SERVICE_NAME", "payment-service")
ALLOWED_MODES = {"normal", "slow", "fail", "random"}

configure_observability(SERVICE_NAME)
logger = get_logger(__name__)
tracer = trace.get_tracer(__name__)
meter = metrics.get_meter(__name__)
payment_requests = meter.create_counter("payment.requests", unit="1")
payment_duration = meter.create_histogram("payment.duration", unit="ms")

app = Flask(__name__)
instrument_flask_app(app)


@app.get("/healthz")
def healthz():
    return {"status": "ok", "service": SERVICE_NAME}


@app.post("/pay")
def pay():
    payload = request.get_json(silent=True) or {}
    order_id = payload.get("order_id", "unknown")
    mode = payload.get("mode", "normal")
    started = time.perf_counter()

    if mode not in ALLOWED_MODES:
        return jsonify({"error": "invalid mode", "allowed_modes": sorted(ALLOWED_MODES)}), 400

    with tracer.start_as_current_span("payment.authorize") as span:
        span.set_attribute("payment.mode", mode)
        span.set_attribute("checkout.order_id", order_id)
        logger.info("payment authorization started", extra={"order_id": order_id, "mode": mode})

        if mode == "slow":
            time.sleep(2.5)
        elif mode == "random":
            time.sleep(random.uniform(0.05, 0.8))

        failed = mode == "fail" or (mode == "random" and random.random() < 0.35)
        duration_ms = (time.perf_counter() - started) * 1000

        if failed:
            payment_requests.add(1, {"mode": mode, "outcome": "error"})
            payment_duration.record(duration_ms, {"mode": mode, "outcome": "error"})
            span.set_status(Status(StatusCode.ERROR, "synthetic payment failure"))
            logger.error("payment authorization failed", extra={"order_id": order_id, "mode": mode, "duration_ms": round(duration_ms, 2)})
            return jsonify({"order_id": order_id, "status": "declined", "reason": "synthetic payment failure"}), 402

        payment_requests.add(1, {"mode": mode, "outcome": "success"})
        payment_duration.record(duration_ms, {"mode": mode, "outcome": "success"})
        logger.info("payment authorization completed", extra={"order_id": order_id, "mode": mode, "duration_ms": round(duration_ms, 2)})
        return jsonify({"order_id": order_id, "status": "authorized", "amount": 42.0, "currency": "USD"})
