const stream = document.getElementById("stream");
const connPill = document.getElementById("conn-pill");
const fpsPill = document.getElementById("fps-pill");
const statePill = document.getElementById("state-pill");
const surfaceEl = document.getElementById("surface");
const selectionMsg = document.getElementById("selection-msg");
const selectionMeta = document.getElementById("selection-meta");
const lemmaEl = document.getElementById("lemma");
const morphEl = document.getElementById("morphology");
const defsEl = document.getElementById("definitions");
const sourceEl = document.getElementById("source");
const altsEl = document.getElementById("alternatives");
const historyEl = document.getElementById("history");
const copyBtn = document.getElementById("copy-btn");
const pinBtn = document.getElementById("pin-btn");
const cameraSelect = document.getElementById("camera-select");
const debugToggle = document.getElementById("debug-toggle");
const sourceSelect = document.getElementById("source-select");
const scanBtn = document.getElementById("scan-btn");
const calibrateBtn = document.getElementById("calibrate-btn");
const clearRoiBtn = document.getElementById("clear-roi-btn");
const calHint = document.getElementById("cal-hint");
const alertsEl = document.getElementById("alerts");

const history = [];
let lastSurface = "";
let calibrating = false;
let dragStart = null;
let pinned = false;

const WARN_STATES = new Set([
  "OCR_UNCERTAIN",
  "WORD_NOT_FOUND",
  "MULTIPLE_MORPHOLOGICAL_ANALYSES",
]);
const BAD_STATES = new Set(["CAMERA_ERROR"]);

function wsUrl() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  return `${proto}://${location.host}/ws`;
}

function connect() {
  const socket = new WebSocket(wsUrl());
  socket.onopen = () => {
    connPill.textContent = "live";
    socket.send(JSON.stringify({ type: "start" }));
  };
  socket.onclose = () => {
    connPill.textContent = "reconnecting";
    setTimeout(connect, 1200);
  };
  socket.onmessage = (event) => {
    const data = JSON.parse(event.data);
    handleEvent(data);
  };
}

function setStatePill(state) {
  statePill.textContent = state || "—";
  statePill.classList.remove("warn", "good", "bad");
  if (WARN_STATES.has(state)) statePill.classList.add("warn");
  else if (BAD_STATES.has(state)) statePill.classList.add("bad");
  else if (state === "LOOKUP_SUCCESS" || state === "SELECTED") statePill.classList.add("good");
}

function handleEvent(data) {
  if (data.type === "hand_state") {
    return;
  }
  if (data.type === "word_cleared") {
    if (pinned) return;
    setStatePill(data.state || "NO_WORD");
    surfaceEl.textContent = "—";
    selectionMsg.textContent = data.message || "No word selected.";
    lemmaEl.textContent = "—";
    morphEl.textContent = "—";
    defsEl.innerHTML = "";
    sourceEl.textContent = "";
    altsEl.innerHTML = "";
    copyBtn.disabled = true;
    lastSurface = "";
    return;
  }
  if (data.type === "word_selected") {
    if (pinned) return;
    renderResult(data);
  }
  if (data.type === "ocr_update") {
    const err = data.error ? ` · ${data.error}` : "";
    selectionMeta.textContent = `OCR: ${data.word_count} words in ${Math.round(data.ocr_ms || 0)} ms${err}`;
  }
  if (data.type === "error") {
    if (pinned) return;
    setStatePill(data.state || "ERROR");
    selectionMsg.textContent = data.message || "Error";
  }
}

function renderResult(data) {
  setStatePill(data.state || "SELECTED");
  surfaceEl.textContent = data.surface || "—";
  selectionMsg.textContent = data.message || "";
  lemmaEl.textContent = data.lemma || data.surface || "—";
  morphEl.textContent = data.morphology?.label || "—";
  defsEl.innerHTML = "";
  (data.definitions || []).forEach((text) => {
    const li = document.createElement("li");
    li.textContent = text;
    defsEl.appendChild(li);
  });
  const sourceBits = [];
  if (data.source) sourceBits.push(`Source: ${data.source}`);
  if (data.match_mode === "fuzzy") sourceBits.push("fuzzy OCR match");
  sourceEl.textContent = sourceBits.join(" · ");
  altsEl.innerHTML = "";
  if (data.alternatives && data.alternatives.length) {
    const block = document.createElement("div");
    block.className = "alt";
    block.innerHTML = `<strong>Other analyses</strong><br>${data.alternatives
      .map((item) => `${item.lemma} — ${item.label}`)
      .join("<br>")}`;
    altsEl.appendChild(block);
  }
  const conf = data.confidence || {};
  const bits = [];
  if (conf.ocr != null) bits.push(`OCR ${Math.round(conf.ocr * 100)}%`);
  if (conf.selection != null) bits.push(`sel ${Math.round(conf.selection * 100)}%`);
  if (conf.morphology != null) bits.push(`morph ${Math.round(conf.morphology * 100)}%`);
  selectionMeta.textContent = bits.join(" · ");
  copyBtn.disabled = !data.surface;
  copyBtn.dataset.word = data.surface || "";
  if (data.surface && data.surface !== lastSurface) {
    lastSurface = data.surface;
    history.unshift(data.surface);
    renderHistory();
  }
}

function renderHistory() {
  historyEl.innerHTML = "";
  history.slice(0, 12).forEach((word) => {
    const li = document.createElement("li");
    li.textContent = word;
    li.title = "Look up this word";
    li.addEventListener("click", () => lookupWord(word));
    historyEl.appendChild(li);
  });
}

async function lookupWord(word) {
  const res = await fetch(`/api/lookup?q=${encodeURIComponent(word)}`);
  const data = await res.json();
  pinned = false;
  pinBtn.classList.remove("active");
  pinBtn.textContent = "Pin definition";
  renderResult(data);
}

function renderAlerts(alerts) {
  alertsEl.innerHTML = "";
  (alerts || []).forEach((alert) => {
    const div = document.createElement("div");
    div.className = `alert ${alert.level || "warn"}`;
    div.textContent = alert.text;
    alertsEl.appendChild(div);
  });
}

async function refreshStatus() {
  const res = await fetch("/api/status");
  const status = await res.json();
  const busy = status.ocr_busy ? " · OCR" : "";
  fpsPill.textContent = `${(status.fps || 0).toFixed(0)} fps${busy}`;
  debugToggle.checked = !!status.debug;
  sourceSelect.value = status.word_source || "fixture";
  renderAlerts(status.alerts);
  cameraSelect.innerHTML = "";
  (status.cameras || []).forEach((cam) => {
    const opt = document.createElement("option");
    opt.value = String(cam.index);
    opt.textContent = `Camera ${cam.index} (${cam.width}x${cam.height})`;
    if (cam.index === status.camera_index) opt.selected = true;
    cameraSelect.appendChild(opt);
  });
  if (!status.cameras || !status.cameras.length) {
    const opt = document.createElement("option");
    opt.textContent = "No camera detected";
    cameraSelect.appendChild(opt);
  }
}

copyBtn.addEventListener("click", async () => {
  const word = copyBtn.dataset.word;
  if (word) await navigator.clipboard.writeText(word);
});

pinBtn.addEventListener("click", () => {
  pinned = !pinned;
  pinBtn.classList.toggle("active", pinned);
  pinBtn.textContent = pinned ? "Unpin definition" : "Pin definition";
});

cameraSelect.addEventListener("change", async () => {
  await fetch("/api/camera", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ index: Number(cameraSelect.value) }),
  });
});

debugToggle.addEventListener("change", async () => {
  await fetch(`/api/debug?enabled=${debugToggle.checked}`, { method: "POST" });
});

sourceSelect.addEventListener("change", async () => {
  await fetch("/api/word-source", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ source: sourceSelect.value }),
  });
});

scanBtn.addEventListener("click", async () => {
  sourceSelect.value = "ocr";
  await fetch("/api/ocr/scan", { method: "POST" });
});

calibrateBtn.addEventListener("click", () => {
  calibrating = !calibrating;
  calHint.classList.toggle("hidden", !calibrating);
  calibrateBtn.textContent = calibrating ? "Cancel calibration" : "Calibrate page";
});

clearRoiBtn.addEventListener("click", async () => {
  await fetch("/api/calibration", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ roi: [0, 0, 1, 1] }),
  });
});

function imgPoint(event) {
  const rect = stream.getBoundingClientRect();
  const x = (event.clientX - rect.left) / rect.width;
  const y = (event.clientY - rect.top) / rect.height;
  return {
    x: Math.min(1, Math.max(0, x)),
    y: Math.min(1, Math.max(0, y)),
  };
}

stream.addEventListener("mousedown", (event) => {
  if (!calibrating) return;
  dragStart = imgPoint(event);
});

stream.addEventListener("mouseup", async (event) => {
  if (!calibrating || !dragStart) return;
  const end = imgPoint(event);
  const roi = [
    Math.min(dragStart.x, end.x),
    Math.min(dragStart.y, end.y),
    Math.max(dragStart.x, end.x),
    Math.max(dragStart.y, end.y),
  ];
  dragStart = null;
  calibrating = false;
  calHint.classList.add("hidden");
  calibrateBtn.textContent = "Calibrate page";
  await fetch("/api/calibration", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ roi }),
  });
});

connect();
refreshStatus();
setInterval(refreshStatus, 2000);
