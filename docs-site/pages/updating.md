# Updating this site

Every push to GitHub makes Vercel rebuild the site. Most of it updates by itself. The explanations don't, because nobody has re-read the code.

| Part | After a push |
|---|---|
| Signatures, source, line numbers | automatic |
| "Calls" and "called by", diagrams, call explorer | automatic |
| Settings tables | automatic |
| New functions and files | automatic, without an explanation |
| Explanations | **by hand**. A warning appears on every function whose code changed |
| Walkthrough and recorded run | **by hand**. Re-record if the flow changes |

## When a warning appears

1. Open [documentation health](health.md) to see which functions changed.
2. Edit the text in `docs-site/notes/`. There is one file per code file, with a `## function_name` section for each function. You can do this yourself or ask an AI to.
3. Mark the explanations as checked, and commit the result:

```bash
python build.py --stamp
```

`--stamp` marks **all** explanations as checked, so go through the whole list first.

## Preview on your computer

From the `docs-site` folder, the first time:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

Then:

```bash
.venv/bin/python build.py --serve
```

Open <http://localhost:8000>. Stop and run it again to pick up changes.

## Re-record the run

This needs the benchmark data, the cached LLM replies and the pipeline's own Python environment, so it only works on a computer that has them. It never calls the LLM and doesn't touch `out/`. From the repository folder:

```bash
python docs-site/tools/record_trace.py
```

If a prompt or a setting changed, the replies won't be in the cache. Run the README example normally first, then record.
