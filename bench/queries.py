"""Logical query catalog.

Every platform runs the same graph questions. The Cypher text is identical
for Bolt/OpenCypher engines. Apache AGE wraps the same Cypher in
`SELECT * FROM cypher(...)`.
"""

from __future__ import annotations

QUERIES = {
    "network_floor": "RETURN 1 AS ok",
    "point_lookup": (
        "MATCH (p:Paper {paper_id: $id}) RETURN p.paper_id AS id, p.year AS year"
    ),
    "filtered_lookup": (
        "MATCH (p:Paper {year: $year}) RETURN count(p) AS n"
    ),
    "hop1": (
        "MATCH (p:Paper {paper_id: $id})-[:CITES]->(x) RETURN count(x) AS n"
    ),
    "hop2": (
        "MATCH (p:Paper {paper_id: $id})-[:CITES]->()-[:CITES]->(x) "
        "RETURN count(x) AS n"
    ),
    "hop3": (
        "MATCH (p:Paper {paper_id: $id})-[:CITES]->()-[:CITES]->()-[:CITES]->(x) "
        "RETURN count(x) AS n"
    ),
    "agg_by_year": (
        "MATCH (p:Paper)-[:CITES]->() "
        "RETURN p.year AS year, count(*) AS cites "
        "ORDER BY year"
    ),
    "count_papers": "MATCH (p:Paper) RETURN count(p) AS n",
    "count_cites": "MATCH ()-[r:CITES]->() RETURN count(r) AS n",
    "write_touch": (
        "MATCH (p:Paper {paper_id: $id}) SET p.touched = $ts RETURN p.paper_id AS id"
    ),
}


# AGE cannot bind $params inside $$cypher$$ the same way Bolt does, so the
# adapter substitutes literals. These names are the parameters each query needs.
QUERY_PARAMS = {
    "network_floor": (),
    "point_lookup": ("id",),
    "filtered_lookup": ("year",),
    "hop1": ("id",),
    "hop2": ("id",),
    "hop3": ("id",),
    "agg_by_year": (),
    "count_papers": (),
    "count_cites": (),
    "write_touch": ("id", "ts"),
}
