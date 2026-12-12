**In one line:** decides which columns join to which, accepting the clear cases and sending the doubtful ones to the LLM.

It takes the column pairs found by Stage 1 and puts each one through three steps:

1. **Gates** – simple rules that throw out pairs that can't be joins (`gate`).
2. **Score** – points out of 100, then penalties (`score_candidates`, `cap_and_fan_out`).
3. **Decision** – below 60 rejected, 60 to 70 uncertain ("band"), 70 and up accepted (`decide`).

**Strict and relaxed.** A normal run does this **twice** and merges the results in `score_hybrid`. The strict run trusts only clean evidence. The relaxed run allows for damaged data, such as missing parent rows. Only a strict accept that points at a primary key is accepted outright. Everything else that either run keeps goes to the LLM.

**Reads** `out/profiles/`, `out/keys/` and `out/overlaps/`. **Writes** `out/joins/<dataset>/<run>/<db>.json`, with every candidate, its decision and the reason.

**The score, in plain words**

| Evidence | Points | With names hidden |
|---|---|---|
| Source values found in the target | 25 | 40 |
| Values spread over the target's range | 15 | 20 |
| Similar names | 20 | – |
| Source repeats values (many-to-one) | 15 | 15 |
| Target is its table's primary key | 15 | 15 |
| Few nulls in the source | 10 | 10 |

**Start with these:** `score_hybrid`, `score_database`, `gate` and `score_candidates`.

!!! note "Good to know"
    - **G8 has no exceptions by default.** A table's primary key is never a join's source, which costs the subtype joins on FIBEN.
    - **Repair only works on text columns for now.** Letting it use whole-number columns is a TODO in `repair_records`.

    The [settings page](../../settings.md) shows the values in use.

## levenshtein
Counts the single-letter edits needed to turn one word into another. `cat` → `cart` is 1.

## name_similarity
Compares a source column's name with three spellings of the target: the column, the table plus column, and the table plus `id`. It keeps the best match: 1.0 if equal, 0.8 if one contains the other, otherwise based on edit distance.

Example: `district_id` against column `id` of table `district` scores 1.0, because `district` + `id` matches exactly.

## null_term
Points for few nulls in the source: full below 30%, half below 70%, none above that.

## fan_out_factor
The multiplier for a source with several possible targets: ×1.0 for one, ×0.85 for two, ×0.75 for three, ×0.65 for more. A column usually references one thing, so competing targets make each one less certain.

## weights
Chooses how many points each kind of evidence is worth: one set with names, one without. In "adaptive" mode the 15 primary-key points move to containment, because too few targets have a known key for that evidence to help.

## sparse_key
Are a whole-number key's values scattered widely and not numbered 1 to n? With the current settings this always answers no, because the limit it compares with is switched off.

## range_span
How wide the source's number range is compared with the target's. It is only used by gate G9, which is off by default.

## gate
Checks a pair against the hard rules and returns the first reason to reject it, or nothing if it passes:

- both columns are in the same table,
- **G8:** the source is its own table's primary key,
- **G1:** Stage 2a ruled the target out,
- **G3:** the target is named `rowguid`,
- the source is a yes/no, free-text or decimal column,
- the source has fewer than 2 distinct values (strict run only),
- the source's text averages over 64 characters,
- **G6:** less than 75% of the source's values are in the target.

G8 is the rule behind most missed joins on FIBEN, where a subtype table's primary key is also its link to the parent table.

## make_record
Builds the result entry for one pair: both columns, containment, coverage, whether the target is a primary key, and one-to-one or many-to-one. Scores and decisions are added later.

## score_candidates
Scores every pair that passed the gates, using the table above.

- If over 40% of the candidates point at something that isn't a primary key, it switches to the adaptive weights for the whole database.
- If the spread score is unknown, its points go to containment.
- ×0.7 penalty if more than 20% of the source's values are missing from the target.

Example from the [walkthrough](../../walkthrough.md): 40×1.0 + 20×0.98 + 15×1 + 15×1 + 10×1 = **99.6**.

## cap_and_fan_out
Looks at each source's targets together. It keeps the best 3, rejects the rest and applies `fan_out_factor`. Two targets scoring 80 each drop to 68, which moves both from accepted to uncertain. That is how competing targets reach the LLM.

## decide
Turns a score into a decision: below 60 rejected, 60 up to 70 uncertain, 70 and above accepted.

## cap_low_distribution
A safety check for chance matches. If the source's values are bunched in one part of the target's range (spread below 0.3), the score is limited to 69, so the pair can be at most uncertain.

## assemble
Builds the final join graph from the chosen records, best score first. It skips a pair already joined in the other direction and allows at most 3 joins per source.

## repair_records
Second chance for tables with no join at all. It takes the looser overlaps from Stage 1, picks up to 2 partner tables for each isolated table and adds them as uncertain with a fixed score of 65. The LLM always decides these.

## repair_records.usable
Can this overlap be trusted enough to ask about? Text columns yes. Whole numbers only if both sides are sparse, because small numbers overlap by chance. With the current settings no column counts as sparse, so only text overlaps pass.

**TODO:** repair shares this limit with gate G8, where it is switched off on purpose. It needs its own limit before whole-number columns can be repaired.

## repair_records.evidence
Ranks the overlaps: similar names count most, then the share of common values, then how many there are.

## survival
Estimates how much of a parent table is left when rows are missing. If several child tables each find only about half of their values in the parent, the likely cause is that half the parent is gone. It takes the middle value over at least 2 child tables.

## adapt_containment
Corrects containment for a damaged parent by dividing it by the estimate from `survival`.

Example: 48% of a child's values are found, and the parent is estimated at 50% complete. 0.48 ÷ 0.50 = 0.96, so the pair now passes the 75% gate. The estimate is never taken below 0.5 and the result never above 1. Parents that look at least 90% complete are left alone.

## score_hybrid
Runs the strict and relaxed rules on the same database and merges them:

| Strict run says | Relaxed run says | Result |
|---|---|---|
| accepted, target is a primary key | anything | **accepted** |
| accepted, target is not a primary key | anything | uncertain → LLM |
| uncertain | anything | uncertain → LLM |
| rejected | accepted or uncertain | uncertain → LLM |
| rejected | rejected | rejected |

So an uncertain record can have a high score. In the walkthrough one sits at 88, because only the relaxed run accepted it.

## score_database
Runs one set of rules from start to finish: adjust containment, apply the gates, score, limit and penalise, decide, repair isolated tables, then build the graphs. In hybrid mode it hands over to `score_hybrid`, which calls it back twice, once per rule set.

It returns two graphs: `direct` (accepted joins only) and `stats` (accepted plus uncertain, meaning what statistics alone would give).

## optional_float
Command-line helper: reads `none`, `off` or a negative number as "switched off".

## add_args
Defines this stage's command-line options. `--preset hybrid` is the default.

## config_from
Builds the settings: the defaults, then the hybrid preset, then whatever you passed on the command line.

## main
Loads the profile, keys and overlaps for each database, finds the joins and writes the file. It stops with a clear message if an earlier stage hasn't been run.
