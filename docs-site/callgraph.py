"""Static call graph of the repository's Python files. Standard library only: files are parsed, never imported.

Finds direct calls, calls through imports and module aliases, self.method(), and functions handed over by name
(map(f, ...), key=f). obj.method() is linked when exactly one class visible in the file has that method.
Not found: calls through dicts, getattr or strings. `build.py` compares the result with the recorded run.
"""
import ast
import hashlib
from pathlib import Path

FOLDERS = ("src", "poc", "baselines", "evals", "data", "tests")
FUNC = (ast.FunctionDef, ast.AsyncFunctionDef)


def own_nodes(fn):
    """Every node of a function body except the bodies of functions defined inside it (lambdas are kept)."""
    stack = list(ast.iter_child_nodes(fn))
    while stack:
        n = stack.pop()
        yield n
        if not isinstance(n, (*FUNC, ast.ClassDef)):
            stack.extend(ast.iter_child_nodes(n))


def bound_names(fn):
    names = {a.arg for a in ast.walk(fn.args) if isinstance(a, ast.arg)}
    for n in own_nodes(fn):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            names.add(n.id)
    return names


class Module:
    def __init__(self, path, repo):
        self.path = path.relative_to(repo).as_posix()
        self.name = self.path.removesuffix(".py").replace("/", ".")
        self.text = path.read_text(encoding="utf-8")
        self.tree = ast.parse(self.text)
        self.doc = ast.get_docstring(self.tree) or ""
        self.functions, self.classes, self.imports = {}, {}, {}
        self._collect(self.tree, "", None)

    def _collect(self, node, prefix, parent):
        for n in ast.iter_child_nodes(node):
            if isinstance(n, FUNC):
                q = prefix + n.name
                if q in self.functions:   # a property setter or a redefinition: keep the first
                    continue
                self.functions[q] = {"node": n, "parent": parent, "cls": prefix.rstrip(".") if isinstance(node, ast.ClassDef) else None}
                self._collect(n, q + ".", q)
            elif isinstance(n, ast.ClassDef):
                self.classes[prefix + n.name] = n
                self._collect(n, prefix + n.name + ".", parent)
            elif not isinstance(n, ast.expr):   # functions under `if` / `for` / `try`
                self._collect(n, prefix, parent)


def source_hash(module, q):
    """Changes when the function's code changes, not when it moves or is re-indented."""
    seg = ast.get_source_segment(module.text, module.functions[q]["node"])
    return hashlib.sha256("".join(seg.split()).encode()).hexdigest()[:12]


def load(repo):
    mods = {}
    for folder in FOLDERS:
        for p in sorted((repo / folder).rglob("*.py")):
            m = Module(p, repo)
            mods[m.name] = m

    def find(name, here):
        folder = here.name.rpartition(".")[0]
        return next((c for c in (f"{folder}.{name}", f"src.{name}", f"evals.{name}", name) if c in mods), None)

    for m in mods.values():
        for n in ast.walk(m.tree):
            if isinstance(n, ast.Import):
                for a in n.names:
                    target = find(a.name, m)
                    if target:
                        m.imports[a.asname or a.name] = (target, None)
            elif isinstance(n, ast.ImportFrom) and n.module:
                for a in n.names:
                    whole = find(f"{n.module}.{a.name}", m)
                    target = find(n.module, m)
                    if whole:
                        m.imports[a.asname or a.name] = (whole, None)
                    elif target:
                        m.imports[a.asname or a.name] = (target, a.name)
    return mods


def edges(mods):
    """{caller id: set of callee ids}, ids are 'src.foreign_keys:gate'."""
    out = {f"{m.name}:{q}": set() for m in mods.values() for q in m.functions}

    def symbol(m, name, depth=0):
        """id of a module-level function or class (its __init__) called `name` in m, following imports."""
        if name in m.functions:
            return f"{m.name}:{name}"
        if name in m.classes:
            return f"{m.name}:{name}.__init__" if f"{name}.__init__" in m.functions else None
        target = m.imports.get(name)
        if target and target[1] and depth < 5:
            return symbol(mods[target[0]], target[1], depth + 1)
        return None

    def visible_methods(m):
        got = {}
        owners = [(m, c) for c in m.classes]
        owners += [(mods[t], a) for t, a in m.imports.values() if a and a in mods[t].classes]
        for o, c in owners:
            for q, f in o.functions.items():
                if f["cls"] == c:
                    got.setdefault(q.rpartition(".")[2], set()).add(f"{o.name}:{q}")
        return got

    for m in mods.values():
        methods = visible_methods(m)
        for q, f in m.functions.items():
            me, scopes, p = f"{m.name}:{q}", [], q
            while p:
                scopes.append(p)
                p = m.functions[p]["parent"]
            local = set().union(*(bound_names(m.functions[s]["node"]) for s in scopes))

            def resolve(n):
                if isinstance(n, ast.Name):
                    for s in scopes:
                        if f"{s}.{n.id}" in m.functions:
                            return f"{m.name}:{s}.{n.id}"
                    return None if n.id in local else symbol(m, n.id)
                if isinstance(n, ast.Attribute):
                    if isinstance(n.value, ast.Name):
                        base = n.value.id
                        if base in ("self", "cls") and f["cls"] and f"{f['cls']}.{n.attr}" in m.functions:
                            return f"{m.name}:{f['cls']}.{n.attr}"
                        if base in m.imports and m.imports[base][1] is None and base not in local:
                            return symbol(mods[m.imports[base][0]], n.attr)
                    found = methods.get(n.attr, ())
                    if len(found) == 1:
                        return next(iter(found))
                return None

            for n in own_nodes(f["node"]):
                if isinstance(n, (ast.Name, ast.Attribute)) and isinstance(n.ctx, ast.Load):
                    target = resolve(n)
                    if target and target in out:
                        out[me].add(target)
    return out
