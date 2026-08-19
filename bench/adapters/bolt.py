from __future__ import annotations

import time
from typing import Any

from neo4j import GraphDatabase
from neo4j.exceptions import Neo4jError

from bench.adapters.base import GraphAdapter
from bench.adapters.util import batched, footprint_for, ingest_result
from bench.dataset import GraphData
from bench.queries import QUERIES
from bench.settings import BATCH_SIZE
from bench.stats import Footprint, IngestResult

STORE_PATH = {
    "neo4j": "/data",
    "memgraph": "/var/lib/memgraph",
}


class BoltAdapter(GraphAdapter):
    """CognoDB, Neo4j Community, and Memgraph all speak Bolt + Cypher."""

    def __init__(
        self,
        key: str,
        uri: str,
        user: str,
        password: str,
        dialect: str,
        container_name: str | None,
    ) -> None:
        self.key = key
        self.uri = uri
        self.user = user
        self.password = password
        self.dialect = dialect
        self.container_name = container_name
        self._driver = None

    def connect(self) -> None:
        self._driver = GraphDatabase.driver(
            self.uri,
            auth=(self.user, self.password),
            max_connection_pool_size=50,
            connection_timeout=30,
        )
        self._driver.verify_connectivity()

    def spawn(self) -> "BoltAdapter":
        child = BoltAdapter(
            self.key, self.uri, self.user, self.password, self.dialect, self.container_name
        )
        child.connect()
        return child

    def close(self) -> None:
        if self._driver is not None:
            self._driver.close()
            self._driver = None

    def _run(self, cypher: str, params: dict | None = None) -> list:
        assert self._driver is not None
        with self._driver.session() as session:
            result = session.run(cypher, params or {})
            return list(result)

    def _run_write(self, cypher: str, params: dict | None = None) -> list:
        return self._run(cypher, params)

    def wipe(self) -> None:
        # Neo4j 5 caps transaction memory at ~70% of the 180 MB heap (~126 MB).
        # DETACH DELETE of 5,000 nodes in one tx blows that on this dataset.
        if self.dialect == "neo4j":
            try:
                self._run_write(
                    "MATCH (n) CALL { WITH n DETACH DELETE n } IN TRANSACTIONS OF 200 ROWS"
                )
                return
            except Neo4jError:
                pass
        batch = 200 if self.dialect == "neo4j" else 5000
        while True:
            rows = self._run_write(
                f"MATCH (n) WITH n LIMIT {batch} DETACH DELETE n RETURN count(n) AS n"
            )
            deleted = rows[0]["n"] if rows else 0
            if not deleted:
                break

    def setup_schema(self) -> list[str]:
        applied: list[str] = []
        statements = self._schema_statements()
        for stmt, label in statements:
            try:
                self._run_write(stmt)
                applied.append(label)
            except Neo4jError as exc:
                applied.append(f"{label} (already present or skipped)")
        self._indexes = applied
        return applied

    def _schema_statements(self) -> list[tuple[str, str]]:
        if self.dialect == "memgraph":
            return [
                ("CREATE INDEX ON :Paper(paper_id);", "INDEX Paper(paper_id)"),
                ("CREATE INDEX ON :Paper(year);", "INDEX Paper(year)"),
                (
                    "CREATE CONSTRAINT ON (p:Paper) ASSERT p.paper_id IS UNIQUE;",
                    "UNIQUE Paper.paper_id",
                ),
            ]
        return [
            (
                "CREATE CONSTRAINT paper_id IF NOT EXISTS "
                "FOR (p:Paper) REQUIRE p.paper_id IS UNIQUE",
                "CONSTRAINT UNIQUE Paper.paper_id",
            ),
            (
                "CREATE INDEX paper_year IF NOT EXISTS FOR (p:Paper) ON (p.year)",
                "INDEX Paper(year)",
            ),
        ]

    def load(self, data: GraphData) -> IngestResult:
        t0 = time.perf_counter()
        node_q = (
            "UNWIND $rows AS row "
            "CREATE (:Paper {paper_id: row.paper_id, year: row.year})"
        )
        for batch in batched(data.nodes, BATCH_SIZE):
            self._run_write(node_q, {"rows": batch})
        node_s = time.perf_counter() - t0

        t1 = time.perf_counter()
        indexes = self.setup_schema()
        # Memgraph needs a moment for indexes to become queryable.
        time.sleep(0.5)
        index_s = time.perf_counter() - t1
        self._indexes = indexes

        t2 = time.perf_counter()
        rel_q = (
            "UNWIND $rows AS row "
            "MATCH (a:Paper {paper_id: row.src}) "
            "MATCH (b:Paper {paper_id: row.dst}) "
            "CREATE (a)-[:CITES]->(b)"
        )
        for batch in batched(data.edges, BATCH_SIZE):
            self._run_write(rel_q, {"rows": batch})
        rel_s = time.perf_counter() - t2
        return ingest_result(data, node_s, rel_s, index_s)

    def execute(self, name: str, params: dict[str, Any] | None = None) -> Any:
        return self._run(QUERIES[name], params)

    def counts(self) -> dict[str, int]:
        nodes = self._run(QUERIES["count_papers"])[0]["n"]
        rels = self._run(QUERIES["count_cites"])[0]["n"]
        return {"nodes": int(nodes), "relationships": int(rels)}

    def footprint(self) -> Footprint:
        return footprint_for(self.key, self.container_name, STORE_PATH.get(self.key))

    @property
    def index_labels(self) -> list[str]:
        return getattr(self, "_indexes", [])
