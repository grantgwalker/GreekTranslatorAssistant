const FEED_KEY = "greek-reader-feed-v1";
const FEED_STATES = new Set([
  "LOOKUP_SUCCESS",
  "OCR_UNCERTAIN",
  "MULTIPLE_MORPHOLOGICAL_ANALYSES",
  "WORD_NOT_FOUND",
  "SELECTED",
]);
const WARN_STATES = new Set([
  "OCR_UNCERTAIN",
  "WORD_NOT_FOUND",
  "MULTIPLE_MORPHOLOGICAL_ANALYSES",
]);
const BAD_STATES = new Set(["CAMERA_ERROR"]);

const stream = document.getElementById("stream");
const still = document.getElementById("still");
const stillWrap = document.getElementById("still-wrap");
const stillCanvas = document.getElementById("still-canvas");
const connPill = document.getElementById("conn-pill");
const fpsPill = document.getElementById("fps-pill");
const statePill = document.getElementById("state-pill");
const modePill = document.getElementById("mode-pill");
const cameraSelect = document.getElementById("camera-select");
const debugToggle = document.getElementById("debug-toggle");
const sourceSelect = document.getElementById("source-select");
const scanBtn = document.getElementById("scan-btn");
const captureBtn = document.getElementById("capture-btn");
const uploadBtn = document.getElementById("upload-btn");
const uploadInput = document.getElementById("upload-input");
const resumeBtn = document.getElementById("resume-btn");
const calibrateBtn = document.getElementById("calibrate-btn");
const clearRoiBtn = document.getElementById("clear-roi-btn");
const clearFeedBtn = document.getElementById("clear-feed-btn");
const calHint = document.getElementById("cal-hint");
const alertsEl = document.getElementById("alerts");
const feedEl = document.getElementById("feed");
const feedEmpty = document.getElementById("feed-empty");

let feed = loadFeed();
let currentKey = "";
let photoMode = false;
let calibrating = false;
let dragStart = null;
let captureWords = [];
let captureSize = { width: 0, height: 0 };
let highlightedBox = null;

function wsUrl() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  return `${proto}://${location.host}/ws`;
}

function loadFeed() {
  try {
    const raw = localStorage.getItem(FEED_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function saveFeed() {
  localStorage.setItem(FEED_KEY, JSON.stringify(feed));
}

function cardKey(data) {
  return data.search_key || data.surface || "";
}

function setStatePill(state) {
  statePill.textContent = state || "—";
  statePill.classList.remove("warn", "good", "bad");
  if (WARN_STATES.has(state)) statePill.classList.add("warn");
  else if (BAD_STATES.has(state)) statePill.classList.add("bad");
  else if (state === "LOOKUP_SUCCESS" || state === "SELECTED") statePill.classList.add("good");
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
    handleEvent(JSON.parse(event.data));
  };
}

function handleEvent(data) {
  if (data.type === "hand_state") return;
  if (data.type === "word_cleared") {
    setStatePill(data.state || "NO_WORD");
    currentKey = "";
    renderFeed();
    return;
  }
  if (data.type === "word_selected") {
    if (photoMode) return;
    ingestLookup(data);
  }
  if (data.type === "ocr_update" && data.error) {
    renderAlerts([{ level: "warn", text: data.error }]);
  }
  if (data.type === "error") {
    setStatePill(data.state || "ERROR");
  }
}

function ingestLookup(data) {
  if (!FEED_STATES.has(data.state) && data.state !== "SELECTED") {
    setStatePill(data.state || "SELECTED");
    return;
  }
  if (!data.surface && !data.search_key) return;
  setStatePill(data.state || "SELECTED");
  const key = cardKey(data);
  currentKey = key;
  const existing = feed.findIndex((item) => cardKey(item) === key);
  if (existing >= 0) {
    feed[existing] = { ...feed[existing], ...data };
    const [card] = feed.splice(existing, 1);
    feed.unshift(card);
  } else {
    feed.unshift(data);
  }
  saveFeed();
  renderFeed();
}

function renderFeed() {
  feedEl.innerHTML = "";
  feedEmpty.classList.toggle("hidden", feed.length > 0);
  feed.forEach((data) => {
    const key = cardKey(data);
    const card = document.createElement("article");
    card.className = "card";
    card.dataset.key = key;
    if (key && key === currentKey) card.classList.add("current");
    if (WARN_STATES.has(data.state)) card.classList.add("warn");

    const badge =
      data.state === "OCR_UNCERTAIN"
        ? "Uncertain OCR"
        : data.state === "MULTIPLE_MORPHOLOGICAL_ANALYSES"
          ? "Multiple analyses"
          : data.state === "WORD_NOT_FOUND"
            ? "Not found"
            : data.match_mode === "fuzzy"
              ? "Fuzzy match"
              : "";

    const defs = (data.definitions || [])
      .map((text) => `<li>${escapeHtml(text)}</li>`)
      .join("");
    const alts = (data.alternatives || [])
      .map((item) => `${escapeHtml(item.lemma)} — ${escapeHtml(item.label)}`)
      .join("<br>");
    const sourceBits = [];
    if (data.source) sourceBits.push(`Source: ${data.source}`);
    if (data.match_mode === "fuzzy") sourceBits.push("fuzzy OCR match");

    card.innerHTML = `
      <div class="card-top">
        <p class="surface">${escapeHtml(data.surface || "—")}</p>
        ${badge ? `<span class="badge">${escapeHtml(badge)}</span>` : ""}
      </div>
      <p class="lemma">${escapeHtml(data.lemma || data.surface || "—")}</p>
      <p class="morph">${escapeHtml(data.morphology?.label || "—")}</p>
      ${data.message ? `<p class="muted">${escapeHtml(data.message)}</p>` : ""}
      <ul>${defs}</ul>
      <p class="muted">${escapeHtml(sourceBits.join(" · "))}</p>
      ${alts ? `<div class="alt"><strong>Other analyses</strong><br>${alts}</div>` : ""}
      <div class="card-actions">
        <button type="button" data-copy="${escapeHtml(data.surface || "")}">Copy</button>
        <button type="button" data-dismiss="${escapeHtml(key)}">Dismiss</button>
      </div>
    `;
    card.querySelector("[data-copy]")?.addEventListener("click", async (event) => {
      event.stopPropagation();
      const word = event.currentTarget.getAttribute("data-copy");
      if (word) await navigator.clipboard.writeText(word);
    });
    card.querySelector("[data-dismiss]")?.addEventListener("click", (event) => {
      event.stopPropagation();
      const dismissKey = event.currentTarget.getAttribute("data-dismiss");
      feed = feed.filter((item) => cardKey(item) !== dismissKey);
      if (currentKey === dismissKey) currentKey = "";
      saveFeed();
      renderFeed();
    });
    feedEl.appendChild(card);
  });
  const current = feedEl.querySelector(".card.current");
  if (current) current.scrollIntoView({ block: "nearest" });
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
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

function setPhotoMode(on) {
  photoMode = on;
  stillWrap.classList.toggle("hidden", !on);
  stream.classList.toggle("hidden", on);
  captureBtn.classList.toggle("hidden", on);
  uploadBtn.classList.toggle("hidden", on);
  resumeBtn.classList.toggle("hidden", !on);
  modePill.textContent = on ? "photo" : "live";
  if (!on) {
    highlightedBox = null;
    captureWords = [];
  }
}

function showStill(data) {
  captureWords = data.words || [];
  captureSize = { width: data.width, height: data.height };
  still.src = `data:image/jpeg;base64,${data.jpeg_base64}`;
  highlightedBox = null;
  setPhotoMode(true);
  still.onload = () => drawCaptureOverlay();
  if (data.error) renderAlerts([{ level: "warn", text: data.error }]);
  sourceSelect.value = "ocr";
}

async function capturePage() {
  captureBtn.disabled = true;
  captureBtn.textContent = "Capturing…";
  try {
    const res = await fetch("/api/capture", { method: "POST" });
    const data = await res.json();
    if (!res.ok) {
      renderAlerts([{ level: "warn", text: data.detail || "Capture failed." }]);
      return;
    }
    showStill(data);
  } finally {
    captureBtn.disabled = false;
    captureBtn.textContent = "Capture page";
  }
}

async function uploadPage(file) {
  if (!file) return;
  uploadBtn.disabled = true;
  uploadBtn.textContent = "Uploading…";
  try {
    const body = new FormData();
    body.append("file", file);
    const res = await fetch("/api/upload", { method: "POST", body });
    const data = await res.json();
    if (!res.ok) {
      renderAlerts([{ level: "warn", text: data.detail || "Upload failed." }]);
      return;
    }
    showStill(data);
  } finally {
    uploadBtn.disabled = false;
    uploadBtn.textContent = "Upload page";
    uploadInput.value = "";
  }
}

function resumeLive() {
  setPhotoMode(false);
  stream.src = `/stream?t=${Date.now()}`;
}

function containedImageRect(el, naturalWidth, naturalHeight) {
  const rect = el.getBoundingClientRect();
  const scale = Math.min(rect.width / naturalWidth, rect.height / naturalHeight);
  const width = naturalWidth * scale;
  const height = naturalHeight * scale;
  return {
    scale,
    width,
    height,
    left: rect.left + (rect.width - width) / 2,
    top: rect.top + (rect.height - height) / 2,
  };
}

function imagePixelFromEvent(event) {
  const layout = containedImageRect(stillCanvas, captureSize.width, captureSize.height);
  return {
    x: (event.clientX - layout.left) / layout.scale,
    y: (event.clientY - layout.top) / layout.scale,
  };
}

function distanceToBox(x, y, bbox) {
  const [x1, y1, x2, y2] = bbox;
  const dx = Math.max(x1 - x, 0, x - x2);
  const dy = Math.max(y1 - y, 0, y - y2);
  return Math.hypot(dx, dy);
}

function selectCapturedWord(x, y, tolerance = 24) {
  const inside = captureWords.filter((word) => {
    const [x1, y1, x2, y2] = word.bbox;
    return x >= x1 && x <= x2 && y >= y1 && y <= y2;
  });
  if (inside.length === 1) return inside[0];
  if (inside.length > 1) {
    return inside.reduce((best, word) => {
      const [ax1, ay1, ax2, ay2] = best.bbox;
      const [bx1, by1, bx2, by2] = word.bbox;
      const da = Math.hypot(x - (ax1 + ax2) / 2, y - (ay1 + ay2) / 2);
      const db = Math.hypot(x - (bx1 + bx2) / 2, y - (by1 + by2) / 2);
      return db < da ? word : best;
    });
  }
  let nearest = null;
  let best = Infinity;
  captureWords.forEach((word) => {
    const dist = distanceToBox(x, y, word.bbox);
    if (dist <= tolerance && dist < best) {
      best = dist;
      nearest = word;
    }
  });
  return nearest;
}

function drawCaptureOverlay() {
  const width = stillCanvas.clientWidth;
  const height = stillCanvas.clientHeight;
  stillCanvas.width = width;
  stillCanvas.height = height;
  const ctx = stillCanvas.getContext("2d");
  ctx.clearRect(0, 0, width, height);
  if (!captureSize.width || !captureWords.length) return;
  const layout = containedImageRect(stillCanvas, captureSize.width, captureSize.height);
  const ox = layout.left - stillCanvas.getBoundingClientRect().left;
  const oy = layout.top - stillCanvas.getBoundingClientRect().top;
  captureWords.forEach((word) => {
    const [x1, y1, x2, y2] = word.bbox;
    const dx = ox + x1 * layout.scale;
    const dy = oy + y1 * layout.scale;
    const dw = (x2 - x1) * layout.scale;
    const dh = (y2 - y1) * layout.scale;
    const active = highlightedBox && word.text === highlightedBox.text && String(word.bbox) === String(highlightedBox.bbox);
    ctx.strokeStyle = active ? "#d4a017" : "rgba(180,180,180,0.7)";
    ctx.lineWidth = active ? 2.5 : 1;
    ctx.strokeRect(dx, dy, dw, dh);
  });
}

async function onStillClick(event) {
  if (!photoMode) return;
  const { x, y } = imagePixelFromEvent(event);
  const word = selectCapturedWord(x, y);
  if (!word) return;
  highlightedBox = word;
  drawCaptureOverlay();
  const res = await fetch(`/api/lookup?q=${encodeURIComponent(word.text)}`);
  const data = await res.json();
  ingestLookup(data);
}

async function refreshStatus() {
  const res = await fetch("/api/status");
  const status = await res.json();
  const busy = status.ocr_busy ? " · OCR" : "";
  fpsPill.textContent = `${(status.fps || 0).toFixed(0)} fps${busy}`;
  debugToggle.checked = !!status.debug;
  if (!photoMode) sourceSelect.value = status.word_source || "fixture";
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

function imgPoint(event, el) {
  const rect = el.getBoundingClientRect();
  return {
    x: Math.min(1, Math.max(0, (event.clientX - rect.left) / rect.width)),
    y: Math.min(1, Math.max(0, (event.clientY - rect.top) / rect.height)),
  };
}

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

captureBtn.addEventListener("click", capturePage);
uploadBtn.addEventListener("click", () => uploadInput.click());
uploadInput.addEventListener("change", () => uploadPage(uploadInput.files?.[0]));
resumeBtn.addEventListener("click", resumeLive);
clearFeedBtn.addEventListener("click", () => {
  feed = [];
  currentKey = "";
  saveFeed();
  renderFeed();
});

calibrateBtn.addEventListener("click", () => {
  if (photoMode) return;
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

stream.addEventListener("mousedown", (event) => {
  if (!calibrating || photoMode) return;
  dragStart = imgPoint(event, stream);
});

stream.addEventListener("mouseup", async (event) => {
  if (!calibrating || !dragStart || photoMode) return;
  const end = imgPoint(event, stream);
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

stillCanvas.addEventListener("click", onStillClick);
window.addEventListener("resize", () => {
  if (photoMode) drawCaptureOverlay();
});

connect();
refreshStatus();
renderFeed();
setInterval(refreshStatus, 2000);
