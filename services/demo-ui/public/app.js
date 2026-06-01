const attemptsBody = document.querySelector("#attemptsBody");
const latestResult = document.querySelector("#latestResult");
const scenarioButtons = document.querySelectorAll("[data-mode]");
const clearButton = document.querySelector("#clearButton");
const grafanaMenuButton = document.querySelector("#grafanaMenuButton");
const grafanaMenu = document.querySelector("#grafanaMenu");

const attempts = [];
let latestTraceId = "";

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function setBusy(isBusy) {
  scenarioButtons.forEach((button) => {
    button.disabled = isBusy;
  });
  latestResult.setAttribute("aria-busy", String(isBusy));
}

function setActiveScenario(activeButton) {
  scenarioButtons.forEach((button) => {
    const isActive = button === activeButton;
    button.classList.toggle("active", isActive);
    button.setAttribute("aria-pressed", String(isActive));
  });
}

function scenarioLabel(mode) {
  return {
    normal: "Healthy checkout",
    slow: "Slow payment",
    fail: "Payment failure",
    random: "Random traffic",
  }[mode] || mode;
}

function statusClass(statusCode) {
  if (statusCode >= 200 && statusCode < 300) return "success";
  if (statusCode >= 500 || statusCode === 402) return "failure";
  return "warning";
}

function renderLatest(attempt) {
  const traceId = escapeHtml(attempt.traceId || "not available");
  const orderId = escapeHtml(attempt.orderId || "not available");
  latestTraceId = attempt.traceId || "";
  latestResult.className = `result ${attempt.kind}`;
  latestResult.innerHTML = `
    <div class="status-line">
      <span class="status-dot"></span>
      <strong>${escapeHtml(attempt.statusText)}</strong>
      <span class="badge ${attempt.kind}">${escapeHtml(attempt.statusCode)}</span>
    </div>
    <div class="result-grid">
      <div>
        <span>Trace ID</span>
        <code>${traceId}</code>
      </div>
      <div>
        <span>Order ID</span>
        <code>${orderId}</code>
      </div>
      <div>
        <span>Latency</span>
        <code>${escapeHtml(attempt.latencyMs)} ms</code>
      </div>
    </div>
    <p class="result-note">${escapeHtml(attempt.nextStep)}</p>
    <div id="traceActions" class="trace-actions" ${attempt.traceId ? "" : "hidden"}>
      <button id="copyTraceButton" class="small-button" type="button">Copy Trace ID</button>
      <a id="openExploreLink" class="action-link" href="http://localhost:3000/explore" target="_blank" rel="noreferrer">Open Explore</a>
    </div>
  `;
  document.querySelector("#copyTraceButton")?.addEventListener("click", copyLatestTraceId);
}

function renderAttempts() {
  if (attempts.length === 0) {
    attemptsBody.innerHTML = '<tr class="placeholder-row"><td colspan="6">No attempts yet.</td></tr>';
    return;
  }

  attemptsBody.innerHTML = attempts
    .map(
      (attempt) => `
        <tr>
          <td>${escapeHtml(attempt.time)}</td>
          <td>${escapeHtml(attempt.scenario)}</td>
          <td><span class="badge ${attempt.kind}">${escapeHtml(attempt.statusCode)}</span></td>
          <td>${escapeHtml(attempt.latencyMs)} ms</td>
          <td><code>${escapeHtml(attempt.orderId || "-")}</code></td>
          <td><code>${escapeHtml(attempt.traceId || "-")}</code></td>
        </tr>
      `,
    )
    .join("");
}

async function runCheckout(mode, activeButton) {
  setActiveScenario(activeButton);
  setBusy(true);
  const started = performance.now();
  let statusCode = 0;
  let payload = {};
  let traceId = "";

  try {
    const response = await fetch("/api/checkout", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ mode }),
    });
    statusCode = response.status;
    traceId = response.headers.get("x-trace-id") || "";
    payload = await response.json();
  } catch (error) {
    payload = { error: error.message };
  } finally {
    const latencyMs = Math.round(performance.now() - started);
    const kind = statusClass(statusCode);
    const attempt = {
      time: new Date().toLocaleTimeString(),
      scenario: scenarioLabel(mode),
      statusCode: statusCode || "network error",
      statusText: kind === "success" ? "Checkout completed" : "Checkout failed",
      nextStep: kind === "success"
        ? "Next: open the dashboard to see request rate and latency, or inspect the trace in Tempo."
        : "Next: open Grafana Explore, select Tempo, search this trace ID, and inspect the red payment span.",
      latencyMs,
      orderId: payload.order_id,
      traceId,
      kind,
    };

    attempts.unshift(attempt);
    attempts.splice(12);
    renderLatest(attempt);
    renderAttempts();
    setBusy(false);
  }
}

function setGrafanaMenuOpen(isOpen) {
  grafanaMenu.hidden = !isOpen;
  grafanaMenuButton.setAttribute("aria-expanded", String(isOpen));
}

async function copyLatestTraceId() {
  if (!latestTraceId) return;
  try {
    await navigator.clipboard.writeText(latestTraceId);
    const button = document.querySelector("#copyTraceButton");
    if (!button) return;
    const original = button.textContent;
    button.textContent = "Copied";
    window.setTimeout(() => {
      button.textContent = original;
    }, 1400);
  } catch {
    window.prompt("Copy trace ID", latestTraceId);
  }
}

scenarioButtons.forEach((button) => {
  button.addEventListener("click", () => runCheckout(button.dataset.mode, button));
});

grafanaMenuButton.addEventListener("click", () => {
  setGrafanaMenuOpen(grafanaMenu.hidden);
});

document.addEventListener("click", (event) => {
  if (!grafanaMenuButton.contains(event.target) && !grafanaMenu.contains(event.target)) {
    setGrafanaMenuOpen(false);
  }
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    setGrafanaMenuOpen(false);
  }
});

clearButton.addEventListener("click", () => {
  attempts.length = 0;
  latestResult.className = "result empty";
  latestResult.innerHTML = `
    <div class="status-line">
      <span class="status-dot"></span>
      <strong>No checkout run yet</strong>
    </div>
    <div class="result-grid">
      <div>
        <span>Trace ID</span>
        <code>Waiting for request</code>
      </div>
      <div>
        <span>Order ID</span>
        <code>Not created</code>
      </div>
      <div>
        <span>Latency</span>
        <code>-</code>
      </div>
    </div>
    <p class="result-note">Run a checkout action to create a traceable transaction.</p>
    <div id="traceActions" class="trace-actions" hidden>
      <button id="copyTraceButton" class="small-button" type="button">Copy Trace ID</button>
      <a id="openExploreLink" class="action-link" href="http://localhost:3000/explore" target="_blank" rel="noreferrer">Open Explore</a>
    </div>
  `;
  latestTraceId = "";
  renderAttempts();
});
