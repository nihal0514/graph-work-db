from __future__ import annotations

import time
from typing import Any

import psycopg

from bench.adapters.base import GraphAdapter
from bench.adapters.util import batched, footprint_for, ingest_result
from bench.dataset import GraphData
from bench.queries import QUERIES
from bench.settings import BATCH_SIZE, GRAPH_NAME
from bench.stats import Footprint, IngestResult


def _literal(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    escaped = str(value).replace("\\", "\\\\").replace("'", "\\'")
    return f"'{escaped}'"


def _bind(cypher: str, params: dict[str, Any] | None) -> str:
    if not params:
        return cypher
    bound = cypher
    # Replace longer keys first so $id doesn't eat $identity.
    for key in sorted(params, key=len, reverse=True):
        bound = bound.replace(f"${key}", _literal(params[key]))
    return bound


class AgeAdapter(GraphAdapter):
    key = "age"
    container_name = "bench-age"

    def __init__(self, host: str, port: int, dbname: str, user: str, password: str) -> None:
        self.dsn = (
            f"host={host} port={port} dbname={dbname} user={user} password={password}"
        )
        self._conn: psycopg.Connection | None = None
        self._indexes: list[str] = []

    def connect(self) -> None:
        self._conn = psycopg.connect(self.dsn, autocommit=True)
        with self._conn.cursor() as cur:
            cur.execute("LOAD 'age';")
            cur.execute('SET search_path = ag_catalog, "$user", public;')
            cur.execute("SET statement_timeout = '60s';")

    def spawn(self) -> "AgeAdapter":
        child = AgeAdapter.__new__(AgeAdapter)
        child.dsn = self.dsn
        child._conn = None
        child._indexes = []
        child.connect()
        return child

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def _cypher(self, cypher: str, colnames: str = "v agtype") -> list:
        assert self._conn is not None
        sql = f"SELECT * FROM cypher('{GRAPH_NAME}', $$ {cypher} $$) AS ({colnames});"
        with self._conn.cursor() as cur:
            cur.execute(sql)
            return cur.fetchall()

    def wipe(self) -> None:
        assert self._conn is not None
        with self._conn.cursor() as cur:
            cur.execute("LOAD 'age';")
            cur.execute('SET search_path = ag_catalog, "$user", public;')
            cur.execute("SELECT name FROM ag_catalog.ag_graph WHERE name = %s", (GRAPH_NAME,))
            if cur.fetchone():
                cur.execute("SELECT drop_graph(%s, true);", (GRAPH_NAME,))
            cur.execute("SELECT create_graph(%s);", (GRAPH_NAME,))

    def setup_schema(self) -> list[str]:
        assert self._conn is not None
        applied = []
        with self._conn.cursor() as cur:
            for sql, label in [
                (
                    f'CREATE INDEX IF NOT EXISTS paper_id_idx ON {GRAPH_NAME}."Paper" '
                    f"(ag_catalog.agtype_access_operator(properties, '\"paper_id\"'::agtype))",
                    "INDEX Paper(paper_id) on AGE storage table",
                ),
                (
                    f'CREATE INDEX IF NOT EXISTS paper_year_idx ON {GRAPH_NAME}."Paper" '
                    f"(ag_catalog.agtype_access_operator(properties, '\"year\"'::agtype))",
                    "INDEX Paper(year) on AGE storage table",
                ),
            ]:
                try:
                    cur.execute(sql)
                    applied.append(label)
                except Exception as exc:
                    self._conn.rollback()
                    # Re-enable AGE after a failed statement in some PG setups.
                    try:
                        cur.execute("LOAD 'age';")
                    except Exception:
                        pass
                    applied.append(f"{label} (skipped: {exc})")
        self._indexes = applied
        return applied

    def load(self, data: GraphData) -> IngestResult:
        import subprocess

        from bench.dataset import _write_age_csv
        from bench.settings import PROCESSED_DIR

        nodes_csv = PROCESSED_DIR / "age_nodes.csv"
        edges_csv = PROCESSED_DIR / "age_edges.csv"
        if not nodes_csv.exists() or not edges_csv.exists():
            _write_age_csv(data)

        subprocess.check_call(["docker", "exec", self.container_name, "mkdir", "-p", "/tmp/age"])
        subprocess.check_call(["docker", "cp", str(nodes_csv), f"{self.container_name}:/tmp/age/age_nodes.csv"])
        subprocess.check_call(["docker", "cp", str(edges_csv), f"{self.container_name}:/tmp/age/age_edges.csv"])
        subprocess.check_call(
            ["docker", "exec", self.container_name, "chmod", "a+r", "/tmp/age/age_nodes.csv", "/tmp/age/age_edges.csv"]
        )

        assert self._conn is not None
        t0 = time.perf_counter()
        with self._conn.cursor() as cur:
            try:
                cur.execute("SELECT create_vlabel(%s, 'Paper');", (GRAPH_NAME,))
            except Exception:
                pass
            cur.execute("SELECT load_labels_from_file(%s, 'Paper', %s);", (GRAPH_NAME, "age_nodes.csv"))
        node_s = time.perf_counter() - t0

        t1 = time.perf_counter()
        self.setup_schema()
        index_s = time.perf_counter() - t1

        t2 = time.perf_counter()
        with self._conn.cursor() as cur:
            try:
                cur.execute("SELECT create_elabel(%s, 'CITES');", (GRAPH_NAME,))
            except Exception:
                pass
            cur.execute("SELECT load_edges_from_file(%s, 'CITES', %s);", (GRAPH_NAME, "age_edges.csv"))
        rel_s = time.perf_counter() - t2
        return ingest_result(data, node_s, rel_s, index_s)

    def ping(self) -> None:
        assert self._conn is not None
        with self._conn.cursor() as cur:
            cur.execute("SELECT 1;")

    def execute(self, name: str, params: dict[str, Any] | None = None) -> Any:
        cypher = _bind(QUERIES[name], params)
        if name in {"count_papers", "count_cites", "hop1", "hop2", "hop3", "filtered_lookup"}:
            colnames = "n agtype"
        elif name == "agg_by_year":
            colnames = "year agtype, cites agtype"
        elif name == "point_lookup":
            colnames = "id agtype, year agtype"
        elif name == "write_touch":
            colnames = "id agtype"
        else:
            colnames = "ok agtype"
        return self._cypher(cypher, colnames=colnames)

    def counts(self) -> dict[str, int]:
        nodes = self.execute("count_papers")[0][0]
        rels = self.execute("count_cites")[0][0]
        return {"nodes": int(str(nodes)), "relationships": int(str(rels))}

    def footprint(self) -> Footprint:
        return footprint_for(self.key, self.container_name, "/var/lib/postgresql")

    @property
    def index_labels(self) -> list[str]:
        return self._indexes
