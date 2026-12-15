/* Small helpers: dismissible alerts, auto-hide, file-name display, confirm forms,
   and a dependency-free SVG chart renderer (works offline). */
document.addEventListener("click", (e) => {
  if (e.target.classList.contains("alert-x")) e.target.parentElement.remove();
});
setTimeout(() => document.querySelectorAll(".alert-success").forEach((a) => a.remove()), 6000);

document.querySelectorAll("input[type=file]").forEach((inp) => {
  inp.addEventListener("change", () => {
    const out = document.getElementById("file-name");
    if (out) out.textContent = inp.files.length ? inp.files[0].name : "";
  });
});

const NS = "http://www.w3.org/2000/svg";
const COLORS = ["#6d3fd9", "#1b2a5c", "#16a34a", "#f59e0b", "#ef4444", "#0ea5e9"];
const el = (tag, attrs = {}, text) => {
  const n = document.createElementNS(NS, tag);
  for (const k in attrs) n.setAttribute(k, attrs[k]);
  if (text !== undefined) n.textContent = text;
  return n;
};

function legend(host, items) {
  const ul = document.createElement("ul");
  ul.className = "legend";
  items.forEach((it) => {
    const li = document.createElement("li");
    li.innerHTML = `<i style="background:${it.color}"></i>${it.label} <b>${it.value}</b>`;
    ul.appendChild(li);
  });
  host.appendChild(ul);
}

window.drawDonut = function (id, labels, values, colors) {
  const host = document.getElementById(id);
  if (!host) return;
  const total = values.reduce((a, b) => a + b, 0);
  if (!total) { host.innerHTML = '<p class="muted empty">No data yet.</p>'; return; }
  const svg = el("svg", { viewBox: "0 0 120 120", class: "donut" });
  let angle = -Math.PI / 2;
  const R = 50, r = 32, cx = 60, cy = 60;
  values.forEach((v, i) => {
    if (!v) return;
    const a2 = angle + (v / total) * Math.PI * 2;
    const large = a2 - angle > Math.PI ? 1 : 0;
    const full = v === total;
    const p = (rad, a) => [cx + rad * Math.cos(a), cy + rad * Math.sin(a)];
    const end = full ? angle + Math.PI * 2 - 0.0001 : a2;
    const [x1, y1] = p(R, angle), [x2, y2] = p(R, end), [x3, y3] = p(r, end), [x4, y4] = p(r, angle);
    const d = `M${x1} ${y1} A${R} ${R} 0 ${large} 1 ${x2} ${y2} L${x3} ${y3} A${r} ${r} 0 ${large} 0 ${x4} ${y4}Z`;
    const path = el("path", { d, fill: colors[i % colors.length] });
    path.appendChild(el("title", {}, `${labels[i]}: ${v}`));
    svg.appendChild(path);
    angle = a2;
  });
  svg.appendChild(el("text", { x: 60, y: 64, "text-anchor": "middle", class: "donut-total" }, total));
  host.appendChild(svg);
  legend(host, labels.map((l, i) => ({ label: l, value: values[i], color: colors[i % colors.length] })));
};

window.drawBars = function (id, labels, series, opts = {}) {
  const host = document.getElementById(id);
  if (!host) return;
  const all = series.flatMap((s) => s.values);
  if (!all.length || !all.some((v) => v > 0)) { host.innerHTML = '<p class="muted empty">No data yet.</p>'; return; }
  const max = opts.max || Math.max(...all, 1);
  const W = 520, H = 220, L = 34, B = 54, T = 12, plotH = H - B - T, plotW = W - L - 8;
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, class: "bars", role: "img" });
  for (let i = 0; i <= 4; i++) {
    const y = T + plotH - (plotH * i) / 4;
    svg.appendChild(el("line", { x1: L, x2: W - 8, y1: y, y2: y, class: "grid" }));
    svg.appendChild(el("text", { x: L - 6, y: y + 3, "text-anchor": "end", class: "tick" }, Math.round((max * i) / 4)));
  }
  const groupW = plotW / labels.length;
  const barW = Math.min(34, (groupW * 0.7) / series.length);
  labels.forEach((lab, i) => {
    const gx = L + i * groupW + groupW / 2 - (barW * series.length) / 2;
    series.forEach((s, j) => {
      const v = s.values[i] || 0;
      const h = (v / max) * plotH;
      const rect = el("rect", { x: gx + j * barW, y: T + plotH - h, width: barW - 3, height: h, rx: 3, fill: s.color || COLORS[j] });
      rect.appendChild(el("title", {}, `${s.name ? s.name + " – " : ""}${lab}: ${v}`));
      svg.appendChild(rect);
    });
    const short = lab.length > 12 ? lab.slice(0, 11) + "…" : lab;
    const t = el("text", { x: L + i * groupW + groupW / 2, y: H - B + 16, "text-anchor": "middle", class: "tick" }, short);
    svg.appendChild(t);
  });
  host.appendChild(svg);
  if (series.length > 1 || series[0].name) legend(host, series.map((s, j) => ({ label: s.name, value: "", color: s.color || COLORS[j] })));
};

document.querySelectorAll("[data-chart]").forEach((node) => {
  try {
    const cfg = JSON.parse(document.getElementById(node.dataset.chart).textContent);
    if (node.dataset.type === "donut") drawDonut(node.id, cfg.labels, cfg.values, cfg.colors || COLORS);
    else drawBars(node.id, cfg.labels, cfg.series, { max: cfg.max });
  } catch (err) { node.innerHTML = '<p class="muted">Chart could not be drawn.</p>'; }
});
