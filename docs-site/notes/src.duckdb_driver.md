**In one line:** opens the benchmark database files, from your computer if they're there and from Hugging Face if not.

## open_db
Opens a DuckDB file read-only. It looks in the folder named by `DECODE_JOIN_DUCKDB_DIR`, or in `../data/decode-join-duckdb`, and downloads the file if it isn't there. Each file is opened once and the connection is reused.

## schema_for
Finds the DuckDB schema for a database name, using the dataset's mapping file. Some datasets store their databases under generated names, so this lookup is needed.

## preview
Prints the first rows of a table. A handy check while working; the pipeline doesn't use it.
