if (d) {
  const box = document.createElement("section");
  box.innerHTML = "<h2>Query X-ray</h2><p></p><div></div>";
  $("why").closest("section").after(box);
  const note = box.querySelector("p"), area = box.querySelector("div");
  if (d.used?.length) note.textContent = `Meanings used: ${d.used.join("; ")}`;

  api("/api/xray", JSON.stringify({ sql: d.sql })).then(({ steps }) => {
    steps.forEach((step, i) => {
      const row = document.createElement("div");
      row.className = "step";
      row.style.animationDelay = `${i * 0.5}s`;
      const label = document.createElement("span");
      label.textContent = `${step.name}: ${step.count} rows`;
      const bar = document.createElement("i");
      bar.style.width = `${100 * step.count / (steps[0].count || 1)}%`;
      row.append(label, bar);
      area.append(row);
    });
  }).catch(e => area.textContent = e.message);
}