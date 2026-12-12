**In one line:** keeps only the benchmark questions that need two or more tables, and lists the databases they use.

This is preparation, run once per dataset before the pipeline. Joins don't matter for single-table questions, so they are dropped. The results are already in the repository under `out/filtered/`, so you rarely need to run it.

**Writes** `databases.json`, the work list every stage reads, plus the kept questions, the rejected ones with reasons, and a summary.

The correct SQL is only used here to choose questions. The pipeline's stages never see it.

**Start with these:** `run` and `tables_in_sql`.

## connect
Opens a database from a local path, or through `open_db` if the path doesn't exist.

## load_questions
Loads questions from wherever they are: a table in the database, a file stored inside it, or a JSON, JSONL, Parquet or CSV file.

## as_records
Accepts a JSON list, or an object holding exactly one list, and returns the list.

## Schemas.__init__
Prepares the lookup from database names to schemas, handling both formats of mapping file.

## Schemas.schema
Returns the DuckDB schema for a database. Answers are remembered.

## Schemas.tables
Returns the real table names of a database, so names in the SQL can be matched regardless of upper or lower case.

## tables_in_sql
Finds the tables an SQL query reads, by parsing it. Temporary names defined in a `WITH` clause are left out, and a table joined to itself counts once. If the query doesn't parse in its stated dialect, it tries a general one.

## annotated_tables
Reads a dataset's own list of the tables a question needs, when it has one, to check our parsing against it.

## run
The main loop: load each question, find its tables, and keep it if there are at least two. Then it builds the list of databases and writes everything.

## run.reject
Records a dropped question and the reason.

## write_jsonl
Writes a list as a file with one JSON object per line.

## main
Reads the command line. A `--preset` fills in the settings for a known dataset, and any option you add overrides it.
