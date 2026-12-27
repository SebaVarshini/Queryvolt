const $ = id => document.getElementById(id);
const read = (key, fallback) => JSON.parse(localStorage.getItem(key)) ?? fallback;
const save = (key, value) => localStorage.setItem(key, JSON.stringify(value));
const session = read("session", null) || crypto.randomUUID();
save("session", session);

async function api(path, body) {
  const res = await fetch(API_URL + path, {
    method: "POST", body,
    headers: { "X-Session": session,
      ...(typeof body === "string" && { "Content-Type": "application/json" }) }
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Request failed.");
  return data;
}

function table(el, columns, rows, onSort) {
  el.textContent = "";
  const head = el.createTHead().insertRow();
  columns.forEach((c, i) => {
    const th = document.createElement("th");
    th.textContent = c;
    if (onSort) { th.textContent += " ↕"; th.onclick = () => onSort(i); }
    head.append(th);
  });
  const body = el.createTBody();
  rows.forEach(r => {
    const tr = body.insertRow();
    r.forEach(v => tr.insertCell().textContent = v ?? "");
  });
}

function chip(parent, text, action) {
  const b = document.createElement("button");
  b.className = "chip";
  b.textContent = text;
  b.onclick = action;
  parent.append(b);
  return b;
}

function highlight(el, sql) {
  el.textContent = "";
  const keywords = /^(select|from|where|group|by|order|having|limit|and|or|as|desc|asc|count|avg|sum|max|min|case|when|then|else|end)$/i;
  sql.split(/(\b\w+\b)/).forEach(part => {
    const span = document.createElement("span");
    span.textContent = part;
    if (keywords.test(part)) span.className = "kw";
    el.append(span);
  });
}
// History panel
const drawer = document.createElement("aside");
document.body.append(drawer);

function renderHistory() {
  drawer.innerHTML = `<div class="head"><h2>Query history</h2>
    <button class="icon" aria-label="Close history">✕</button></div>`;
  drawer.querySelector(".icon").onclick = () => drawer.classList.remove("open");

  const history = read("history", []);
  if (!history.length) drawer.append("No questions yet.");

  history.forEach((item, i) => {
    const row = document.createElement("div");
    row.className = "item";
    drawer.append(row);
    chip(row, item.question, () => { save("result", item); location.href = "result.html"; });
    const del = chip(row, "🗑", () => {
      save("history", history.filter((_, k) => k !== i));
      renderHistory();
    });
    del.setAttribute("aria-label", "Delete this question");
  });

  if (history.length) {
    chip(drawer, "Clear all", () => {
      if (!confirm("Delete all history?")) return;
      save("history", []);
      renderHistory();
    });
  }
}
renderHistory();
$("openHistory").onclick = () => drawer.classList.toggle("open");
// Glowing data network
const canvas = $("net"), ctx = canvas.getContext("2d"), mouse = { x: -999, y: -999 };
function resize() { canvas.width = innerWidth; canvas.height = innerHeight; }
resize();
addEventListener("resize", resize);
addEventListener("pointermove", e => { mouse.x = e.clientX; mouse.y = e.clientY; });
const dots = Array.from({ length: 60 }, () => ({
  x: Math.random() * innerWidth, y: Math.random() * innerHeight,
  dx: Math.random() - .5, dy: Math.random() - .5 }));
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
function animate() {
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  dots.forEach((a, i) => {
    a.x += a.dx; a.y += a.dy;
    if (a.x < 0 || a.x > canvas.width) a.dx *= -1;
    if (a.y < 0 || a.y > canvas.height) a.dy *= -1;
    ctx.fillStyle = "#D2BBFF";
    ctx.fillRect(a.x, a.y, 2, 2);
    [...dots.slice(i + 1), mouse].forEach(b => {
      const gap = Math.hypot(a.x - b.x, a.y - b.y);
      if (gap < 120) {
        ctx.strokeStyle = `rgba(124,58,237,${1 - gap / 120})`;
        ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
      }
    });
  });
  if (!still) requestAnimationFrame(animate);
}
animate();