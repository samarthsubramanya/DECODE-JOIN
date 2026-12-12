---
title: Overview
---
# How the code works

DECODE-JOIN takes a database with no documentation and works out which tables join, and what each column means. It then writes a graph that [JoinGR](https://anonymous.4open.science/r/JoinGR-E656) uses to find the tables a question needs.

The code is a chain of small programs. Each one reads the previous one's JSON files and writes its own, so you can run, inspect or repeat any stage by itself.

```mermaid
flowchart TD
  DB[("DuckDB file<br/>tables, types, rows")] --> P["<b>Stage 1</b><br/>profile_columns.py"]
  P -->|"out/profiles, out/overlaps"| K["<b>Stage 2a</b><br/>primary_keys.py"]
  K -->|"out/keys"| J["<b>Stage 2b</b><br/>foreign_keys.py"]
  P --> J
  J -->|"out/joins"| D["<b>Stage 3</b><br/>describe_columns.py"]
  D -->|"out/descriptions"| E["<b>Stage 4</b><br/>export_joingr.py"]
  E -->|"out/joingr"| G(["Graph for JoinGR"])
  L{{"LLM, replies cached"}} -.-> D
  L -.-> E
```

| Stage | Question it answers | Uses the LLM |
|---|---|---|
| [1. Profile](reference/src/profile_columns.md) | What is in each column, and whose values are found in whose? | no |
| [2a. Keys](reference/src/primary_keys.md) | Which column identifies a row in each table? | no |
| [2b. Joins](reference/src/foreign_keys.md) | Which columns reference which? | no |
| [3. Review and describe](reference/src/describe_columns.md) | Are the doubtful joins real, and what does each column mean? | yes |
| [4. Refine and export](reference/src/export_joingr.md) | Can joins clear up the weak descriptions? | yes |

## Where to start

- **New to the code?** Read the [walkthrough](walkthrough.md). It follows one small database through every stage with real values.
- **Wondering who calls a function?** Use the [call explorer](explorer.md), or see the [recorded run](trace.md) for what actually ran, in order.
- **Reading one file?** Its page starts with a plain explanation and names the 3–4 functions to read first.
- **Looking for a threshold?** See the [settings](settings.md).

## What the pipeline never looks at

It reads table names, column names, declared types and rows. It never reads declared keys, the benchmark's own descriptions or the correct SQL. Those are used only for grading, by the scripts in `evals/`.

## What is generated and what is written

| Part | Where it comes from |
|---|---|
| Signatures, source, settings, call links | Read from the code on every build |
| Recorded run | One real run, recorded by hand when needed |
| Explanations | Written by AI from reading the code. They can contain mistakes, so the source is always shown next to them |

If a function changes after its explanation was written, its page shows a warning. The full list is on the [documentation health](health.md) page.
