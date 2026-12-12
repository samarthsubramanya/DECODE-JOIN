**In one line:** builds the graph file in the format JoinGR expects. Written for the prototype, and still used by Stage 4.

Ignore the description at the top of the file where it says refinement isn't included: Stage 4 now does that before calling `build`.

## node_id
Makes a short, stable id for a column from its full name, `database.table.column`. The same column always gets the same id.

## edge_id
Makes an id for a connection. The order of the two ends doesn't matter, so A–B and B–A are the same.

## available
Checks whether a graph variant can be built from the results at hand. Used by the prototype only.

## build
Creates the graph:

1. One node per column, with its name, description and type.
2. Marks keys: the table's primary key and both ends of every join.
3. Connects each other column to its table's keys.
4. Connects the two columns of every accepted join.
5. Adds lookup tables between nodes, edges and tables, which JoinGR needs.

## _edge
Adds one connection, unless it already exists.
