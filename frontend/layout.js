const main = document.querySelector("main");
const sectionOf = id => $(id)?.closest("section");

// Ask page: two columns and collapsible meanings
if ($("q")) {
  const cols = document.createElement("div");
  cols.className = "cols";
  const left = document.createElement("div"), right = document.createElement("div");
  const data = sectionOf("file"), question = sectionOf("q"), meanings = sectionOf("terms");
  cols.append(left, right);
  main.querySelector("header").after(cols);
  left.append(data);
  right.append(question);

  if (meanings) {
    const fold = document.createElement("details");
    const summary = document.createElement("summary");
    summary.textContent = "Your meanings (optional)";
    meanings.querySelector("h2").remove();
    fold.append(summary, ...meanings.childNodes);
    meanings.append(fold);
    right.append(meanings);
  }
}

// Result page: tabs
if ($("out")) {
  const xrayBox = [...main.querySelectorAll("section")]
    .find(s => s.querySelector("h2")?.textContent === "Query X-ray");
  const panels = [
    ["SQL", sectionOf("sql")],
    ["Table", sectionOf("out")],
    ["Chart", $("chartBox").hidden ? null : $("chartBox")],
    ["X-ray", xrayBox]
  ].filter(([, box]) => box);

  const tabs = document.createElement("div");
  tabs.className = "tabs";
  $("stats").after(tabs, ...panels.map(([, box]) => box), sectionOf("follow"));

  panels.forEach(([name, box], i) => {
    const button = document.createElement("button");
    button.textContent = name;
    button.onclick = () => {
      panels.forEach(([, other]) => other.classList.toggle("off", other !== box));
      [...tabs.children].forEach(t => t.classList.toggle("on", t === button));
    };
    tabs.append(button);
    if (i === 0) button.click();
  });

  $("download").classList.add("alt");
}