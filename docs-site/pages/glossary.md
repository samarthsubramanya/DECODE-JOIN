# Glossary

**Abstain**
:   The LLM's answer when the evidence is too thin. The join is left out of the graph, like a rejected one, but stays in the file with its reason.

**Band (uncertain band)**
:   Joins that go to the LLM because statistics alone can't settle them: a score from 60 up to 70, or any score when only the relaxed run supports the join.

**Cardinality**
:   Whether a join is one-to-one or many-to-one. Many orders belong to one customer, so that is many-to-one.

**Containment**
:   The share of a source column's distinct values found in the target. 1.0 means all of them.

**Coverage**
:   The reverse: the share of the target's distinct values that the source uses.

**Declared type, inferred family**
:   The declared type is what the database says. The family (`int`, `float`, `date`, `boolean`, `text`) is what the values show.

**Fan-out**
:   How many targets one source column could reference. More targets lower each one's score.

**Gate**
:   A hard rule that rejects a pair before scoring. They are numbered in the code, such as G1 and G8.

**Graphs: `direct`, `stats`, `llm`**
:   `direct` has the joins accepted by statistics. `stats` adds all uncertain ones. `llm` is `direct` plus the uncertain ones the LLM accepted, and is the graph that gets exported.

**Hybrid**
:   The normal way Stage 2b runs: strict and relaxed rules together, merged by `score_hybrid`.

**Isolated table**
:   A table with rows but no join. `repair_records` looks for possible partners.

**Key-like**
:   Passes the rule for a possible key: unique real values and not too many missing. See `e_eligible`.

**Missing share (`e`)**
:   The share of rows that are null or hold a placeholder such as `N/A`.

**Obfuscated, stripped, documented**
:   The three settings. *Stripped* has no declared keys or descriptions. *Obfuscated* also hides the column names. *Documented* is the original, used for reference.

**Orphan**
:   A source value with no match in the target. If over 20% are orphans, the score is cut.

**PK, FK**
:   Primary key: the column that identifies each row. Foreign key: a column that points to another table's key.

**Resolved, tentative, unresolved**
:   How sure the LLM is about a description.

**Run**
:   The name of an output folder, set with `--run`, so different settings don't overwrite each other.

**Source, target**
:   A join goes from the source (usually the foreign key) to the target (usually the primary key).

**Spread (distribution, `dist`)**
:   How evenly a source's values cover the target's range. Low means they are bunched in one part, which suggests a chance match.

**Survival**
:   The estimated share of a parent table's rows that are still there.
