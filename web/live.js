"use strict";
// Live page: reads the SAME file as the Android app (/api/forecast.json, contract v1).

const CAT_VAR = {
  "Good": "--aqi-good", "Satisfactory": "--aqi-satisfactory", "Moderate": "--aqi-moderate",
  "Poor": "--aqi-poor", "Very Poor": "--aqi-verypoor", "Severe": "--aqi-severe",
};
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const chip = (cat) => CAT_VAR[cat]
  ? `<span class="chip" style="--cat: var(${CAT_VAR[cat]}); --on-cat: ${cat === "Severe" ? "#ffffff" : "#111111"}">${esc(cat)}</span>` : "";

function when(iso) {
  if (!iso) return "–";
  const d = new Date(iso);
  if (isNaN(d)) return esc(iso);
  return d.toLocaleString("en-IN", { timeZone: "Asia/Kolkata", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) + " IST";
}
function ago(iso) {
  const h = (Date.now() - new Date(iso).getTime()) / 36e5;
  if (!isFinite(h)) return "";
  return h < 1 ? "under an hour ago" : h < 48 ? `${Math.round(h)} h ago` : `${Math.round(h / 24)} days ago`;
}
const dayName = (ymd) => ymd ? new Date(ymd + "T00:00:00Z").toLocaleDateString("en-IN", { timeZone: "UTC", weekday: "short", day: "numeric", month: "short" }) : "–";

function render(d) {
  if (d.version !== 1) throw new Error("unsupported feed version " + d.version);
  const ok = d.points.filter((p) => p.status === "ok").length;
  $("status").innerHTML = `Forecast issued <strong>${when(d.issued)}</strong> (${ago(d.issued)}) · ${ok} of ${d.points.length} areas with data` +
    (d.forecast_for ? ` · forecast for <strong>${dayName(d.forecast_for)}</strong>` : "");
  $("truth-note").textContent = d.truth_note || "";

  const alerts = d.points.filter((p) => p.alert);
  const b = $("banner");
  if (alerts.length) {
    b.innerHTML = `<span class="icon" aria-hidden="true">&#9888;</span>Air quality alert: Very Poor or worse forecast in ` +
      alerts.map((p) => `${esc(p.name)} (AQI ${p.tomorrow_aqi})`).join(", ") + "." +
      `<span class="advice">Limit time outdoors. Children, older people and anyone with heart or lung conditions should avoid outdoor exertion.</span>`;
    b.hidden = false;
  } else { b.hidden = true; }

  $("cards").innerHTML = d.points.map((p) => {
    if (p.status !== "ok") {
      return `<article class="card nodata"><h3>${esc(p.name)}</h3><p class="station">${esc(p.station || "")}</p>` +
        `<div class="lbl">Next 24 h</div><div class="big">No data</div>` +
        `<div class="actual">No recent station data${p.data_until ? ` (last data ${when(p.data_until)})` : ""}. No forecast shown.</div></article>`;
    }
    const cat = CAT_VAR[p.tomorrow_category] ? `--cat: var(${CAT_VAR[p.tomorrow_category]});` : "";
    return `<article class="card${p.alert ? " alert" : ""}" style="${cat}">` +
      `<h3>${esc(p.name)}</h3><p class="station">${esc(p.station || "")}</p>` +
      `<div class="lbl">Next 24 h forecast${p.forecast_for ? " · " + esc(dayName(p.forecast_for)) : ""}</div>` +
      `<div class="big">${p.tomorrow_aqi}${p.alert ? ' <span aria-label="alert" title="Alert: above 300">&#9888;</span>' : ""}</div>${chip(p.tomorrow_category)}` +
      `<div class="actual">Today (measured): <strong>${p.today_aqi}</strong> ${chip(p.today_category)}` +
      `<span class="verdict">Data until ${when(p.data_until)}</span></div></article>`;
  }).join("");
}

fetch("/api/forecast.json", { cache: "no-cache" })
  .then((r) => { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
  .then(render)
  .catch((e) => {
    $("status").textContent = "Could not load the forecast (" + e.message + ").";
    $("cards").innerHTML = "";
  });
