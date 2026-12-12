"""Record one real pipeline run as a call tree: data/trace.json, shown on the "Recorded run" page.

Run it by hand when the pipeline's flow changes; it needs the benchmark data and cached LLM replies, which
Vercel does not have. The run happens in a temporary copy of the repository, so out/ is never touched, and
VOYAGER_API_KEY is removed, so a reply missing from the cache stops the run instead of calling the model.

    <python with requirements.txt> docs-site/tools/record_trace.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DATASET, DB = "kaggledbqa_obfuscated", "StudentMathScore"
COMMON = ["--dataset", DATASET, "--databases", DB]
# the README's example, one command per stage
STAGES = [
    ("Stage 1: profile", "profile_columns", [*COMMON, "--force"]),
    ("Stage 1: overlaps", "profile_columns", [*COMMON, "--overlaps"]),
    ("Stage 2a: keys", "primary_keys", [*COMMON, "--no-names", "--run", "example"]),
    ("Stage 2b: joins", "foreign_keys", [*COMMON, "--keys-run", "example", "--run", "example"]),
    ("Stage 3: review and describe", "describe_columns",
     [*COMMON, "--joins-run", "example", "--run", "example", "--reasoning-effort", "low"]),
    ("Stage 4: refine and export", "export_joingr",
     [*COMMON, "--stage3-run", "example", "--run", "example", "--reasoning-effort", "low"]),
]


def child(module, argv):
    """Runs one stage in this process under a profiler; prints the call tree as the last line."""
    import importlib
    import threading
    root = Path.cwd()
    sys.path[:0] = [str(root / "src"), str(root)]
    tree = {"fn": "root", "n": 1, "kids": {}}
    local = threading.local()
    lock = threading.Lock()
    main_stack = [tree]

    def name_of(code):
        f = code.co_filename
        if not f.startswith(str(root)) or code.co_name.startswith("<"):
            return None
        mod = Path(f).relative_to(root).with_suffix("").as_posix().replace("/", ".")
        return f"{mod}.{code.co_qualname}".replace(".<locals>", "")

    def hook(frame, event, arg):
        if event not in ("call", "return"):
            return
        fn = name_of(frame.f_code)
        if fn is None:
            return
        # a worker thread hangs its calls under whatever the main thread was running when it started
        if not hasattr(local, "stack"):
            local.stack = main_stack if threading.current_thread() is threading.main_thread() else [main_stack[-1]]
        stack = local.stack
        if event == "call":
            with lock:
                node = stack[-1]["kids"].setdefault(fn, {"fn": fn, "n": 0, "kids": {}})
                node["n"] += 1
            stack.append(node)
        elif len(stack) > 1 and stack[-1]["fn"] == fn:
            stack.pop()

    mod = importlib.import_module(module)
    sys.argv = [f"src/{module}.py", *argv]
    threading.setprofile(hook)
    sys.setprofile(hook)
    try:
        mod.main()
    finally:
        sys.setprofile(None)
        threading.setprofile(None)

    def clean(node):
        return {"fn": node["fn"], "n": node["n"], "kids": [clean(k) for k in node["kids"].values()]}
    print("TRACE" + json.dumps(clean(tree)["kids"]))


def main():
    data = os.environ.get("DECODE_JOIN_DUCKDB_DIR") or REPO.parent / "data" / "decode-join-duckdb"
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp).resolve()
        for d in ("src", "poc"):
            shutil.copytree(REPO / d, tmp / d)
        shutil.copytree(REPO / "out" / "filtered" / DATASET, tmp / "out" / "filtered" / DATASET)
        (tmp / "out" / "llm_cache").symlink_to(REPO / "out" / "llm_cache")
        env = {k: v for k, v in os.environ.items() if k != "VOYAGER_API_KEY"}
        env["DECODE_JOIN_DUCKDB_DIR"] = str(data)
        stages = []
        for title, module, argv in STAGES:
            p = subprocess.run([sys.executable, __file__, "--child", module, *argv], cwd=tmp, env=env,
                               capture_output=True, text=True)
            if p.returncode:
                sys.exit(f"{title} failed:\n{p.stdout}\n{p.stderr}")
            *log, last = p.stdout.strip().splitlines()
            stages.append({"title": title, "command": f"python src/{module}.py {' '.join(argv)}",
                           "output": "\n".join(log), "calls": json.loads(last.removeprefix("TRACE"))})
            print(title, "ok")
    out = REPO / "docs-site" / "data" / "trace.json"
    out.write_text(json.dumps({"dataset": DATASET, "database": DB, "stages": stages}, indent=1))
    print("wrote", out.relative_to(REPO))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--child"]:
        child(sys.argv[2], sys.argv[3:])
    else:
        main()
