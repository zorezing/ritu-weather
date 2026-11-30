"use strict";

const CATS = ["Good", "Satisfactory", "Moderate", "Poor", "Very Poor", "Severe"];
const CAT_VAR = {
  "Good": "--aqi-good", "Satisfactory": "--aqi-satisfactory", "Moderate": "--aqi-moderate",
  "Poor": "--aqi-poor", "Very Poor": "--aqi-verypoor", "Severe": "--aqi-severe",
};
const CAT_TEXT = { "Severe": "#ffffff" }; // every other category reads best with dark text

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

let D = null;
const state = { date: null, area: "delhi_safdarjung", revealed: false };

function addDays(iso, n) {
  const d = new Date(iso + "T00:00:00Z");
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}
function fmtDate(iso, opts) {
  return new Date(iso + "T00:00:00Z").toLocaleDateString("en-IN", Object.assign({ timeZone: "UTC" }, opts));
}
const longDate = (iso) => fmtDate(iso, { weekday: "short", day: "numeric", month: "short", year: "numeric" });
const shortDate = (iso) => fmtDate(iso, { day: "numeric", month: "short" });
function allDates() {
  const out = [];
  for (let d = D.date_min; d <= D.date_max; d = addDays(d, 1)) out.push(d);
  return out;
}
function clampDate(iso) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(iso || "")) return D.date_default;
  return iso < D.date_min ? D.date_min : iso > D.date_max ? D.date_max : iso;
}
function catStyle(cat) {
  if (!CAT_VAR[cat]) return "";
  return `--cat: var(${CAT_VAR[cat]}); --on-cat: ${CAT_TEXT[cat] || "#111111"};`;
}
const label = (id) => (D.points.find((p) => p.id === id) || { label: id }).label;
const rec = (date, id) => (D.days[date] || {})[id] || null;

/* ---------- date + reveal ---------- */
function setDate(iso) {
  state.date = clampDate(iso);
  state.revealed = false;
  $("date").value = state.date;
  $("prev").disabled = state.date === D.date_min;
  $("next").disabled = state.date === D.date_max;
  try { history.replaceState(null, "", "#" + state.date + "/" + state.area); } catch (e) { /* ignore */ }
  render();
}

/* ---------- alert banner ---------- */
function renderBanner() {
  const hits = D.alerts.filter((a) => a.date === state.date);
  const b = $("banner");
  if (!hits.length) { b.hidden = true; b.innerHTML = ""; return; }
  const names = hits.map((a) => `${esc(label(a.point))} (AQI ${a.forecast_aqi})`).join(", ");
  b.innerHTML = `<span class="icon" aria-hidden="true">&#9888;</span>Air quality alert for ${esc(longDate(state.date))}: ` +
    `Very Poor or worse forecast in ${names}.` +
    `<span class="advice">Limit time outdoors. Children, older people and anyone with heart or lung conditions should avoid outdoor exertion.</span>`;
  b.hidden = false;
}

/* ---------- area cards ---------- */
function verdict(r) {
  const diff = Math.abs(CATS.indexOf(r.forecast_category) - CATS.indexOf(r.actual_category));
  return diff === 0 ? "Category correct" : diff === 1 ? "Off by one category" : `Off by ${diff} categories`;
}
function renderCards() {
  const html = D.points.map((p) => {
    const r = rec(state.date, p.id);
    if (!r) {
      return `<article class="card nodata"><h3>${esc(p.label)}</h3><p class="station">${esc(p.station)}</p>` +
        `<div class="lbl">Forecast AQI</div><div class="big">No data</div>` +
        `<div class="actual">The station recorded fewer than 18 hours on this day or the day before, so there is no forecast to score.</div></article>`;
    }
    const alert = r.forecast_aqi > D.alert_threshold;
    const actual = state.revealed
      ? `Actual: <strong>${r.actual_aqi}</strong> <span class="chip" style="${catStyle(r.actual_category)}">${esc(r.actual_category)}</span><span class="verdict">${verdict(r)}</span>`
      : `<span class="hidden">Actual hidden. Press "Reveal actual AQI"</span>`;
    return `<article class="card${alert ? " alert" : ""}" style="${catStyle(r.forecast_category)}">` +
      `<h3>${esc(p.label)}</h3><p class="station">${esc(p.station)}</p>` +
      `<div class="lbl">Forecast AQI</div><div class="big">${r.forecast_aqi}${alert ? ' <span aria-label="alert" title="Alert: above 300">&#9888;</span>' : ""}</div>` +
      `<span class="chip">${esc(r.forecast_category)}</span>` +
      `<div class="actual" aria-live="polite">${actual}</div></article>`;
  }).join("");
  $("cards").innerHTML = html;
  const rv = $("reveal");
  rv.setAttribute("aria-pressed", String(state.revealed));
  rv.textContent = state.revealed ? "Hide actual AQI" : "Reveal actual AQI";
}

/* ---------- chart ---------- */
const SVGNS = "http://www.w3.org/2000/svg";
function el(name, attrs, parent) {
  const n = document.createElementNS(SVGNS, name);
  for (const k in attrs) n.setAttribute(k, attrs[k]);
  if (parent) parent.appendChild(n);
  return n;
}
function seriesDefs() {
  return [
    { key: "forecast_aqi", name: "Forecast", color: "var(--series-forecast)", width: 2, dash: null },
    { key: "actual_aqi", name: "Actual (CPCB)", color: "var(--series-actual)", width: 2, dash: null },
    { key: "persistence_aqi", name: "Tomorrow = today", color: "var(--series-persist)", width: 1.5, dash: "5 4" },
  ];
}
function visible(s, d) {
  // Actuals after the selected date stay hidden until revealed, so the chart doesn't give the answer away.
  return s.key !== "actual_aqi" || state.revealed || d < state.date;
}
function renderLegend() {
  $("legend").innerHTML = seriesDefs().map((s) =>
    `<span><svg width="22" height="10" aria-hidden="true"><line x1="1" y1="5" x2="21" y2="5" stroke="${s.color}" stroke-width="${s.width + 0.5}" stroke-linecap="round"${s.dash ? ` stroke-dasharray="${s.dash}"` : ""}/></svg>${esc(s.name)}</span>`).join("");
}
function renderChart() {
  const host = $("chart");
  host.innerHTML = "";
  const dates = allDates();
  const S = seriesDefs();
  // draw at the real container width so text stays 11px on phones
  const W = Math.max(300, Math.min(1000, Math.round(host.clientWidth || 680)));
  const narrow = W < 520;
  const H = narrow ? 240 : 280, m = { l: 36, r: narrow ? 100 : 124, t: 12, b: 28 };
  const tickEvery = narrow ? 7 : 5;
  const iw = W - m.l - m.r, ih = H - m.t - m.b;
  let vmax = D.alert_threshold + 50;
  dates.forEach((d) => { const r = rec(d, state.area); if (r) S.forEach((s) => { if (r[s.key] != null) vmax = Math.max(vmax, r[s.key]); }); });
  vmax = Math.ceil(vmax / 100) * 100;
  const x = (i) => m.l + (dates.length === 1 ? 0 : (i * iw) / (dates.length - 1));
  const y = (v) => m.t + ih - (v / vmax) * ih;

  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": `Forecast, actual and persistence AQI for ${label(state.area)}, 2 to 31 December 2024` }, host);
  for (let v = 0; v <= vmax; v += 100) {
    el("line", { x1: m.l, x2: m.l + iw, y1: y(v), y2: y(v), stroke: "var(--grid)", "stroke-width": 1 }, svg);
    el("text", { x: m.l - 6, y: y(v) + 4, "text-anchor": "end" }, svg).textContent = v;
  }
  el("line", { x1: m.l, x2: m.l + iw, y1: y(D.alert_threshold), y2: y(D.alert_threshold), stroke: "var(--text-2)", "stroke-width": 1, "stroke-dasharray": "2 3" }, svg);
  el("text", { x: m.l + 4, y: y(D.alert_threshold) - 4 }, svg).textContent = "Alert threshold 300";
  dates.forEach((d, i) => {
    if (i % tickEvery === 0 || (i === dates.length - 1 && i % tickEvery > 2)) el("text", { x: x(i), y: H - 8, "text-anchor": "middle" }, svg).textContent = shortDate(d);
  });
  const si = dates.indexOf(state.date);
  el("line", { x1: x(si), x2: x(si), y1: m.t, y2: m.t + ih, stroke: "var(--text-2)", "stroke-width": 1, opacity: 0.55 }, svg);

  const ends = [];
  S.forEach((s) => {
    let path = "", pen = false, last = null;
    dates.forEach((d, i) => {
      const r = rec(d, state.area);
      const v = r && visible(s, d) ? r[s.key] : null;
      if (v == null) { pen = false; return; }
      path += (pen ? "L" : "M") + x(i).toFixed(1) + "," + y(v).toFixed(1);
      pen = true; last = { i, v };
    });
    if (path) {
      const a = { d: path, fill: "none", stroke: s.color, "stroke-width": s.width, "stroke-linejoin": "round", "stroke-linecap": "round" };
      if (s.dash) a["stroke-dasharray"] = s.dash;
      el("path", a, svg);
    }
    // direct-label only lines that reach the right edge; the legend names the rest
    if (last && last.i === dates.length - 1) ends.push({ s, y: y(last.v), x: x(last.i) });
    const r = rec(state.date, state.area);
    if (r && r[s.key] != null && visible(s, state.date) && s.key !== "persistence_aqi") {
      el("circle", { cx: x(si), cy: y(r[s.key]), r: 4.5, fill: s.color, stroke: "var(--surface)", "stroke-width": 2 }, svg);
    }
  });
  // direct labels at line ends, nudged apart so they never overlap
  ends.sort((a, b) => a.y - b.y);
  for (let k = 1; k < ends.length; k++) if (ends[k].y - ends[k - 1].y < 13) ends[k].y = ends[k - 1].y + 13;
  ends.forEach((e) => { el("text", { x: m.l + iw + 8, y: e.y + 4, class: "dlabel" }, svg).textContent = e.s.name; });

  // hover: crosshair + tooltip; click/tap a day to select it
  const cross = el("line", { y1: m.t, y2: m.t + ih, stroke: "var(--text-2)", "stroke-width": 1, visibility: "hidden" }, svg);
  const hit = el("rect", { x: m.l - 6, y: m.t, width: iw + 12, height: ih, fill: "transparent", style: "cursor:crosshair" }, svg);
  const tip = document.createElement("div");
  tip.className = "tip"; tip.hidden = true; host.appendChild(tip);
  const idxAt = (evt) => {
    const pt = svg.createSVGPoint(); pt.x = evt.clientX; pt.y = evt.clientY;
    const p = pt.matrixTransform(svg.getScreenCTM().inverse());
    return Math.max(0, Math.min(dates.length - 1, Math.round(((p.x - m.l) / iw) * (dates.length - 1))));
  };
  const show = (evt) => {
    const i = idxAt(evt), d = dates[i], r = rec(d, state.area);
    cross.setAttribute("x1", x(i)); cross.setAttribute("x2", x(i)); cross.setAttribute("visibility", "visible");
    const rows = S.map((s) => {
      const v = r && visible(s, d) ? r[s.key] : null;
      const txt = v == null ? (r && !visible(s, d) ? "hidden" : "no data") : v;
      return `<div><i style="background:${s.color}"></i>${esc(s.name)}: <strong>${txt}</strong></div>`;
    }).join("");
    tip.innerHTML = `<b>${esc(longDate(d))}</b>${rows}`;
    tip.hidden = false;
    const box = host.getBoundingClientRect();
    const px = ((x(i) / W) * box.width);
    tip.style.left = Math.min(Math.max(px - tip.offsetWidth / 2, 0), box.width - tip.offsetWidth) + "px";
    tip.style.top = "0px";
  };
  hit.addEventListener("pointermove", show);
  hit.addEventListener("pointerdown", show);
  hit.addEventListener("pointerleave", () => { tip.hidden = true; cross.setAttribute("visibility", "hidden"); });
  hit.addEventListener("click", (evt) => setDate(dates[idxAt(evt)]));

  const n = dates.filter((d) => rec(d, state.area)).length;
  $("chart-note").textContent = `${label(state.area)}: ${n} of ${dates.length} days have a scored forecast.` +
    (state.revealed ? "" : " Actual values after the selected day stay hidden until you reveal them.") +
    " Tap or click the chart to pick a day.";

  // table view (relief for colour contrast; also the accessible view)
  const rowsT = dates.map((d) => {
    const r = rec(d, state.area);
    const cell = (k) => (r && visible({ key: k }, d) && r[k] != null ? r[k] : (r ? "hidden" : "–"));
    return `<tr${d === state.date ? ' style="font-weight:700"' : ""}><td>${esc(shortDate(d))}</td><td>${cell("forecast_aqi")}</td><td>${cell("actual_aqi")}</td><td>${cell("persistence_aqi")}</td></tr>`;
  }).join("");
  $("chart-table").innerHTML = `<thead><tr><th>Date</th><th>Forecast</th><th>Actual</th><th>Tomorrow = today</th></tr></thead><tbody>${rowsT}</tbody>`;
}

/* ---------- scorecard ---------- */
function renderScore() {
  const pct = (v) => Math.round(v * 100) + "%";
  const body = D.scorecard.map((r) => {
    const mBetter = r.mae_model < r.mae_persistence, cBetter = r.cat_acc_model > r.cat_acc_persistence;
    return `<tr><td>${esc(label(r.point))}</td><td>${r.n_days}</td>` +
      `<td class="${mBetter ? "better" : ""}">${r.mae_model.toFixed(1)}</td><td class="${!mBetter ? "better" : ""}">${r.mae_persistence.toFixed(1)}</td>` +
      `<td class="${cBetter ? "better" : ""}">${pct(r.cat_acc_model)}</td><td class="${r.cat_acc_persistence > r.cat_acc_model ? "better" : ""}">${pct(r.cat_acc_persistence)}</td>` +
      `<td>${r.alert_tp} / ${r.alert_fp} / ${r.alert_fn}</td></tr>`;
  }).join("");
  const wins = D.scorecard.filter((r) => r.mae_model < r.mae_persistence).length;
  const gaps = D.scorecard.filter((r) => r.mae_model < r.mae_persistence).map((r) => r.mae_persistence - r.mae_model);
  const range = gaps.length ? `${Math.min(...gaps).toFixed(1)}–${Math.max(...gaps).toFixed(1)} µg/m³` : "none";
  $("score").innerHTML =
    `<thead><tr><th>Area</th><th>Days</th><th>MAE model</th><th>MAE tomorrow&nbsp;=&nbsp;today</th>` +
    `<th>Category right: model</th><th>Category right: tomorrow&nbsp;=&nbsp;today</th><th>Alerts correct / false / missed</th></tr></thead>` +
    `<tbody>${body}</tbody>`;
  $("score-note").textContent = `Bold = the better of model vs "tomorrow = today". The model has the lower error in ${wins} of ${D.scorecard.length} areas, by small margins (${range}).`;
}

function render() {
  renderBanner();
  renderCards();
  renderChart();
}

async function init() {
  try {
    const res = await fetch("data/forecast.json", { cache: "no-cache" });
    if (!res.ok) throw new Error("HTTP " + res.status);
    D = await res.json();
  } catch (e) {
    $("cards").innerHTML = `<p class="note">Could not load forecast data (${esc(e.message)}).</p>`;
    return;
  }
  const sel = $("area");
  sel.innerHTML = D.points.map((p) => `<option value="${esc(p.id)}">${esc(p.label)}</option>`).join("");
  const [hDate, hArea] = decodeURIComponent(location.hash.slice(1)).split("/");
  if (D.points.some((p) => p.id === hArea)) state.area = hArea;
  sel.value = state.area;
  sel.addEventListener("change", () => {
    state.area = sel.value;
    try { history.replaceState(null, "", "#" + state.date + "/" + state.area); } catch (e) { /* ignore */ }
    renderChart();
  });
  $("date").min = D.date_min; $("date").max = D.date_max;
  $("date").addEventListener("change", (e) => setDate(e.target.value));
  $("prev").addEventListener("click", () => setDate(addDays(state.date, -1)));
  $("next").addEventListener("click", () => setDate(addDays(state.date, 1)));
  $("reveal").addEventListener("click", () => { state.revealed = !state.revealed; renderCards(); renderChart(); });
  renderLegend();
  renderScore();
  setDate(hDate || D.date_default);
  let lastW = $("chart").clientWidth, t = null;
  window.addEventListener("resize", () => {
    clearTimeout(t);
    t = setTimeout(() => { const w = $("chart").clientWidth; if (w !== lastW) { lastW = w; renderChart(); } }, 150);
  });
}
init();
