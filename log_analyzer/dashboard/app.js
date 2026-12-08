"use strict";

/*
 * Renders the dashboard from a summary object.
 * - In a generated report, the data is embedded as window.__LOG_SUMMARY__.
 * - When served by `python3 -m log_analyzer serve`, it is fetched from /api/summary.
 *
 * All text from the log (paths, IPs) is inserted with textContent, never innerHTML,
 * because log lines are untrusted input.
 */

const SVG_NS = "http://www.w3.org/2000/svg";
const numberFormat = new Intl.NumberFormat("en-US");

/* ---------- helpers ---------- */

function el(tag, options = {}, children = []) {
  const node = document.createElement(tag);
  if (options.className) node.className = options.className;
  if (options.text !== undefined) node.textContent = options.text;
  if (options.title) node.title = options.title;
  for (const child of children) node.append(child);
  return node;
}

function formatNumber(value) {
  return value === null || value === undefined ? "—" : numberFormat.format(value);
}

function formatMs(ms) {
  if (ms === null || ms === undefined) return "—";
  if (ms >= 1000) return `${(ms / 1000).toFixed(2)} s`;
  return `${Math.round(ms)} ms`;
}

function formatPercent(fraction) {
  return `${(fraction * 100).toFixed(1)}%`;
}

function formatDate(iso) {
  if (!iso) return "—";
  // Show the log's own local time (as written in the file), not the viewer's timezone.
  return iso.replace("T", " ").slice(0, 16);
}

/**
 * Build a table.
 * columns: [{ label, value: row => any, numeric?, className?: row => string, share?: true }]
 * A "share" column draws a bar proportional to row.requests vs. the largest row.
 */
function buildTable(columns, rows, emptyMessage = "Nothing to show.") {
  if (!rows.length) return el("p", { className: "empty", text: emptyMessage });

  const maxRequests = Math.max(...rows.map((r) => r.requests || 0), 1);
  const headRow = el("tr", {}, columns.map((col) =>
    el("th", { className: col.numeric ? "num" : "", text: col.label })
  ));

  const bodyRows = rows.map((row) => el("tr", {}, columns.map((col) => {
    if (col.share) {
      const bar = el("div", { className: "share-bar" });
      bar.style.width = `${((row.requests || 0) / maxRequests) * 100}%`;
      return el("td", { className: "share" }, [bar]);
    }
    const value = col.value(row);
    const classes = [col.numeric ? "num" : "", col.label === columns[0].label ? "label" : ""];
    if (col.className) classes.push(col.className(row));
    const text = typeof value === "number" ? formatNumber(value) : String(value);
    return el("td", { className: classes.join(" ").trim(), text, title: text });
  })));

  return el("table", {}, [el("thead", {}, [headRow]), el("tbody", {}, bodyRows)]);
}

function mount(id, node) {
  document.getElementById(id).replaceChildren(node);
}

/* ---------- sections ---------- */

function renderHeader(summary) {
  const { time_range: range, totals, source } = summary;
  document.getElementById("meta").textContent =
    `${source || "access log"} · ${formatDate(range.start)} → ${formatDate(range.end)} · ` +
    `${formatNumber(totals.lines)} lines`;
  document.getElementById("footer").textContent =
    `Summary generated ${summary.generated_at.replace("T", " ").replace("+00:00", " UTC")}`;
}

function renderStats(summary) {
  const { totals, status, response_time: timing } = summary;
  const total = totals.requests || 1;

  const cards = [
    {
      label: "Total requests",
      value: formatNumber(totals.requests),
      note: `${formatNumber(totals.malformed_lines)} malformed lines skipped`,
    },
    {
      label: "Unique IPs",
      value: formatNumber(totals.unique_ips),
      note: `${formatNumber(totals.unique_endpoints)} unique endpoints`,
    },
    {
      label: "4xx client errors",
      value: formatNumber(status.errors_4xx),
      note: `${formatPercent(status.errors_4xx / total)} of requests`,
      tone: status.errors_4xx ? "warn" : "",
    },
    {
      label: "5xx server errors",
      value: formatNumber(status.errors_5xx),
      note: `${formatPercent(status.errors_5xx / total)} of requests`,
      tone: status.errors_5xx ? "bad" : "",
    },
    {
      label: "Error rate",
      value: formatPercent(status.error_rate),
      note: "4xx + 5xx",
    },
    {
      label: "p95 response time",
      value: formatMs(timing.p95_ms),
      note: `avg ${formatMs(timing.avg_ms)} · p50 ${formatMs(timing.p50_ms)}`,
    },
  ];

  const container = document.getElementById("stats");
  container.replaceChildren(...cards.map((card) =>
    el("div", { className: `stat ${card.tone || ""}`.trim() }, [
      el("div", { className: "stat-label", text: card.label }),
      el("div", { className: "stat-value", text: card.value }),
      el("div", { className: "stat-note", text: card.note }),
    ])
  ));
}

function renderTimeline(summary) {
  const { bucket, points } = summary.timeline;
  document.getElementById("timeline-title").textContent =
    bucket === "day" ? "Requests per day" : "Requests per hour";

  if (!points.length) {
    mount("timeline", el("p", { className: "empty", text: "No requests found." }));
    return;
  }

  const barWidth = 10;
  const height = 100;
  const peak = Math.max(...points.map((p) => p.requests), 1);
  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("viewBox", `0 0 ${points.length * barWidth} ${height}`);
  svg.setAttribute("preserveAspectRatio", "none");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", `${bucket === "day" ? "Daily" : "Hourly"} request counts`);

  for (const fraction of [0.5, 1]) {
    const line = document.createElementNS(SVG_NS, "line");
    const y = height - fraction * height + 0.5;
    line.setAttribute("x1", "0");
    line.setAttribute("x2", String(points.length * barWidth));
    line.setAttribute("y1", String(y));
    line.setAttribute("y2", String(y));
    line.setAttribute("class", "gridline");
    line.setAttribute("vector-effect", "non-scaling-stroke");
    svg.append(line);
  }

  points.forEach((point, index) => {
    const group = document.createElementNS(SVG_NS, "g");
    const title = document.createElementNS(SVG_NS, "title");
    title.textContent =
      `${point.label} — ${formatNumber(point.requests)} requests, ${formatNumber(point.errors)} errors`;
    group.append(title);

    const okHeight = ((point.requests - point.errors) / peak) * height;
    const errHeight = (point.errors / peak) * height;
    const x = index * barWidth + 1;

    const bars = [
      { cls: "bar-ok", y: height - okHeight, h: okHeight },
      { cls: "bar-err", y: height - okHeight - errHeight, h: errHeight },
    ];
    for (const bar of bars) {
      if (bar.h <= 0) continue;
      const rect = document.createElementNS(SVG_NS, "rect");
      rect.setAttribute("x", String(x));
      rect.setAttribute("y", String(bar.y));
      rect.setAttribute("width", String(barWidth - 2));
      rect.setAttribute("height", String(bar.h));
      rect.setAttribute("class", bar.cls);
      group.append(rect);
    }

    // Invisible full-height rect so the tooltip works on short bars too.
    const hitArea = document.createElementNS(SVG_NS, "rect");
    hitArea.setAttribute("x", String(index * barWidth));
    hitArea.setAttribute("y", "0");
    hitArea.setAttribute("width", String(barWidth));
    hitArea.setAttribute("height", String(height));
    hitArea.setAttribute("fill", "transparent");
    group.append(hitArea);

    svg.append(group);
  });

  const first = points[0].label;
  const middle = points[Math.floor(points.length / 2)].label;
  const last = points[points.length - 1].label;
  const axis = el("div", { className: "axis" }, [
    el("span", { text: first }),
    el("span", { text: `${middle} · peak ${formatNumber(peak)}` }),
    el("span", { text: last }),
  ]);

  document.getElementById("timeline").replaceChildren(svg, axis);
}

function renderTables(summary) {
  const errClass = (n) => (n > 0 ? "count-err" : "");
  const warnClass = (n) => (n > 0 ? "count-warn" : "");

  mount("top-endpoints", buildTable([
    { label: "Endpoint", value: (r) => r.endpoint },
    { label: "Requests", value: (r) => r.requests, numeric: true },
    { label: "Errors", value: (r) => r.errors, numeric: true, className: (r) => errClass(r.errors) },
    { label: "Avg", value: (r) => formatMs(r.avg_ms), numeric: true },
    { label: "", share: true },
  ], summary.top_endpoints));

  mount("top-ips", buildTable([
    { label: "IP address", value: (r) => r.ip },
    { label: "Requests", value: (r) => r.requests, numeric: true },
    { label: "4xx", value: (r) => r.errors_4xx, numeric: true, className: (r) => warnClass(r.errors_4xx) },
    { label: "5xx", value: (r) => r.errors_5xx, numeric: true, className: (r) => errClass(r.errors_5xx) },
    { label: "", share: true },
  ], summary.top_ips));

  mount("error-endpoints", buildTable([
    { label: "Endpoint", value: (r) => r.endpoint },
    { label: "4xx", value: (r) => r.errors_4xx, numeric: true, className: (r) => warnClass(r.errors_4xx) },
    { label: "5xx", value: (r) => r.errors_5xx, numeric: true, className: (r) => errClass(r.errors_5xx) },
    { label: "Requests", value: (r) => r.requests, numeric: true },
  ], summary.top_error_endpoints, "No 4xx or 5xx responses."));

  mount("slowest-endpoints", buildTable([
    { label: "Endpoint", value: (r) => r.endpoint },
    { label: "p95", value: (r) => formatMs(r.p95_ms), numeric: true },
    { label: "Avg", value: (r) => formatMs(r.avg_ms), numeric: true },
    { label: "Requests", value: (r) => r.requests, numeric: true },
  ], summary.slowest_endpoints, "No response times in this log."));

  const total = summary.totals.requests || 1;
  const statusRows = Object.entries(summary.status.codes).map(([code, count]) => ({
    code, requests: count,
  }));
  mount("status-codes", buildTable([
    { label: "Code", value: (r) => r.code,
      className: (r) => (Number(r.code) >= 500 ? "count-err" : Number(r.code) >= 400 ? "count-warn" : "") },
    { label: "Requests", value: (r) => r.requests, numeric: true },
    { label: "Share", value: (r) => formatPercent(r.requests / total), numeric: true },
    { label: "", share: true },
  ], statusRows));

  const methodRows = Object.entries(summary.methods).map(([method, count]) => ({
    method, requests: count,
  }));
  mount("methods", buildTable([
    { label: "Method", value: (r) => r.method },
    { label: "Requests", value: (r) => r.requests, numeric: true },
    { label: "Share", value: (r) => formatPercent(r.requests / total), numeric: true },
    { label: "", share: true },
  ], methodRows));
}

/* ---------- data loading ---------- */

async function loadSummary() {
  if (window.__LOG_SUMMARY__) return window.__LOG_SUMMARY__;

  const response = await fetch("/api/summary", { cache: "no-store" });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `Request failed (${response.status})`);
  return data;
}

function render(summary) {
  renderHeader(summary);
  renderStats(summary);
  renderTimeline(summary);
  renderTables(summary);
}

async function refresh() {
  const button = document.getElementById("refresh");
  const errorBox = document.getElementById("error");
  button.disabled = true;
  try {
    render(await loadSummary());
    errorBox.hidden = true;
  } catch (error) {
    errorBox.textContent = `Could not load the summary: ${error.message}`;
    errorBox.hidden = false;
  } finally {
    button.disabled = false;
  }
}

document.addEventListener("DOMContentLoaded", () => {
  const button = document.getElementById("refresh");
  // The Refresh button only makes sense when a live server is behind the page.
  if (!window.__LOG_SUMMARY__) {
    button.hidden = false;
    button.addEventListener("click", refresh);
  }
  refresh();
});
