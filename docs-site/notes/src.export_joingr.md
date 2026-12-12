**In one line:** gives weak descriptions one more try using their joins, then writes the graph JoinGR reads.

**Refining.** A column that was unclear on its own is often clear once you know what it joins to. For each table that has a join and an unfinished description, the LLM sees the descriptions on the other side of its joins and may rewrite the tentative and unresolved columns. This happens once, resolved columns are never touched, and joins can't change.

**Exporting.** Every column becomes a node. Columns connect to the keys of their own table, and the accepted joins connect tables.

**Reads** `out/descriptions/`. **Writes** `out/joingr/<dataset>/<run>/`: the graph, the refined descriptions and a log of what changed.

**Start with these:** `refine` and `export_db`. The graph itself is built by `build` in [poc/export.py](../poc/export.md).

## refine_schema
The exact JSON the LLM must return: a name, description and status for each column it was asked to revise.

## neighbours
For each joined column, collects the description of the column on the other end and what that table is for.

## neighbours.end
Describes one end of a join.

## refine_payload
Builds the prompt data for one table: all its descriptions, what its joins lead to, and the list of columns to revise (everything not yet resolved).

## refine_table
Asks the LLM to revise one table.

## refine_batch
Revises several tables in one call, when batching is on. Tables missing from the reply are asked again by themselves.

## refine
Runs the refinement for a database. It works on a copy, so Stage 3's file stays as it was. If a reply is missing or has no description, the old text is kept. A column can also move to `unresolved`, which clears its text. It returns the new descriptions, a log of changes and how many tables were sent.

## edge_purpose
Writes the sentence that describes a join, such as "orders.customer_id (…) references customers.id (…); many-to-one join." It is built from the descriptions, without the LLM. JoinGR uses this text when searching.

## edge_purpose.say
Describes one side of the join, using the readable name if there is one and the original name if not.

## export_db
Puts one database's profile, keys, joins and descriptions together, builds the graph and adds the sentence for each join. Options leave out the joins or the descriptions, for the ablation experiments.

## main
For each database: load the Stage 3 results, refine them unless `--no-refine` is set, then export the graph.
