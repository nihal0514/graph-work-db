from __future__ import annotations

import json
import subprocess
import time
from typing import Any

from bench.dataset import GraphData
from bench.queries import QUERIES
from bench.settings import BATCH_SIZE, GRAPH_NAME, PLATFORMS
from bench.stats import Footprint, IngestResult


def docker_stats(container: str) -> tuple[float | None, float | None]:
    """Return (memory_mb, cpu_pct) from `docker stats --no-stream`, or Nones."""
    try:
        out = subprocess.check_output(
            [
                "docker",
                "stats",
                container,
                "--no-stream",
                "--format",
                "{{.MemUsage}}\t{{.CPUPerc}}",
            ],
            text=True,
            timeout=8,
        ).strip()
    except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired):
        return None, None
    if not out:
        return None, None
    mem_part, cpu_part = (out.split("\t") + ["", ""])[:2]
    mem_used = mem_part.split("/")[0].strip()
    return _parse_bytes_mb(mem_used), _parse_pct(cpu_part)


def docker_du(container: str, path: str) -> float | None:
    try:
        out = subprocess.check_output(
            ["docker", "exec", container, "du", "-sm", path],
            text=True,
            timeout=20,
        ).strip()
    except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired):
        return None
    try:
        return float(out.split()[0])
    except (ValueError, IndexError):
        return None


def _parse_pct(raw: str) -> float | None:
    try:
        return float(raw.strip().rstrip("%"))
    except ValueError:
        return None


def _parse_bytes_mb(raw: str) -> float | None:
    raw = raw.strip()
    units = [
        ("GiB", 1024.0),
        ("MiB", 1.0),
        ("KiB", 1 / 1024.0),
        ("GB", 1000.0),
        ("MB", 1.0),
        ("kB", 1 / 1000.0),
        ("B", 1 / 1e6),
    ]
    for suffix, mul in units:
        if raw.endswith(suffix):
            try:
                return round(float(raw[: -len(suffix)].strip()) * mul, 1)
            except ValueError:
                return None
    return None


def batched(seq, size: int):
    for i in range(0, len(seq), size):
        yield seq[i : i + size]


def timed(fn):
    t0 = time.perf_counter()
    fn()
    return time.perf_counter() - t0


def ingest_result(data: GraphData, node_s: float, rel_s: float, index_s: float) -> IngestResult:
    total = node_s + rel_s + index_s
    return IngestResult(
        nodes=data.n_nodes,
        relationships=data.n_edges,
        node_seconds=round(node_s, 3),
        rel_seconds=round(rel_s, 3),
        index_seconds=round(index_s, 3),
        total_seconds=round(total, 3),
        nodes_per_s=round(data.n_nodes / node_s, 1) if node_s > 0 else 0.0,
        rels_per_s=round(data.n_edges / rel_s, 1) if rel_s > 0 else 0.0,
    )


def footprint_for(key: str, container: str | None, store_path: str | None) -> Footprint:
    spec = PLATFORMS[key].advertised
    mem = cpu = store = None
    note = "not observable (managed cloud does not expose cgroup counters to the client)"
    if container:
        mem, cpu = docker_stats(container)
        if store_path:
            store = docker_du(container, store_path)
        note = f"docker stats on {container}" + (f"; du -sm {store_path}" if store_path else "")
    return Footprint(
        advertised_vcpu=float(spec["vcpu"]),
        advertised_ram_mb=int(spec["ram_mb"]),
        advertised_disk_gb=float(spec["disk_gb"]),
        observed_memory_mb=mem,
        observed_store_mb=store,
        observed_cpu_pct=cpu,
        note=note,
    )


def json_dumps(obj: Any) -> str:
    return json.dumps(obj, separators=(",", ":"))
