// Call explorer: callers | function | calls. The chosen function is in the URL hash, so links can be shared.
(async () => {
  const box = document.getElementById("explorer");
  if (!box) return;
  const graph = await (await fetch(box.dataset.graph)).json();
  const START = "src.foreign_keys:score_hybrid";
  const el = (tag, props = {}, ...kids) => { const n = Object.assign(document.createElement(tag), props); n.append(...kids); return n; };
  const file = id => graph[id].m.replaceAll(".", "/") + ".py";
  const input = el("input", { type: "search", placeholder: "Search for a function, for example score_column", ariaLabel: "Search for a function" });
  const results = el("div"), trail = el("nav", { className: "trail", ariaLabel: "Functions visited" }), cols = el("div", { className: "cols" });
  box.append(input, results, trail, cols);
  let path = [];

  const open = id => { location.hash = id; };
  const item = id => el("button", { className: "item", onclick: () => open(id) },
    el("b", { textContent: graph[id].q }), el("small", { textContent: file(id) }), el("small", { textContent: graph[id].what }));
  const column = (title, ids, none) => {
    const code = ids.filter(i => !graph[i].test), tests = ids.filter(i => graph[i].test);
    const c = el("section", {}, el("h2", { textContent: `${title} (${ids.length})` }), ...code.map(item));
    if (tests.length) c.append(el("h2", { textContent: "Tests" }), ...tests.map(item));
    if (!ids.length) c.append(el("p", { className: "none", textContent: none }));
    return c;
  };
  const show = () => {
    let id = decodeURIComponent(location.hash.slice(1));
    if (!graph[id]) id = START;
    const at = path.indexOf(id);
    path = at >= 0 ? path.slice(0, at + 1) : [...path, id].slice(-8);
    input.value = ""; results.replaceChildren();
    trail.replaceChildren(...path.flatMap((p, i) => [i ? " › " : "", el("button", { textContent: graph[p].q, onclick: () => open(p) })]));
    const g = graph[id];
    cols.replaceChildren(
      column("Called by", g.callers, "Nothing in the repository calls it. It may be started from the command line."),
      el("section", { className: "now" }, el("b", { textContent: g.q }), el("small", { textContent: file(id) }),
        el("p", { textContent: g.what || "No description yet." }), el("a", { href: "../" + g.url, textContent: "Explanation and source" })),
      column("Calls", g.calls, "It calls no other function in the repository."));
  };
  input.oninput = () => {
    const q = input.value.trim().toLowerCase();
    const hits = !q ? [] : Object.keys(graph).filter(i => i.toLowerCase().includes(q))
      .sort((a, b) => !a.startsWith("src.") - !b.startsWith("src.") || graph[a].q.length - graph[b].q.length).slice(0, 8);
    results.replaceChildren(...hits.map(item));
    if (q && !hits.length) results.append(el("p", { className: "none", textContent: "No function with that name." }));
  };
  addEventListener("hashchange", show);
  show();
})();
