from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
RESULTS_DIR = ROOT / "results"
CHARTS_DIR = ROOT / "charts"

EDGES_URL = "https://snap.stanford.edu/data/cit-HepTh.txt.gz"
DATES_URL = "https://snap.stanford.edu/data/cit-HepTh-dates.txt.gz"
DATASET_NAME = "SNAP cit-HepTh (arXiv HEP-TH citation network, 1993–2003)"
DATASET_PAGE = "https://snap.stanford.edu/data/cit-HepTh.html"

# Published SNAP statistics. The loader verifies the edge file against these.
SNAP_NODES = 27_770
SNAP_EDGES = 352_807

GRAPH_NAME = "hepth"
BATCH_SIZE = 1_000

WARMUP = int(os.getenv("BENCH_WARMUP", "25"))
ITERS = int(os.getenv("BENCH_ITERS", "100"))
SEED = int(os.getenv("BENCH_SEED", "42"))
QUERY_TIMEOUT_S = 60.0
MIXED_DURATION_S = 20.0
MIXED_CONCURRENCY = (1, 10, 40)
MIXED_WRITE_FRAC = 0.20
START_NODE_SAMPLE = 200

# CognoDB Cloud c0, as advertised at https://cognodb.com/ (FAQ, Aug 2026):
# "One c0 instance: 0.5 vCPU, 512 MB of memory and 1 GB of storage, with
# 200 connections." The assignment brief says 256 MB; the product page
# says 512 MB. We match the product page and record the discrepancy.
COGNODB_C0 = {"vcpu": 0.5, "ram_mb": 512, "disk_gb": 1, "connections": 200}


@dataclass(frozen=True)
class Platform:
    key: str
    display: str
    kind: str  # "managed-cloud" | "self-hosted"
    engine: str
    query_lang: str
    wire: str
    advertised: dict
    load_method: str
    notes: str


PLATFORMS: dict[str, Platform] = {
    "cognodb": Platform(
        key="cognodb",
        display="CognoDB Cloud c0",
        kind="managed-cloud",
        engine="CognoDB (Bolt 5.x / Cypher)",
        query_lang="Cypher",
        wire="Bolt+TLS",
        advertised=dict(COGNODB_C0, source="https://cognodb.com/ FAQ, retrieved 2026-08-19"),
        load_method="Official neo4j Python driver, UNWIND batches of 1,000",
        notes=(
            "Free c0, no credit card. Burstable shared capacity. "
            "Password is shown once at provision time."
        ),
    ),
    "neo4j": Platform(
        key="neo4j",
        display="Neo4j Community 5.26",
        kind="self-hosted",
        engine="Neo4j native graph store",
        query_lang="Cypher",
        wire="Bolt",
        advertised={
            "vcpu": 0.5,
            "ram_mb": 512,
            "disk_gb": 1,
            "heap_mb": 180,
            "pagecache_mb": 80,
            "source": "docker-compose.yml resource limits + Neo4j heap/pagecache env",
        },
        load_method="Official neo4j Python driver, UNWIND batches of 1,000",
        notes="Same wire protocol and query language as CognoDB; isolates managed-service + network from the engine.",
    ),
    "memgraph": Platform(
        key="memgraph",
        display="Memgraph 2.22",
        kind="self-hosted",
        engine="Memgraph in-memory (with on-disk snapshot)",
        query_lang="Cypher",
        wire="Bolt",
        advertised={
            "vcpu": 0.5,
            "ram_mb": 512,
            "disk_gb": 1,
            "memory_limit_mb": 400,
            "source": "docker-compose.yml + --memory-limit=400",
        },
        load_method="Official neo4j Python driver, UNWIND batches of 1,000",
        notes="In-memory-first engine that still speaks Bolt/Cypher. 400 MB process cap inside the 512 MB container.",
    ),
    "falkordb": Platform(
        key="falkordb",
        display="FalkorDB 4.12",
        kind="self-hosted",
        engine="FalkorDB (GraphBLAS sparse matrices on Redis)",
        query_lang="OpenCypher",
        wire="RESP/Redis",
        advertised={
            "vcpu": 0.5,
            "ram_mb": 512,
            "disk_gb": 1,
            "maxmemory_mb": 400,
            "source": "docker-compose.yml + Redis maxmemory 400mb",
        },
        load_method="falkordb Python client, UNWIND batches of 1,000",
        notes=(
            "Self-hosted at 512 MB rather than FalkorDB Cloud's 100 MB free tier, "
            "which would violate resource parity with CognoDB c0."
        ),
    ),
    "age": Platform(
        key="age",
        display="Apache AGE (PostgreSQL 18)",
        kind="self-hosted",
        engine="Apache AGE graph extension on PostgreSQL",
        query_lang="OpenCypher-in-SQL",
        wire="PostgreSQL",
        advertised={
            "vcpu": 0.5,
            "ram_mb": 512,
            "disk_gb": 1,
            "shared_buffers_mb": 128,
            "source": "docker-compose.yml + Postgres shared_buffers=128MB",
        },
        load_method="AGE load_labels_from_file / load_edges_from_file (CSV bulk import)",
        notes="Graph-on-Postgres: same logical Cypher, different executor (relational + AGE).",
    ),
}


def env(name: str, default: str | None = None) -> str:
    value = os.getenv(name, default)
    if value is None or value == "":
        raise RuntimeError(
            f"Missing environment variable {name}. Copy .env.example to .env and fill it in."
        )
    return value
