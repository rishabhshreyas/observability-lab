import os
import time
import uuid

import requests
from flask import Flask, jsonify, request
from opentelemetry import metrics, trace
from opentelemetry.trace import Status, StatusCode

from app.common.observability import configure_observability, get_logger, instrument_flask_app

SERVICE_NAME = os.getenv("SERVICE_NAME", "api-gateway")
CHECKOUT_URL = os.getenv("CHECKOUT_URL", "http://checkout-service:8080")
ALLOWED_MODES = {"normal", "slow", "fail", "random"}

configure_observability(SERVICE_NAME)
logger = get_logger(__name__)
tracer = trace.get_tracer(__name__)
meter = metrics.get_meter(__name__)
checkout_requests = meter.create_counter("gateway.checkout.requests", unit="1")
checkout_duration = meter.create_histogram("gateway.checkout.duration", unit="ms")

app = Flask(__name__)
instrument_flask_app(app)


@app.get("/healthz")
def healthz():
    return {"status": "ok", "service": SERVICE_NAME}


@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    payload = request.get_json(silent=True) or {}
    mode = request.args.get("mode") or payload.get("mode", "normal")
    order_id = request.args.get("order_id") or payload.get("order_id") or str(uuid.uuid4())
    started = time.perf_counter()
    attributes = {"mode": mode}

    if mode not in ALLOWED_MODES:
        return jsonify({"error": "invalid mode", "allowed_modes": sorted(ALLOWED_MODES)}), 400

    with tracer.start_as_current_span("gateway.checkout") as span:
        span.set_attribute("checkout.mode", mode)
        span.set_attribute("checkout.order_id", order_id)
        logger.info("checkout accepted", extra={"order_id": order_id, "mode": mode})
        try:
            response = requests.post(
                f"{CHECKOUT_URL}/checkout",
                json={"order_id": order_id, "mode": mode},
                timeout=8,
            )
            duration_ms = (time.perf_counter() - started) * 1000
            outcome = "success" if response.ok else "error"
            attributes["outcome"] = outcome
            checkout_requests.add(1, attributes)
            checkout_duration.record(duration_ms, attributes)

            if not response.ok:
                span.set_status(Status(StatusCode.ERROR, response.text[:200]))
                logger.error(
                    "checkout failed",
                    extra={"order_id": order_id, "mode": mode, "status_code": response.status_code},
                )
                return jsonify({"order_id": order_id, "status": "failed", "downstream": response.json()}), 502

            logger.info("checkout completed", extra={"order_id": order_id, "mode": mode, "duration_ms": round(duration_ms, 2)})
            return jsonify({"order_id": order_id, "status": "confirmed", "details": response.json()})
        except requests.RequestException as exc:
            duration_ms = (time.perf_counter() - started) * 1000
            checkout_requests.add(1, {"mode": mode, "outcome": "error"})
            checkout_duration.record(duration_ms, {"mode": mode, "outcome": "error"})
            span.record_exception(exc)
            span.set_status(Status(StatusCode.ERROR, str(exc)))
            logger.exception("checkout request crashed", extra={"order_id": order_id, "mode": mode})
            return jsonify({"order_id": order_id, "status": "failed", "error": "checkout unavailable"}), 503


@app.post("/log-spike")
def log_spike():
    payload = request.get_json(silent=True) or {}
    raw_lines = payload.get("lines", request.args.get("lines", 100))
    try:
        lines = int(raw_lines)
    except (TypeError, ValueError):
        return jsonify({"error": "invalid lines", "message": "lines must be an integer between 1 and 1000"}), 400

    lines = max(1, min(lines, 1000))
    spike_id = str(uuid.uuid4())
    for index in range(lines):
        logger.warning("synthetic log spike", extra={"spike_id": spike_id, "line": index + 1, "lines": lines})
    return jsonify({"status": "emitted", "spike_id": spike_id, "lines": lines})
