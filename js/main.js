// ============================================================
// main.js -- Acoustic DOA Console frontend logic
// ============================================================

const angleSlider = document.getElementById("angle-slider");
const angleValue = document.getElementById("angle-value");
const randomToggle = document.getElementById("random-angle-toggle");
const distanceSlider = document.getElementById("distance-slider");
const distanceValue = document.getElementById("distance-value");
const snrSlider = document.getElementById("snr-slider");
const snrValue = document.getElementById("snr-value");
const fireBtn = document.getElementById("fire-btn");
const clearBtn = document.getElementById("clear-btn");
const lastResultEl = document.getElementById("last-result");
const logBody = document.getElementById("log-body");

const scopeSvg = document.getElementById("scope-svg");
const waveformSvg = document.getElementById("waveform-svg");

// ---------------- Slider readouts ----------------
angleSlider.addEventListener("input", () => {
  angleValue.textContent = `${angleSlider.value}\u00B0`;
});
distanceSlider.addEventListener("input", () => {
  distanceValue.textContent = `${distanceSlider.value} m`;
});
snrSlider.addEventListener("input", () => {
  snrValue.textContent = `${snrSlider.value} dB`;
});
angleSlider.disabled = randomToggle.checked;
randomToggle.addEventListener("change", () => {
  angleSlider.disabled = randomToggle.checked;
});

// ============================================================
// SCOPE (radar compass) rendering
// ============================================================
const SCOPE_SIZE = 400;
const SCOPE_CENTER = SCOPE_SIZE / 2;
const SCOPE_RADIUS = 160;

function polarToXY(angleDeg, radius) {
  // angle 0 = East (+x), increases counter-clockwise, screen-Y flipped
  const rad = (angleDeg * Math.PI) / 180;
  const x = SCOPE_CENTER + radius * Math.cos(rad);
  const y = SCOPE_CENTER - radius * Math.sin(rad);
  return [x, y];
}

function svgEl(tag, attrs) {
  const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const k in attrs) el.setAttribute(k, attrs[k]);
  return el;
}

let sweepAngle = 0;
let lastResult = null;

function renderScopeStatic() {
  scopeSvg.innerHTML = "";

  // Range rings
  [0.4, 0.7, 1.0].forEach((frac) => {
    scopeSvg.appendChild(
      svgEl("circle", {
        cx: SCOPE_CENTER, cy: SCOPE_CENTER, r: SCOPE_RADIUS * frac,
        fill: "none", stroke: "#17212B", "stroke-width": 1,
      })
    );
  });

  // Degree ticks every 30 deg + labels every 90
  for (let a = 0; a < 360; a += 30) {
    const [x1, y1] = polarToXY(a, SCOPE_RADIUS);
    const [x2, y2] = polarToXY(a, SCOPE_RADIUS - 8);
    scopeSvg.appendChild(
      svgEl("line", { x1, y1, x2, y2, stroke: "#2A3742", "stroke-width": 1.5 })
    );
    if (a % 90 === 0) {
      const [lx, ly] = polarToXY(a, SCOPE_RADIUS + 18);
      const label = svgEl("text", {
        x: lx, y: ly, fill: "#6E8091", "font-size": 11,
        "text-anchor": "middle", "dominant-baseline": "middle",
        "font-family": "IBM Plex Mono, monospace",
      });
      label.textContent = `${a}\u00B0`;
      scopeSvg.appendChild(label);
    }
  }

  // Mic array (small square) at center
  const halfSpacing = 14;
  const micOffsets = [
    [halfSpacing, -halfSpacing], [-halfSpacing, -halfSpacing],
    [-halfSpacing, halfSpacing], [halfSpacing, halfSpacing],
  ];
  micOffsets.forEach(([dx, dy]) => {
    scopeSvg.appendChild(
      svgEl("rect", {
        x: SCOPE_CENTER + dx - 3, y: SCOPE_CENTER + dy - 3,
        width: 6, height: 6, rx: 1,
        fill: "#3A4A57",
      })
    );
  });
}

function renderSweep() {
  const existing = scopeSvg.querySelector("#sweep-line");
  if (existing) existing.remove();
  const [x, y] = polarToXY(sweepAngle, SCOPE_RADIUS);
  const sweep = svgEl("line", {
    id: "sweep-line",
    x1: SCOPE_CENTER, y1: SCOPE_CENTER, x2: x, y2: y,
    stroke: "#2C5661", "stroke-width": 2, opacity: 0.55,
  });
  scopeSvg.insertBefore(sweep, scopeSvg.firstChild.nextSibling);
}

function renderBearings(result) {
  ["#bearing-actual", "#bearing-estimated", "#bearing-arc"].forEach((sel) => {
    const el = scopeSvg.querySelector(sel);
    if (el) el.remove();
  });
  if (!result || !result.detected) return;

  const [ax, ay] = polarToXY(result.actual_angle, SCOPE_RADIUS);
  const actualLine = svgEl("line", {
    id: "bearing-actual",
    x1: SCOPE_CENTER, y1: SCOPE_CENTER, x2: ax, y2: ay,
    stroke: "#E8A33D", "stroke-width": 2.5,
  });
  scopeSvg.appendChild(actualLine);

  if (result.estimated_angle !== null) {
    const [ex, ey] = polarToXY(result.estimated_angle, SCOPE_RADIUS * 0.92);
    const estLine = svgEl("line", {
      id: "bearing-estimated",
      x1: SCOPE_CENTER, y1: SCOPE_CENTER, x2: ex, y2: ey,
      stroke: "#57C7E3", "stroke-width": 2.5, "stroke-dasharray": "6 4",
    });
    scopeSvg.appendChild(estLine);
  }

  const dot = svgEl("circle", {
    id: "bearing-arc", cx: ax, cy: ay, r: 5, fill: "#E8A33D",
  });
  scopeSvg.appendChild(dot);
}

function animateScope() {
  sweepAngle = (sweepAngle + 1.2) % 360;
  renderSweep();
  requestAnimationFrame(animateScope);
}

function renderWaveform(samples) {
  waveformSvg.innerHTML = "";
  if (!samples || samples.length === 0) return;
  const w = 700, h = 140, midY = h / 2;
  const maxAbs = Math.max(...samples.map((v) => Math.abs(v)), 1e-6);
  const step = w / (samples.length - 1);

  let d = "";
  samples.forEach((v, i) => {
    const x = i * step;
    const y = midY - (v / maxAbs) * (midY - 10);
    d += (i === 0 ? "M" : "L") + x.toFixed(1) + "," + y.toFixed(1) + " ";
  });

  waveformSvg.appendChild(
    svgEl("line", { x1: 0, y1: midY, x2: w, y2: midY, stroke: "#1E2831", "stroke-width": 1 })
  );
  waveformSvg.appendChild(
    svgEl("path", { d, fill: "none", stroke: "#57C7E3", "stroke-width": 1.4 })
  );
}

// ============================================================
// API calls
// ============================================================
async function fireSimulation() {
  fireBtn.disabled = true;
  fireBtn.textContent = "FIRING...";

  const payload = {
    angle: parseFloat(angleSlider.value),
    random_angle: randomToggle.checked,
    distance_m: parseFloat(distanceSlider.value),
    snr_db: parseFloat(snrSlider.value),
  };

  try {
    const res = await fetch("/api/simulate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const result = await res.json();
    if (!res.ok) throw new Error(result.error || "Simulation failed");

    lastResult = result;
    if (!randomToggle.checked) {
      // keep slider as-is
    } else {
      angleSlider.value = Math.round(result.actual_angle);
      angleValue.textContent = `${angleSlider.value}\u00B0`;
    }

    renderBearings(result);
    renderWaveform(result.waveform_preview);
    updateLastResultPanel(result);
    await Promise.all([refreshHistory(), refreshStats()]);
  } catch (err) {
    lastResultEl.innerHTML = `<p class="muted">Error: ${err.message}</p>`;
  } finally {
    fireBtn.disabled = false;
    fireBtn.innerHTML = '<span class="btn-icon">&#9679;</span> FIRE SIMULATED SHOT';
  }
}

function updateLastResultPanel(result) {
  if (!result.detected) {
    lastResultEl.innerHTML = `<p class="muted">No impulsive event detected (signal too weak vs. noise floor).</p>`;
    return;
  }
  lastResultEl.innerHTML = `
    <div class="row"><span>Actual bearing</span><span>${result.actual_angle}&deg;</span></div>
    <div class="row"><span>Estimated bearing</span><span>${result.estimated_angle}&deg;</span></div>
    <div class="row"><span>Error</span><span>${result.error_deg}&deg;</span></div>
    <div class="row"><span>Confidence</span><span>${result.confidence}</span></div>
    <div class="row"><span>Distance / SNR</span><span>${result.distance_m} m / ${result.snr_db} dB</span></div>
  `;
}

async function refreshHistory() {
  const res = await fetch("/api/history?limit=50");
  const rows = await res.json();
  if (rows.length === 0) {
    logBody.innerHTML = `<tr><td colspan="6" class="muted">No events logged.</td></tr>`;
    return;
  }
  logBody.innerHTML = rows.map((r) => `
    <tr>
      <td>${r.id}</td>
      <td>${r.timestamp.replace("T", " ").replace("Z", "")}</td>
      <td>${r.actual_angle ?? "&mdash;"}</td>
      <td>${r.estimated_angle ?? "&mdash;"}</td>
      <td>${r.error_deg ?? "&mdash;"}</td>
      <td>${r.confidence ?? "&mdash;"}</td>
    </tr>
  `).join("");
}

async function refreshStats() {
  const res = await fetch("/api/stats");
  const stats = await res.json();
  document.getElementById("stat-total").textContent = stats.total_events;
  document.getElementById("stat-detected").textContent = stats.detected_events;
  document.getElementById("stat-error").textContent =
    stats.avg_error_deg !== null ? `${stats.avg_error_deg}` : "\u2014";
  document.getElementById("stat-confidence").textContent =
    stats.avg_confidence !== null ? `${stats.avg_confidence}` : "\u2014";
}

async function clearHistory() {
  await fetch("/api/clear", { method: "POST" });
  lastResult = null;
  renderBearings(null);
  renderWaveform([]);
  lastResultEl.innerHTML = `<p class="muted">No event yet. Fire a simulated shot to begin.</p>`;
  await Promise.all([refreshHistory(), refreshStats()]);
}

// ============================================================
// Init
// ============================================================
fireBtn.addEventListener("click", fireSimulation);
clearBtn.addEventListener("click", clearHistory);

renderScopeStatic();
animateScope();
refreshHistory();
refreshStats();
