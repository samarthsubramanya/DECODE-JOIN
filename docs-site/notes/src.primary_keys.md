**In one line:** gives every column a score for "is this the table's primary key?" and picks the best one scoring 70 or more.

It only reads the Stage 1 profiles, so it's fast and needs no LLM. Columns that clearly can't be keys are rejected first. The rest get points for being unique, having a key-like name, type and value pattern, and for being referenced by other columns.

**Reads** `out/profiles/`. **Writes** `out/keys/<dataset>/<run>/<db>.json`.

**The formula, in plain words**

| Evidence | Points | With names hidden |
|---|---|---|
| Values are unique | 50 | 62.5 |
| Name looks like a key | 20 | – |
| Declared type suits a key | 15 | 18.75 |
| Values look like ids or codes | 15 | 18.75 |

Then: multiply by the penalties, add bonuses (+20 if other columns reference it, +20 if it is named like the table's own id), and multiply by position (first column ×1.0, second ×0.85, third ×0.70, the rest ×0.55). Because bonuses come on top, scores can pass 100.

**Start with these:** `score_database`, `score_column` and `hard_reject`.

## tokens
Splits a name into lowercase words. `districtId` and `DISTRICT_ID` both become `district`, `id`.

## norm
Keeps only lowercase letters and digits, so names can be compared regardless of style: `District_ID` becomes `districtid`.

## singular
A simple guess at the singular: `countries` → `country`, `classes` → `class`, `customers` → `customer`. It is rule-based, so unusual words can come out wrong.

## table_forms
The spellings of a table name to compare with: as written and singular. `Customers` gives `customers` and `customer`.

## key_like_name
Does the name look like a key? True if it ends in `id`, `code`, `key`, `number` or `nbr`, or if its last word is `no` or `num`. It only looks at the ending, so a word like `paid` also matches.

## id_stem
Removes the key ending to find what the id refers to: `district_id` → `district`. If that matches another table, the column is probably a foreign key and not this table's primary key.

## dtype_score
Scores the **declared** type: whole numbers and UUID 1.0, `VARCHAR` 0.6, `TEXT` and `BLOB` 0.2, anything else 0.3. It doesn't use the type worked out from the values, so a numeric id stored as `VARCHAR` gets 0.6.

## pattern_score
Points for values that look like identifiers: 15 for UUIDs or nearly gapless whole numbers, 10 for short codes without spaces, 5 for composite values, otherwise 0. Gapless is judged by value, not by uniqueness, so a constant column also counts as gapless. Its uniqueness score then keeps it out.

## f_u
Turns uniqueness into a score. At 95% unique or more the value is kept as it is. Below that it falls quickly, reaching 0 at 50%. For example, 90% unique gives about 0.84.

## referenced
Finds columns that others seem to point at: at least 95% of another column's values exist in it. Because small numbers overlap by chance, a whole-number target needs at least 10 distinct values and a text target at least 2. Being referenced is strong evidence for a key and earns +20.

## missing_share
The share of rows with no real value. It normally just reads the number Stage 1 stored.

## hard_reject
Rules a column out before scoring, and returns the reason. It rejects:

- columns of an empty table,
- columns with more than half their values missing,
- names that suggest dates, quantities, money or descriptions, such as `created_date` or `price`, unless the name also looks like a key. This rule is skipped when names are hidden.

The reason matters later: Stage 2b checks it when deciding whether a column can be a join's target.

## score_column
Computes the score for one column, following the table above, and keeps every part of the calculation so you can see where a number came from.

Penalties: ×(1 − missing share), ×0.5 if the column is unique but its name doesn't look like a key and nothing references it, and ×0.4 if its name points at another table.

When names are hidden, the 20 name points are shared among the other three parts in proportion.

## score_database
Scores every column of every table and picks each table's key: the highest score of at least 70, with ties going to the earlier column. Two optional rules cover special cases. `R5` (on) lets an empty table use a column named like its id. `R2` (off) accepts a table's only unique column. A table can end up with no key.

## load_profile
Reads a Stage 1 profile, creating it first if it's missing. All later stages load profiles through this function.

## cap_arg
Command-line helper: reads `none` or `off` as "no limit", anything else as a number.

## add_args
Defines this stage's command-line options.

## config_from
Combines the command-line options with the defaults into one settings dictionary.

## work_list
Returns the databases to process, read from `out/filtered/` and narrowed by `--databases`. Every later stage uses it.

## main
Scores each database in the work list and writes the keys file. Use `--no-names` for obfuscated data.
