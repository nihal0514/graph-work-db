from __future__ import annotations

from bench.adapters.age import AgeAdapter
from bench.adapters.base import GraphAdapter
from bench.adapters.bolt import BoltAdapter
from bench.adapters.falkordb_adapter import FalkorDBAdapter
from bench.settings import env


def build_adapter(key: str) -> GraphAdapter:
    if key == "cognodb":
        return BoltAdapter(
            key="cognodb",
            uri=env("COGNODB_URI"),
            user=env("COGNODB_USER", "cognodb"),
            password=env("COGNODB_PASSWORD"),
            dialect="neo4j",
            container_name=None,
        )
    if key == "neo4j":
        return BoltAdapter(
            key="neo4j",
            uri=env("NEO4J_URI", "bolt://127.0.0.1:17687"),
            user=env("NEO4J_USER", "neo4j"),
            password=env("NEO4J_PASSWORD", "benchmark"),
            dialect="neo4j",
            container_name="bench-neo4j",
        )
    if key == "memgraph":
        return BoltAdapter(
            key="memgraph",
            uri=env("MEMGRAPH_URI", "bolt://127.0.0.1:17688"),
            user=env("MEMGRAPH_USER", "memgraph"),
            password=env("MEMGRAPH_PASSWORD", "benchmark"),
            dialect="memgraph",
            container_name="bench-memgraph",
        )
    if key == "falkordb":
        return FalkorDBAdapter(
            host=env("FALKORDB_HOST", "127.0.0.1"),
            port=int(env("FALKORDB_PORT", "16379")),
        )
    if key == "age":
        return AgeAdapter(
            host=env("AGE_HOST", "127.0.0.1"),
            port=int(env("AGE_PORT", "15432")),
            dbname=env("AGE_DB", "postgres"),
            user=env("AGE_USER", "postgres"),
            password=env("AGE_PASSWORD", "benchmark"),
        )
    raise KeyError(f"Unknown platform {key}")
