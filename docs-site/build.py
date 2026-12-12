"""Builds the documentation site: generated reference + hand-written pages -> build/site.

    python build.py            build (this is what Vercel runs)
    python build.py --serve    build, then serve on http://localhost:8000
    python build.py --stamp    mark every explanation in notes/ as checked against the current code

Inputs: the repository's Python files, pages/ (guides), notes/ (one explanation per function, as
`## function_name` sections) and data/trace.json (a recorded run, tools/record_trace.py).
notes/hashes.json keeps the code fingerprint each explanation was written for. When the code has
changed since, its page shows a warning and the function is listed on the "Documentation health" page.
"""
import ast
import html
import json
import re
import shutil
import subprocess
import sys
import tokenize
from collections import defaultdict
from pathlib import Path

import callgraph

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
OUT = HERE / "build" / "docs"
GITHUB = "https://github.com/samarthsubramanya/DECODE-JOIN/blob/main"
# the files the pipeline runs, in stage order; only these are expected to have explanations
PIPELINE = ["src.filter_for_multitable_datasets", "src.duckdb_driver", "src.profile_columns", "src.primary_keys",
            "src.foreign_keys", "src.describe_columns", "src.export_joingr", "poc.llm", "poc.export"]
STAGE = {"src.filter_for_multitable_datasets": "Setup", "src.duckdb_driver": "Data access",
         "src.profile_columns": "Stage 1", "src.primary_keys": "Stage 2a", "src.foreign_keys": "Stage 2b",
         "src.describe_columns": "Stage 3", "src.export_joingr": "Stage 4", "poc.llm": "Helper", "poc.export": "Helper"}
GROUPS = [("evals", "Evaluation"), ("baselines", "JoinGR adapter"), ("data", "Data import"),
          ("poc", "Prototype"), ("tests", "Tests")]


def page_of(mod):
    page = f"reference/{mod.replace('.', '/')}"
    return page + "_py" if page.endswith("/index") else page   # index.md would become the folder's own page


def anchor(q):
    return q.replace("__", "-")   # Markdown reads __init__ as bold


def is_test(fid):
    mod = fid.partition(":")[0]
    return mod.startswith("tests.") or mod.rpartition(".")[2].startswith("test_") or ".tests." in mod


def first_sentence(text):
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", " ".join(text.split("\n\n")[0].split()))
    m = re.match(r"(.+?[.:])(\s|$)", text)
    return (m.group(1) if m else text).rstrip(":").replace("`", "").replace("**", "")[:220]


def read_notes():
    """{module: (intro, {function: text})}"""
    out = {}
    for p in sorted((HERE / "notes").glob("*.md")):
        parts = re.split(r"^## `?([\w.]+)`?\s*$", p.read_text(encoding="utf-8"), flags=re.M)
        out[p.stem] = (parts[0].strip(), {k: v.strip() for k, v in zip(parts[1::2], parts[2::2])})
    return out


def signature(node):
    ret = f" -> {ast.unparse(node.returns)}" if node.returns else ""
    return f"{node.name}({ast.unparse(node.args)}){ret}"


def indent(text, by="    "):
    return "\n".join(by + line if line else line for line in text.splitlines())


def fence(text, lang="text", extra=""):
    ticks = "`" * max(4, max((len(x) for x in re.findall(r"`+", text)), default=0) + 1)
    head = "{ .text .wrap }" if lang == "text" else lang + extra
    return f"{ticks}{head}\n{text}\n{ticks}"


def link(fid, here, short=True):
    """HTML link to a function, relative to the page of module `here` (None: the site root's child pages)."""
    mod, _, q = fid.partition(":")
    up = "../" * (page_of(here).count("/") + 1) if here else "../"
    label = q if short and mod == here else f"{mod.rpartition('.')[2]}.{q}"
    href = f"#{anchor(q)}" if mod == here else f"{up}{page_of(mod)}/#{anchor(q)}"
    return f'<a class="fn" href="{href}">{html.escape(label)}</a>'


def diagram(mod, calls, functions):
    """Mermaid call diagram inside one file. Nodes link to the function on the page."""
    keep = [q for q in functions if q not in ("main", "add_args")]
    pairs = [(a, b) for a in keep for b in sorted(x.partition(":")[2] for x in calls[f"{mod}:{a}"]
                                                  if x.startswith(f"{mod}:")) if b in keep and a != b]
    used = [q for q in keep if any(q in p for p in pairs)]
    if len(pairs) < 2 or len(used) > 45:
        return ""
    ids = {q: f"n{i}" for i, q in enumerate(used)}
    lines = ["flowchart LR"] + [f'  {ids[q]}["{q}"]' for q in used] + [f"  {ids[a]} --> {ids[b]}" for a, b in pairs]
    lines += [f'  click {ids[q]} "#{anchor(q)}"' for q in used]
    return "\n".join(lines)


def module_page(m, calls, callers, notes, hashes):
    intro, texts = notes.get(m.name, ("", {}))
    title = m.path.rpartition("/")[2]
    out = [f"# {title}", "", f'<p class="path">{STAGE[m.name] + " · " if m.name in STAGE else ""}'
           f'<a href="{GITHUB}/{m.path}">{m.path}</a> · {len(m.text.splitlines())} lines</p>', ""]
    if intro:
        out += ['<p class="label">Explanation (AI-written)</p>', "", intro, ""]
    if m.doc:
        kind = "???" if intro else "???+"
        out += [f'{kind} quote "The file\'s own description, from the code"', indent(fence(m.doc)), ""]
    chart = diagram(m.name, calls, m.functions)
    if chart:
        out += ["## Call diagram", "", "Calls between functions of this file. `main` and the argument parser are left out.",
                "", f"```mermaid\n{chart}\n```", ""]
    if m.functions:
        out += ["## Functions", ""]
    for q, f in sorted(m.functions.items(), key=lambda kv: kv[1]["node"].lineno):
        node, fid = f["node"], f"{m.name}:{q}"
        out += [f"### {q.replace('_', chr(92) + '_')} {{ #{anchor(q)} }}", "", fence(signature(node), "python"), ""]
        used_by = sorted(x for x in callers[fid] if not is_test(x) or is_test(fid))
        tests = sorted(x for x in callers[fid] if is_test(x) and not is_test(fid))
        rows = [("Calls", sorted(calls[fid] - {fid})), ("Called by", [x for x in used_by if x != fid]), ("Tested by", tests)]
        rows = [f"<dt>{k}</dt><dd>{' '.join(link(x, m.name) for x in v)}</dd>" for k, v in rows if v]
        rows.append(f'<dt>Trace</dt><dd><a href="{"../" * (page_of(m.name).count("/") + 1)}explorer/#{fid}">'
                    "Open in the call explorer</a></dd>")
        out += [f'<dl class="calls">{"".join(rows)}</dl>', ""]
        if q in texts:
            if hashes.get(fid) not in (None, callgraph.source_hash(m, q)):
                out += ['!!! warning "The code changed after this explanation was written"',
                        "    Check it against the source below.", ""]
            out += [texts[q], ""]
        doc = ast.get_docstring(node)
        if doc:
            out += ['<p class="label">From the code</p>', "", fence(doc), ""]
        src = ast.get_source_segment(m.text, node, padded=True)
        out += [f'??? quote "Source, lines {node.lineno}–{node.end_lineno}"',
                indent(fence(src, "python", f' linenums="{node.lineno}"')), ""]
    return "\n".join(out)


def literal(node):
    try:
        return ast.literal_eval(node)
    except ValueError:
        return None


def settings_page(mods):
    """Every DEFAULTS entry with its inline comment, read from the code."""
    out = ["# Settings", "", "Generated from the `DEFAULTS` dictionaries in the code, with their own comments. "
           "For joins, the command line starts from `DEFAULTS` and then applies the `hybrid` preset, so the last "
           "column is what a normal run uses.", ""]
    for name in PIPELINE:
        m = mods[name]
        dicts = {t.id: n.value for n in m.tree.body if isinstance(n, ast.Assign) and isinstance(n.value, ast.Dict)
                 for t in n.targets if isinstance(t, ast.Name)}
        if "DEFAULTS" not in dicts:
            continue
        comments, last = defaultdict(list), None
        key_line = {k.lineno: k.value for k in dicts["DEFAULTS"].keys}
        for tok in tokenize.generate_tokens(iter(m.text.splitlines(True)).__next__):
            if tok.type == tokenize.COMMENT and dicts["DEFAULTS"].lineno <= tok.start[0] <= dicts["DEFAULTS"].end_lineno:
                last = key_line.get(tok.start[0], last)
                if tok.line.strip().startswith("#") and tok.start[1] < 12:   # a comment above the next key
                    following = [k for k in sorted(key_line) if k > tok.start[0]]
                    last = key_line[following[0]] if following else last
                comments[last].append(tok.string.lstrip("# "))
        hybrid = {k.value: literal(v) for k, v in zip(dicts["HYBRID"].keys, dicts["HYBRID"].values)} if "HYBRID" in dicts else None
        out += [f"## {m.path.rpartition('/')[2]}", "",
                "| Setting | Default | " + ("Normal run | " if hybrid is not None else "") + "What it does |",
                "|---|---|" + ("---|" if hybrid is not None else "") + "---|"]
        for k, v in zip(dicts["DEFAULTS"].keys, dicts["DEFAULTS"].values):
            def code(x):
                return "<code>" + html.escape(x).replace("|", "&#124;") + "</code>"
            shown = ast.unparse(v)
            run = f"**{code(repr(hybrid[k.value]))}** | " if hybrid and k.value in hybrid else f"{code(shown)} | " if hybrid is not None else ""
            text = html.escape(" ".join(comments[k.value])).replace("|", "&#124;")
            out.append(f"| `{k.value}` | {code(shown)} | {run}{text} |")
        out.append("")
    return "\n".join(out)


def trace_page(trace, summary):
    def tree(node, depth):
        mod, _, q = split_trace(node["fn"])
        times = f' <span class="n">×{node["n"]}</span>' if node["n"] > 1 else ""
        head = f'{link(f"{mod}:{q}", None)}{times} <span class="what">{html.escape(summary.get(f"{mod}:{q}", ""))}</span>'
        if not node["kids"]:
            return f"<li>{head}</li>"
        return (f'<li><details{" open" if depth < 2 else ""}><summary>{head}</summary><ul>'
                + "".join(tree(k, depth + 1) for k in node["kids"]) + "</ul></details></li>")
    out = ["# Recorded run", "", f"A real run of all stages on `{trace['database']}` (`{trace['dataset']}`), recorded with a "
           "profiler. Functions appear in the order they were first called, under the function that called them; "
           "×N is how many times. LLM replies came from the cache. The [walkthrough](walkthrough.md) explains the "
           "values in this same run.", ""]
    for s in trace["stages"]:
        out += [f"## {s['title']}", "", fence(f"{s['command']}\n\n{s['output']}"), "",
                '<ul class="trace">' + "".join(tree(k, 0) for k in s["calls"]) + "</ul>", ""]
    return "\n".join(out)


def split_trace(name):
    for i in range(name.count("."), 0, -1):
        mod = ".".join(name.split(".")[:i])
        if mod in MODS:
            return mod, ":", name[len(mod) + 1:]
    raise KeyError(name)


def traced_edges(trace):
    def walk(node, parent):
        mod, _, q = split_trace(node["fn"])
        me = f"{mod}:{q}"
        if parent:
            yield parent, me
        for k in node["kids"]:
            yield from walk(k, me)
    return {e for s in trace["stages"] for k in s["calls"] for e in walk(k, None)}


def health_page(stale, missing, orphans, unseen, n_traced):
    def items(xs, none):
        return [f"- {link(x, None)}" for x in xs] or [none]
    return "\n".join([
        "# Documentation health", "", "Rebuilt with the site on every push.", "",
        "## Explanations to re-check", "", "The function changed after its explanation was written.", "",
        *items(stale, "None: every explanation matches the current code."), "",
        "## Pipeline functions without an explanation", "", *items(missing, "None."), "",
        "## Explanations for functions that no longer exist", "", *([f"- `{x}`" for x in orphans] or ["None."]), "",
        "## Call links checked against the recorded run", "",
        f"The call links come from reading the code. The recorded run made {n_traced} distinct caller-to-function links, "
        f"and {n_traced - len(unseen)} of them are in the call links.",
        *([""] + [f"- missing: {link(a, None)} → {link(b, None)}" for a, b in unseen] if unseen else []), ""])


def main():
    global MODS
    MODS = mods = callgraph.load(REPO)
    calls = callgraph.edges(mods)
    callers = defaultdict(set)
    for a, bs in calls.items():
        for b in bs:
            callers[b].add(a)
    notes = read_notes()
    hash_path = HERE / "notes" / "hashes.json"
    noted = {f"{mod}:{q}" for mod, (_, t) in notes.items() for q in t}
    current = {f"{m.name}:{q}": callgraph.source_hash(m, q) for m in mods.values() for q in m.functions}
    if "--stamp" in sys.argv:
        hash_path.write_text(json.dumps({k: current[k] for k in sorted(noted) if k in current}, indent=1) + "\n")
        print(f"stamped {len(noted)} explanations")
        return
    hashes = json.loads(hash_path.read_text()) if hash_path.exists() else {}
    stale = sorted(k for k in noted if k in current and hashes.get(k) != current[k])
    missing = sorted(f"{m}:{q}" for m in PIPELINE for q in mods[m].functions if f"{m}:{q}" not in noted)
    orphans = sorted(k for k in noted if k not in current)

    summary = {}
    for m in mods.values():
        for q, f in m.functions.items():
            text = notes.get(m.name, ("", {}))[1].get(q) or ast.get_docstring(f["node"]) or ""
            summary[f"{m.name}:{q}"] = first_sentence(text)

    shutil.rmtree(HERE / "build", ignore_errors=True)
    shutil.copytree(HERE / "pages", OUT)

    def write(rel, text):
        p = OUT / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    for m in mods.values():
        write(f"{page_of(m.name)}.md", module_page(m, calls, callers, notes, hashes))
    trace = json.loads((HERE / "data" / "trace.json").read_text())
    seen = traced_edges(trace)
    unseen = sorted((a, b) for a, b in seen if b not in calls.get(a, ()))
    write("trace.md", trace_page(trace, summary))
    write("settings.md", settings_page(mods))
    write("health.md", health_page(stale, missing, orphans, unseen, len(seen)))
    write("assets/graph.json", json.dumps({
        fid: {"m": fid.partition(":")[0], "q": fid.partition(":")[2], "url": f"{page_of(fid.partition(':')[0])}/#{anchor(fid.partition(':')[2])}",
              "what": summary[fid], "calls": sorted(calls[fid] - {fid}), "test": is_test(fid),
              "callers": sorted(callers[fid] - {fid})} for fid in sorted(calls)}))

    rest = defaultdict(list)
    for name in mods:
        if name not in PIPELINE:
            rest[name.partition(".")[0]].append(name)
    nav = [{"Guide": ["index.md", {"Walkthrough": "walkthrough.md"}, {"Settings": "settings.md"}, {"Glossary": "glossary.md"},
                      {"Updating this site": "updating.md"}, {"Documentation health": "health.md"}]},
           {"Trace calls": [{"Call explorer": "explorer.md"}, {"Recorded run": "trace.md"}]},
           {"Pipeline code": [{f"{STAGE[n]}: {n.rpartition('.')[2]}": f"{page_of(n)}.md"} for n in PIPELINE]},
           {"Other code": [{title: [{n.partition('.')[2]: f"{page_of(n)}.md"} for n in rest[folder]]}
                           for folder, title in GROUPS if rest[folder]]}]
    cfg = HERE / "build" / "mkdocs.yml"
    cfg.write_text("INHERIT: ../mkdocs.yml\ndocs_dir: docs\nsite_dir: site\nnav: " + json.dumps(nav) + "\n")   # JSON is YAML
    print(f"{len(mods)} files, {len(calls)} functions, {len(noted)} explained, {len(stale)} stale, {len(missing)} missing, "
          f"{len(orphans)} orphaned; {len(unseen)} of {len(seen)} traced links not found statically")
    for x in [*stale, *missing, *orphans, *unseen]:
        print("  check:", x)
    command = ["serve"] if "--serve" in sys.argv else ["build", "--strict"]
    sys.exit(subprocess.run([sys.executable, "-m", "mkdocs", *command, "-f", str(cfg)]).returncode)


if __name__ == "__main__":
    main()
