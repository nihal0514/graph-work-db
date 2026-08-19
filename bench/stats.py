from __future__ import annotations

import math
import statistics
from dataclasses import asdict, dataclass, field


@dataclass
class LatencyStats:
    n: int
    p50_ms: float
    p95_ms: float
    p99_ms: float
    mean_ms: float
    stdev_ms: float
    min_ms: float
    max_ms: float
    errors: int = 0
    timeouts: int = 0

    def as_dict(self) -> dict:
        return asdict(self)


def percentile(sorted_vals: list[float], p: float) -> float:
    if not sorted_vals:
        return float("nan")
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    k = (len(sorted_vals) - 1) * (p / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return sorted_vals[int(k)]
    return sorted_vals[f] * (c - k) + sorted_vals[c] * (k - f)


def summarise(samples_ms: list[float], errors: int = 0, timeouts: int = 0) -> LatencyStats:
    if not samples_ms:
        nan = float("nan")
        return LatencyStats(0, nan, nan, nan, nan, nan, nan, nan, errors, timeouts)
    ordered = sorted(samples_ms)
    mean = statistics.fmean(ordered)
    stdev = statistics.stdev(ordered) if len(ordered) > 1 else 0.0
    return LatencyStats(
        n=len(ordered),
        p50_ms=round(percentile(ordered, 50), 3),
        p95_ms=round(percentile(ordered, 95), 3),
        p99_ms=round(percentile(ordered, 99), 3),
        mean_ms=round(mean, 3),
        stdev_ms=round(stdev, 3),
        min_ms=round(ordered[0], 3),
        max_ms=round(ordered[-1], 3),
        errors=errors,
        timeouts=timeouts,
    )


@dataclass
class IngestResult:
    nodes: int
    relationships: int
    node_seconds: float
    rel_seconds: float
    index_seconds: float
    total_seconds: float
    nodes_per_s: float
    rels_per_s: float

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass
class MixedResult:
    concurrency: int
    duration_s: float
    reads: int
    writes: int
    errors: int
    qps: float
    read_p50_ms: float
    read_p95_ms: float
    write_p50_ms: float
    write_p95_ms: float

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass
class Footprint:
    advertised_vcpu: float
    advertised_ram_mb: int
    advertised_disk_gb: float
    observed_memory_mb: float | None
    observed_store_mb: float | None
    observed_cpu_pct: float | None
    note: str

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass
class PlatformResult:
    platform: str
    display: str
    ingest: dict = field(default_factory=dict)
    network_floor: dict = field(default_factory=dict)
    cold: dict = field(default_factory=dict)
    warm: dict = field(default_factory=dict)
    mixed: list = field(default_factory=list)
    footprint: dict = field(default_factory=dict)
    indexes: list = field(default_factory=list)
    counts: dict = field(default_factory=dict)
    caveats: list = field(default_factory=list)
    error: str | None = None

    def as_dict(self) -> dict:
        return asdict(self)
