**In one line:** asks the LLM to settle the uncertain joins, then to name and describe every column.

It has two steps, in this order:

1. **Judge joins.** For each uncertain join, the LLM sees both columns' statistics and sample rows, and answers accept, reject or abstain with a reason. It can't suggest joins of its own.
2. **Describe columns.** For each table, the LLM writes a name and description per column and marks each one resolved, tentative or unresolved. It sees the joins from step 1, which helps explain id columns.

**Reads** `out/profiles/`, `out/keys/` and `out/joins/`. **Writes** `out/descriptions/<dataset>/<run>/`: descriptions, the joins with their verdicts, and a log of the calls. Replies are saved in `out/llm_cache/`, so repeating a run costs nothing and gives the same answer.

**Start with these:** `main`, `adjudicate`, `describe` and `Voyager.complete`.

The long capitalised texts at the top of the file, such as `ADJUDICATE_GROUP` and `DESCRIBE`, are the exact prompts.

## pack
Groups items into batches up to a size limit, keeping their order. Weights 3, 4 and 5 with a limit of 8 give [3, 4] and [5]. With a limit of 0, each item goes alone, which is the default.

## clip
Shortens long text and adds `…`, to keep prompts small.

## rows_of
The sample rows to show the LLM: up to 3, with long values shortened.

## column_evidence
The facts about one column that go into a prompt: both types, share of nulls, distinct count, common and sample values, and number or date ranges. With `use_values=False` it leaves the values out, which is used for the names-only experiment.

## adjudication_payload
Builds the prompt data for **one** uncertain join. Only used with `--adjudication single`.

## judge
Asks the LLM about one join and reads the verdict. An unreadable answer counts as abstain.

## group_payload
Builds the prompt data for **all uncertain targets of one source column** together: the source once, then each candidate target, plus any targets already accepted. Seeing the rivals side by side helps the LLM choose between them.

## group_schema
Describes the exact JSON the LLM must return: one decision and one reason for every candidate, with none left out.

## judge_group
Asks the LLM about one source column and all its candidate targets in a single call.

## read_group
Reads the verdicts from a reply. Missing or invalid ones become abstain, so a bad reply can never add a join.

## judge_batch
Judges several source columns in one call, when batching is on. If the reply leaves a source out, that one is asked again by itself. With a single source it just calls `judge_group`.

## widen_band
Optional, off by default. Also sends the LLM some joins that were rejected just below the cutoff (50 to 60), if the source has many nulls or the pair only passed thanks to the containment correction.

## adjudicate
Runs step 1 for a database. It collects the uncertain joins, groups them by source column, asks the LLM in parallel, and writes each verdict on its record as `llm_accept`, `llm_reject` or `llm_abstain`. Then it builds the final graph, `graphs.llm`: the joins accepted by statistics plus the ones the LLM accepted.

Rejected and abstained joins stay in the file with their reasons, but are not in the graph.

## lookup_pairs
If a join leads to a small table (100 rows or fewer) with a readable column, returns a few code-and-label pairs, such as `24 → Minnesota`. This helps the LLM explain what a code means.

## column_joins
Lists the joins of every column, in both directions: what it references and what references it, and whether statistics or the LLM accepted it.

## description_payload
Builds the prompt data to describe one table: every column's facts, its joins, whether it is the primary key, sample rows and the other table names.

## description_schema
The exact JSON the LLM must return for a table. It lists the real column names as required, so no column can be skipped or invented.

## describe_table
Asks the LLM to describe one table and reads the answer.

## read_description
Cleans up the reply. Missing columns, unknown statuses and empty descriptions all become `unresolved` with no text, so nothing half-finished gets through.

## describe_batch
Describes several small tables in one call, when batching is on. Any table missing from the reply is asked again by itself.

## describe
Runs step 2 for a database, several tables in parallel.

## Voyager.__init__
Sets up the LLM client: settings, log file and cache folder. The API key is only looked up when a real call is needed.

## Voyager.complete
One question to the LLM, with a cache in front:

1. Build the request and turn it into a fingerprint.
2. If that fingerprint is in `out/llm_cache/`, use the saved reply. Any change to the prompt, data or model gives a new fingerprint, so old answers are never reused by mistake.
3. Otherwise call the model. If the reply is empty, which happens when the model spends all its output on thinking, ask once more with thinking turned off.
4. Save the reply, add a line to the log and return the parsed answer.

## Voyager._post
Sends the request over the network. For temporary errors such as "too busy", it waits and tries again up to 4 times. Other errors stop the run with the message from the server.

## main
For each database: load the earlier results, judge the uncertain joins, save them, then describe the tables. `--no-describe` stops after the joins.
