**In one line:** reads every column once with SQL and writes down facts about it, so later stages never need the database again.

It runs first. For each table it counts rows, missing values and distinct values, works out what kind of data each column holds, and saves a few samples. Then it compares columns with each other: *are all the values of column A also found in column B?* That share is called **containment**, and it is the raw material for finding joins.

**Reads** the list of databases in `out/filtered/` and the DuckDB file. **Writes** `out/profiles/<dataset>/<db>.json`, or `out/overlaps/` when run with `--overlaps`.

**Start with these:** `profile_database` (the order of work), `profile_column` (facts for one column), `e_eligible` (what counts as a possible key) and `containment` (which columns could reference which).

## q
Wraps a table or column name in double quotes so odd names, such as ones with spaces, are safe inside SQL. `Free Meal Count` becomes `"Free Meal Count"`.

## declared_family
Maps the type the database declares to one of five families: `int`, `float`, `date`, `boolean` or `text`. Anything it doesn't recognise becomes `text`. This is only the first guess; `profile_column` corrects it from the values.

## columns
Lists a table's columns with their declared types, in order. The position matters later, because primary keys usually come first.

## profile_column
Collects every fact about one column:

1. **Counts:** rows, nulls, distinct values, placeholders such as `N/A` or `?`, and zeros.
2. **Examples:** the 10 most common values and 10 sampled values. The sample uses a fixed seed, so reruns give the same ones.
3. **Real type:** if the declared type is text but at least 95% of the values parse as whole numbers, the family becomes `int`. If not, it tries decimals, then dates. A decimal column holding only whole numbers also becomes `int`.
4. **Details by type:** minimum, maximum, average and quartiles for numbers, the range for dates, and lengths and patterns for every column.
5. **Zeros:** in whole-number columns that could be keys, `0` is counted as missing, because it often means "no value" there.

## profile_column.one
Shortcut: run a query and return its first row.

## profile_column.many
Shortcut: run a query and return all rows.

## role_of
Says how a column is *used*, which is finer than its type: `boolean`, `date`, `float`, `int`, `free_text`, `code` or `text`. For example, a text column averaging 30 or more characters, mostly with spaces, is `free_text`, while short values in capitals and digits are a `code`. Booleans, dates, decimals and free text are never treated as keys.

## pattern_of
Names the shape of the values: `gapless_int` (1, 2, 3… with nothing skipped), `int`, `uuid`, `composite` (parts joined by a separator, such as `AB-1023`), `code` or `other`. Stage 2a gives points for key-like shapes.

## sample_rows
Takes a few whole rows, 5 by default, with a fixed seed. The LLM sees up to 3 of them, so it can read a column next to its neighbours.

## _plain
Turns values JSON can't store, such as dates, into text.

## key_family
Could this column be a key, judging by its kind alone? True for whole numbers and text, unless the role is boolean, date, decimal or free text.

## missing_count
Number of rows that are null or hold a placeholder.

## missing_share_of
The share of rows with no real value, called `e` in the code. An empty table counts as 1.0, fully missing.

## e_eligible
The rule for "could be a key". All of these must hold:

- it is a whole-number or text column of a suitable kind,
- it has at least one real value,
- at most half of its values are missing (`missing_cap`),
- every real value appears only once.

Exact copies of a whole row don't count as repeats. Example: 100 rows, 10 nulls and 90 different ids passes. With 89 different ids it fails.

## mark_e_eligible
Runs `e_eligible` on every column of a table and stores the answer in the profile.

## key_like
Returns the stored answer of `e_eligible`, or works it out for older profiles that lack it. `containment` uses it to choose which columns can be a join's target.

## strict_key_like
The strictest reading of a key: no nulls and no repeats at all.

## mark_fallback_key
If a table has no perfect key, marks its best imperfect one, the eligible column with the fewest missing values. It is only a label and changes no decision.

## mark_copy_rows
Handles tables where the same rows were loaded twice. It counts how many of a column's repeats come from exact copies of a whole row, so `e_eligible` can ignore them. Tables with a single column are skipped, because there every repeat would look like a copied row.

## mark_near_unique
Optionally lets almost-unique columns count as keys, for example 98% distinct. It is off by default (`near_unique_min` is `None`).

## quantile_emd
Measures whether a source's values are spread across the target's whole range or bunched in one corner. The result goes from 0 to 1.

Why it matters: a rating from 1 to 5 is fully contained in an id column running from 1 to 1,000, but only by chance. All its values fall in the first bucket, so it scores 0. A real foreign key usually draws from the whole range and scores near 1. Each bucket holds an equal share of the target's sorted values. With fewer than 5 buckets it returns `None`, meaning "can't tell".

## bucket_expr
Builds the SQL that puts each ranked target value into one of N equal-sized buckets for `quantile_emd`.

## containment
Finds possible joins. For every key-like column B and every other column A of the same type family, it computes:

`containment = distinct values of A found in B ÷ distinct values of A`

1.0 means every value of A exists in B, as you'd expect from a clean foreign key. Pairs below 0.5 are dropped. Two quick checks skip pairs that can't reach 0.5 or whose number ranges don't overlap, which saves most of the queries.

Each surviving pair also gets **coverage** (how much of B is used) and the **spread score** from `quantile_emd`. Whole numbers are compared as numbers, so `007` equals `7`.

## containment.values
Builds the SQL for a column's distinct real values, without nulls, placeholders or, in whole-number columns, zeros.

## partial_overlaps
A looser search, used for tables that end up with no join. It finds column pairs in different tables that share at least 10 values and at least 5% of the smaller column, without needing either side to be a key. This helps when tables were cut to a row limit and the real parent rows are gone. It runs only with `--overlaps`.

## partial_overlaps.values
Loads a column's distinct real values into memory as a set. Unlike the function of the same name in `containment`, it returns values and not SQL.

## profile_database
Runs the whole stage for one database: profile each table's columns, mark copied rows and possible keys, then compute containment across all tables. The order matters, because `containment` needs the key marks.

## main
Reads the command line, then goes through the databases in the work list. Databases that already have a profile are skipped unless you pass `--force`.
