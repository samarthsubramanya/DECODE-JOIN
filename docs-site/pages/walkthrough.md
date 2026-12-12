# Walkthrough: one database, start to finish

We follow **StudentMathScore**, a small database from KaggleDBQA, in the obfuscated setting: the columns are only called `col_001`, `col_002` and so on. All numbers below come from a real run, and the [recorded run](trace.md) shows every function it called.

| Table | Rows | Columns |
|---|---|---|
| `FINREV_FED_17` | 14,306 | 8 |
| `FINREV_FED_KEY_17` | 51 | 3 |
| `NDECoreExcel_Math_Grade8` | 53 | 4 |

A person can guess that the first table holds school districts, the second US states, and the third maths scores. The code has to find that out from the values.

## Stage 1: look at every column

[`profile_column`](reference/src/profile_columns.md#profile_column) runs 15 times, once per column. Four of them matter here:

| Column | Declared type | Distinct values | Examples |
|---|---|---|---|
| `FINREV_FED_17.col_001` | BIGINT | 51 | 40, 29, 33 |
| `FINREV_FED_17.col_005` | BIGINT | **1** | 17 |
| `FINREV_FED_KEY_17.col_001` | BIGINT | 51 of 51 | 40, 29, 33 |
| `FINREV_FED_KEY_17.col_002` | VARCHAR | 51 of 51 | Mississippi, New Jersey |

Types get corrected too: `FINREV_FED_17.col_004` is declared as text, but its values are all whole numbers, so it is treated as `int`.

Then [`containment`](reference/src/profile_columns.md#containment) compares the columns and keeps four pairs:

| # | Source | Target | Source values found |
|---|---|---|---|
| A | `FINREV_FED_17.col_001` | `FINREV_FED_KEY_17.col_001` | 100% |
| B | `FINREV_FED_17.col_005` | `FINREV_FED_KEY_17.col_001` | 100% |
| C | `FINREV_FED_KEY_17.col_002` | `NDECoreExcel_Math_Grade8.col_002` | 100% |
| D | `NDECoreExcel_Math_Grade8.col_002` | `FINREV_FED_KEY_17.col_002` | 96% |

A and C are real. **B is a trap:** the column only ever holds 17, and 17 happens to be a valid state id. D is C seen from the other side.

## Stage 2a: find the primary keys

[`score_column`](reference/src/primary_keys.md#score_column) scores all 15 columns. With names hidden, the points are 62.5 for uniqueness, 18.75 for type and 18.75 for pattern.

| Column | Calculation | Score | Key? |
|---|---|---|---|
| `FINREV_FED_KEY_17.col_001` | (62.5 + 18.75 + 18.75 + 20 referenced) × 1.0 | 120.0 | yes |
| `NDECoreExcel_Math_Grade8.col_002` | (62.5 + 11.25 + 0 + 20 referenced) × 0.85 | 79.7 | yes |
| `FINREV_FED_17.col_002` | (62.5 + 18.75 + 0) × 0.85 | 69.1 | **no**, the cutoff is 70 |

The last one is a near miss. The column is unique and really does identify each district, but it isn't first in the table and nothing references it. The table ends up with no key, which does no harm here because no other table points to it.

## Stage 2b: score the joins

[`score_hybrid`](reference/src/foreign_keys.md#score_hybrid) runs the strict rules, then the relaxed rules, and merges the results.

| Pair | Strict run | Relaxed run | Result |
|---|---|---|---|
| A | accepted, 99.6 | accepted, 99.6 | **accepted** |
| B | rejected: fewer than 2 distinct values | accepted, 88.0 | **uncertain**, goes to the LLM |
| C | accepted, 91.8 | accepted, 91.8 | **accepted** |
| D | rejected by G8 | rejected by G8 | **rejected** |

How A gets 99.6, in [`score_candidates`](reference/src/foreign_keys.md#score_candidates):

| Evidence | Value | Points |
|---|---|---|
| Source values found in the target | 1.0 | 40 |
| Spread over the target's range | 0.98 | 19.6 |
| Source repeats its values | 1.0 | 15 |
| Target is the primary key | 1.0 | 15 |
| No nulls | 1.0 | 10 |

B scores 88, higher than you might expect, since containment is perfect. This is why a high score in the relaxed run isn't enough to be accepted.

D is rejected because its source, `col_002`, is already its own table's primary key.

## Stage 3: ask the LLM

[`judge_group`](reference/src/describe_columns.md#judge_group) sends B to the LLM with both columns' statistics and sample rows. Its answer:

> **reject** – "The source column is a constant 17 across all 14,306 rows (almost certainly a year/survey-cycle marker for the 2017 file), while the target is a 51-row state ID key whose value 17 merely coincides with that constant, so the single-value overlap is coincidental."

The final graph has A and C, which are also the two joins the benchmark's correct SQL uses.

Next, [`describe_table`](reference/src/describe_columns.md#describe_table) runs once per table. Some of the results:

| Column | Name given | Status |
|---|---|---|
| `FINREV_FED_17.col_001` | `state_fips_code` | resolved |
| `FINREV_FED_17.col_005` | `fiscal_year` | resolved |
| `FINREV_FED_17.col_006` | `federal_revenue_total` | tentative |
| `FINREV_FED_KEY_17.col_003` | *(none)* | unresolved |

Of the 15 columns, 11 are resolved, 3 tentative and 1 unresolved. "Resolved" is the LLM's own judgement, not proof that the meaning is right.

## Stage 4: refine and export

[`refine`](reference/src/export_joingr.md#refine) sends the two tables that still have unclear columns back to the LLM, this time with what their joins lead to. Here it changes nothing: the extra evidence wasn't enough, and the prompt tells it not to guess.

[`build`](reference/poc/export.md#build) then writes the graph: 15 nodes, one per column, and 14 connections. Two of those are the joins A and C, and the other 12 link columns to their own table's keys.

## Run it yourself

The commands are in the README under "Example: one small database". Stages 1 to 2b need no API key.

<p class="path">Data: KaggleDBQA (Lee et al.), CC BY-SA 4.0.</p>
