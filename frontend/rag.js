const baseApi = api;
api = (path, body) => {
  if (path === "/api/query")
    body = JSON.stringify({ ...JSON.parse(body), definitions: read("definitions", []) });
  return baseApi(path, body);
};

if ($("q")) {
  const box = document.createElement("section");
  box.innerHTML = `<h2>Your meanings</h2>
    <input id="term" placeholder="high sugar means Glucose above 140">
    <button id="addTerm">Add</button><div id="terms" class="chips"></div>`;
  $("q").closest("section").before(box);
  const draw = () => {
    $("terms").textContent = "";
    const list = read("definitions", []);
    list.forEach((text, i) => chip($("terms"), `${text}  ✕`, () => {
      save("definitions", list.filter((_, k) => k !== i));
      draw();
    }));
  };
  $("addTerm").onclick = () => {
    const text = $("term").value.trim();
    if (!text) return;
    save("definitions", [...read("definitions", []), text]);
    $("term").value = "";
    draw();
  };
  draw();
}