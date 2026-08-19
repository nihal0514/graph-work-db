from __future__ import annotations

import time
from typing import Any

from falkordb import FalkorDB

from bench.adapters.base import GraphAdapter
from bench.adapters.util import batched, footprint_for, ingest_result
from bench.dataset import GraphData
from bench.queries import QUERIES
from bench.settings import BATCH_SIZE, GRAPH_NAME, QUERY_TIMEOUT_S
from bench.stats import Footprint, IngestResult


class FalkorDBAdapter(GraphAdapter):
    key = "falkordb"
    container_name = "bench-falkordb"

    def __init__(self, host: str, port: int) -> None:
        self.host = host
        self.port = port
        self._db = None
        self._graph = None
        self._indexes: list[str] = []

    def connect(self) -> None:
        self._db = FalkorDB(host=self.host, port=self.port)
        self._graph = self._db.select_graph(GRAPH_NAME)

    def spawn(self) -> "FalkorDBAdapter":
        child = FalkorDBAdapter(self.host, self.port)
        child.connect()
        return child

    def close(self) -> None:
        self._db = None
        self._graph = None

    def _q(self, cypher: str, params: dict | None = None):
        assert self._graph is not None
        timeout_ms = int(QUERY_TIMEOUT_S * 1000)
        try:
            return self._graph.query(cypher, params or {}, timeout=timeout_ms)
        except TypeError:
            return self._graph.query(cypher, params or {})

    def wipe(self) -> None:
        assert self._db is not None
        try:
            self._db.select_graph(GRAPH_NAME).delete()
        except Exception:
            pass
        self._graph = self._db.select_graph(GRAPH_NAME)

    def setup_schema(self) -> list[str]:
        applied = []
        for stmt, label in [
            ("CREATE INDEX FOR (p:Paper) ON (p.paper_id)", "INDEX Paper(paper_id)"),
            ("CREATE INDEX FOR (p:Paper) ON (p.year)", "INDEX Paper(year)"),
        ]:
            try:
                self._q(stmt)
                applied.append(label)
            except Exception as exc:
                msg = str(exc)
                if "already" in msg.lower() or "exists" in msg.lower():
                    applied.append(label)
                else:
                    # Older OpenCypher index syntax.
                    try:
                        alt = stmt.replace("CREATE INDEX FOR (p:Paper) ON (p.", "CREATE INDEX ON :Paper(").replace(")", "")
                        # CREATE INDEX ON :Paper(paper_id)
                        field = "paper_id" if "paper_id" in stmt else "year"
                        self._q(f"CREATE INDEX ON :Paper({field})")
                        applied.append(label)
                    except Exception as exc2:
                        applied.append(f"{label} (skipped: {exc2})")
        self._indexes = applied
        return applied

    def load(self, data: GraphData) -> IngestResult:
        t0 = time.perf_counter()
        node_q = (
            "UNWIND $rows AS row "
            "CREATE (:Paper {paper_id: row.paper_id, year: row.year})"
        )
        for batch in batched(data.nodes, BATCH_SIZE):
            self._q(node_q, {"rows": batch})
        node_s = time.perf_counter() - t0

        t1 = time.perf_counter()
        self.setup_schema()
        index_s = time.perf_counter() - t1

        t2 = time.perf_counter()
        rel_q = (
            "UNWIND $rows AS row "
            "MATCH (a:Paper {paper_id: row.src}) "
            "MATCH (b:Paper {paper_id: row.dst}) "
            "CREATE (a)-[:CITES]->(b)"
        )
        for batch in batched(data.edges, BATCH_SIZE):
            self._q(rel_q, {"rows": batch})
        rel_s = time.perf_counter() - t2
        return ingest_result(data, node_s, rel_s, index_s)

    def execute(self, name: str, params: dict[str, Any] | None = None) -> Any:
        result = self._q(QUERIES[name], params)
        return result.result_set

    def counts(self) -> dict[str, int]:
        nodes = self._q(QUERIES["count_papers"]).result_set[0][0]
        rels = self._q(QUERIES["count_cites"]).result_set[0][0]
        return {"nodes": int(nodes), "relationships": int(rels)}

    def footprint(self) -> Footprint:
        return footprint_for(self.key, self.container_name, "/data")

    @property
    def index_labels(self) -> list[str]:
        return self._indexes
