/* Hand-written accessible SVG charts (D6): sparkline, line, bar, donut.
   Token colours, keyboard-focusable points, role=img + description,
   and a "View as table" fallback. No third-party library, no CDN. */
const h = window.UI.h;
const t = (k, v) => window.t(k, v);
const SVGNS = "http://www.w3.org/2000/svg";

function svgEl(tag, attrs = {}) {
  const el = document.createElementNS(SVGNS, tag);
  Object.keys(attrs).forEach((k) => el.setAttribute(k, attrs[k]));
  return el;
}

function withTable(container, chartEl, rows, captionKey) {
  const wrap = h("div", null);
  const toggle = h("button", { type: "button", class: "btn btn-ghost btn-sm", text: t("charts.view_as_table") });
  const tableWrap = h("div", { class: "tblwrap", hidden: "" });
  const table = h("table", { class: "tbl" });
  const thead = h("tr", null, h("th", { text: t("charts.day") }), h("th", { text: t(captionKey || "charts.amount") }));
  const tbody = h("tbody", null);
  (rows || []).forEach((r) => {
    tbody.appendChild(h("tr", null, h("td", { text: String(r[0]) }), h("td", { text: String(r[1]) })));
  });
  table.append(h("thead", null, thead), tbody);
  tableWrap.appendChild(table);
  toggle.addEventListener("click", () => {
    const hidden = tableWrap.hasAttribute("hidden");
    if (hidden) { tableWrap.removeAttribute("hidden"); chartEl.hidden = true; toggle.textContent = t("charts.view_as_chart"); }
    else { tableWrap.setAttribute("hidden", ""); chartEl.hidden = false; toggle.textContent = t("charts.view_as_table"); }
  });
  wrap.append(chartEl, toggle, tableWrap);
  container.appendChild(wrap);
  return wrap;
}

function niceMax(values) {
  const m = Math.max(1, ...values);
  const pow = Math.pow(10, Math.floor(Math.log10(m)));
  const n = m / pow;
  const nice = n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10;
  return nice * pow;
}

export function sparkline(container, values, opts = {}) {
  const w = 120, hh = 32;
  const svg = svgEl("svg", { viewBox: `0 0 ${w} ${hh}`, class: "chart sparkline", role: "img", "aria-label": opts.label || "" });
  const desc = svgEl("desc");
  desc.textContent = opts.label || "";
  svg.appendChild(desc);
  if (!values || !values.length) { container.appendChild(svg); return; }
  const max = niceMax(values);
  const pts = values.map((v, i) => `${(i / Math.max(1, values.length - 1)) * w},${hh - 2 - (v / max) * (hh - 4)}`).join(" ");
  svg.appendChild(svgEl("polyline", { points: pts, fill: "none", class: "viz-stroke-1", "stroke-width": 2 }));
  container.appendChild(svg);
}

export function lineChart(container, series, opts = {}) {
  const w = 560, hh = 180, padL = 44, padB = 22, padT = 10;
  const values = series.flatMap((s) => s.values || []);
  const max = niceMax(values.length ? values : [1]);
  const svg = svgEl("svg", { viewBox: `0 0 ${w} ${hh}`, class: "chart line-chart", role: "img", "aria-label": opts.label || "" });
  const desc = svgEl("desc");
  desc.textContent = opts.label || "";
  svg.appendChild(desc);
  [0, 0.5, 1].forEach((f) => {
    const y = padT + (1 - f) * (hh - padT - padB);
    const line = svgEl("line", { x1: padL, x2: w - 8, y1: y, y2: y, class: "chart-grid" });
    svg.appendChild(line);
    const txt = svgEl("text", { x: 4, y: y + 3, class: "chart-tick" });
    txt.textContent = String(Math.round(max * f));
    svg.appendChild(txt);
  });
  series.forEach((s, si) => {
    const vals = s.values || [];
    const pts = vals.map((v, i) => {
      const x = padL + (i / Math.max(1, vals.length - 1)) * (w - padL - 12);
      const y = padT + (1 - v / max) * (hh - padT - padB);
      return `${x},${y}`;
    }).join(" ");
    svg.appendChild(svgEl("polyline", { points: pts, fill: "none", class: "viz-stroke-" + ((si % 6) + 1), "stroke-width": 2 }));
    vals.forEach((v, i) => {
      const x = padL + (i / Math.max(1, vals.length - 1)) * (w - padL - 12);
      const y = padT + (1 - v / max) * (hh - padT - padB);
      const c = svgEl("circle", { cx: x, cy: y, r: 4, class: "viz-fill-" + ((si % 6) + 1), tabindex: 0, role: "img" });
      const title = svgEl("title");
      const label = (opts.labels && opts.labels[i]) || "";
      title.textContent = `${label}: ${v}`;
      c.appendChild(title);
      c.setAttribute("aria-label", `${label}: ${v}`);
      svg.appendChild(c);
    });
  });
  const rows = (opts.labels || []).map((label, i) => [label, String((series[0] && series[0].values[i]) ?? "")]);
  return withTable(container, svg, rows, opts.tableKey);
}

export function barChart(container, parts, opts = {}) {
  const w = 560, hh = 180, padL = 44, padB = 26, padT = 10;
  const max = niceMax(parts.map((p) => p.value));
  const svg = svgEl("svg", { viewBox: `0 0 ${w} ${hh}`, class: "chart bar-chart", role: "img", "aria-label": opts.label || "" });
  const desc = svgEl("desc"); desc.textContent = opts.label || ""; svg.appendChild(desc);
  const slot = (w - padL - 12) / Math.max(1, parts.length);
  parts.forEach((p, i) => {
    const bh = (p.value / max) * (hh - padT - padB);
    const x = padL + i * slot + 4;
    const y = padT + (hh - padT - padB) - bh;
    const rect = svgEl("rect", { x, y, width: Math.max(6, slot - 8), height: Math.max(1, bh), class: "viz-fill-" + ((i % 6) + 1), tabindex: 0, role: "img" });
    const title = svgEl("title"); title.textContent = `${p.label}: ${p.value}`; rect.appendChild(title);
    rect.setAttribute("aria-label", `${p.label}: ${p.value}`);
    svg.appendChild(rect);
    const txt = svgEl("text", { x: x + Math.max(6, slot - 8) / 2, y: hh - 8, class: "chart-tick", "text-anchor": "middle" });
    txt.textContent = String(p.label).slice(0, 10);
    svg.appendChild(txt);
  });
  return withTable(container, svg, parts.map((p) => [p.label, p.value]), opts.tableKey);
}

export function donutChart(container, parts, opts = {}) {
  const size = 160, r = 58, cx = 80, cy = 80;
  const total = parts.reduce((a, p) => a + (p.value || 0), 0);
  const svg = svgEl("svg", { viewBox: `0 0 ${size} ${size}`, class: "chart donut-chart", role: "img", "aria-label": opts.label || "" });
  const desc = svgEl("desc"); desc.textContent = opts.label || ""; svg.appendChild(desc);
  let acc = 0;
  parts.forEach((p, i) => {
    if (!total) return;
    const frac = p.value / total;
    const c = svgEl("circle", { cx, cy, r, pathLength: 100, "stroke-dasharray": `${Math.max(0.1, frac * 100 - 0.6)} ${100 - frac * 100}`, "stroke-dashoffset": -acc, class: "donut-seg viz-stroke-" + ((i % 6) + 1), tabindex: 0, role: "img" });
    const title = svgEl("title"); title.textContent = `${p.label}: ${p.value}`; c.appendChild(title);
    c.setAttribute("aria-label", `${p.label}: ${p.value}`);
    svg.appendChild(c);
    acc += frac * 100;
  });
  const legend = h("ul", { class: "chart-legend" });
  parts.forEach((p, i) => {
    legend.appendChild(h("li", null, h("span", { class: "swatch viz-fill-" + ((i % 6) + 1) }), document.createTextNode(" " + p.label + ": " + p.value)));
  });
  const wrap = h("div", { class: "donut-wrap" }, svg, legend);
  return withTable(container, wrap, parts.map((p) => [p.label, p.value]), opts.tableKey);
}
