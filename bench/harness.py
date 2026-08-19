from __future__ import annotations

import json
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

from bench.adapters.base import GraphAdapter
from bench.dataset import GraphData
from bench.settings import (
    ITERS,
    MIXED_CONCURRENCY,
    MIXED_DURATION_S,
    MIXED_WRITE_FRAC,
    QUERY_TIMEOUT_S,
    RESULTS_DIR,
    SEED,
    WARMUP,
)
from bench.stats import IngestResult, LatencyStats, MixedResult, summarise


def _timed(fn: Callable) -> tuple[float, str | None]:
    t0 = time.perf_counter()
    try:
        fn()
        return (time.perf_counter() - t0) * 1000.0, None
    except Exception as exc:  # noqa: BLE001 — recorded, not swallowed
        msg = str(exc).lower()
        if "timeout" in msg or "timed out" in msg or "cancel" in msg:
            return (time.perf_counter() - t0) * 1000.0, "timeout"
        return (time.perf_counter() - t0) * 1000.0, f"{type(exc).__name__}: {exc}"


def measure_named(
    adapter: GraphAdapter,
    name: str,
    params_iter,
    warmup: int,
    iters: int,
) -> tuple[LatencyStats, LatencyStats]:
    """Return (cold_or_warmup_stats_from_first_pass, warm_stats).

    Cold: the first `warmup` calls (includes first-query compile/cache).
    Warm: the next `iters` calls after warmup.
    """
    cold_ms: list[float] = []
    warm_ms: list[float] = []
    cold_err = cold_to = warm_err = warm_to = 0
    params_list = []
    if params_iter is not None:
        for _ in range(max(warmup + iters, 1)):
            try:
                params_list.append(next(params_iter))
            except StopIteration:
                break
    if not params_list:
        params_list = [{}]

    def one(i: int, bucket: list[float], err_name: str) -> tuple[int, int]:
        params = params_list[i % len(params_list)] if params_list else {}
        ms, err = _timed(lambda: adapter.execute(name, params or None))
        errors = timeouts = 0
        if err == "timeout":
            timeouts = 1
        elif err:
            errors = 1
        else:
            bucket.append(ms)
        return errors, timeouts

    for i in range(warmup):
        e, t = one(i, cold_ms, "cold")
        cold_err += e
        cold_to += t
    for i in range(iters):
        e, t = one(warmup + i, warm_ms, "warm")
        warm_err += e
        warm_to += t
    return summarise(cold_ms, cold_err, cold_to), summarise(warm_ms, warm_err, warm_to)


def network_floor(adapter: GraphAdapter, n: int = 30) -> LatencyStats:
    samples = []
    errors = timeouts = 0
    for _ in range(n):
        ms, err = _timed(lambda: adapter.execute("network_floor"))
        if err == "timeout":
            timeouts += 1
        elif err:
            errors += 1
        else:
            samples.append(ms)
    return summarise(samples, errors, timeouts)


def mixed_workload(
    adapter: GraphAdapter,
    data: GraphData,
    concurrency: int,
    duration_s: float = MIXED_DURATION_S,
    write_frac: float = MIXED_WRITE_FRAC,
    seed: int = SEED,
) -> MixedResult:
    stop_at = time.perf_counter() + duration_s
    lock = threading.Lock()
    read_ms: list[float] = []
    write_ms: list[float] = []
    reads = writes = errors = 0

    def worker(worker_id: int) -> None:
        nonlocal reads, writes, errors
        local = adapter.spawn()
        rng = random.Random(seed + worker_id * 997)
        try:
            while time.perf_counter() < stop_at:
                pid = rng.choice(data.start_ids)
                is_write = rng.random() < write_frac
                t0 = time.perf_counter()
                try:
                    if is_write:
                        local.execute("write_touch", {"id": pid, "ts": int(time.time())})
                    else:
                        local.execute("hop1", {"id": pid})
                    dt = (time.perf_counter() - t0) * 1000.0
                    with lock:
                        if is_write:
                            write_ms.append(dt)
                            writes += 1
                        else:
                            read_ms.append(dt)
                            reads += 1
                except Exception:
                    with lock:
                        errors += 1
        finally:
            local.close()

    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        futs = [pool.submit(worker, i) for i in range(concurrency)]
        for f in futs:
            f.result()

    elapsed = duration_s
    total = reads + writes
    read_stats = summarise(read_ms)
    write_stats = summarise(write_ms)
    return MixedResult(
        concurrency=concurrency,
        duration_s=elapsed,
        reads=reads,
        writes=writes,
        errors=errors,
        qps=round(total / elapsed, 2) if elapsed else 0.0,
        read_p50_ms=read_stats.p50_ms,
        read_p95_ms=read_stats.p95_ms,
        write_p50_ms=write_stats.p50_ms,
        write_p95_ms=write_stats.p95_ms,
    )


def run_platform(
    adapter: GraphAdapter,
    data: GraphData,
    warmup: int = WARMUP,
    iters: int = ITERS,
    mixed_conc=MIXED_CONCURRENCY,
    mixed_duration: float = MIXED_DURATION_S,
    skip_load: bool = False,
) -> dict:
    from bench.settings import PLATFORMS

    meta = PLATFORMS[adapter.key]
    caveats: list[str] = []
    print(f"\n== {meta.display} ==", flush=True)

    print("  connecting", flush=True)
    adapter.connect()

    if skip_load:
        print("  skip load — using whatever is already in the database", flush=True)
        ingest = None
        prev = RESULTS_DIR / f"{adapter.key}.json"
        if prev.exists():
            try:
                ingest_payload = json.loads(prev.read_text()).get("ingest")
                if ingest_payload:
                    ingest = IngestResult(**ingest_payload)
                    print("    reused ingest timings from previous run", flush=True)
            except Exception:
                ingest = None
        applied = getattr(adapter, "index_labels", [])
        try:
            applied = adapter.setup_schema() or applied
            adapter._indexes = applied
        except Exception as exc:  # noqa: BLE001
            caveats.append(f"schema setup on skip-load: {exc}")
        if ingest is None:
            pass
    else:
        print("  wiping", flush=True)
        adapter.wipe()
        print(f"  loading {data.n_nodes} nodes / {data.n_edges} edges", flush=True)
        ingest = adapter.load(data)
        print(
            f"    nodes {ingest.nodes_per_s:.0f}/s  "
            f"rels {ingest.rels_per_s:.0f}/s  "
            f"wall {ingest.total_seconds:.1f}s",
            flush=True,
        )

    print("  verifying counts")
    counts = adapter.counts()
    if counts["nodes"] != data.n_nodes:
        caveats.append(f"node count mismatch: loaded {counts['nodes']} expected {data.n_nodes}")
    if counts["relationships"] != data.n_edges:
        caveats.append(
            f"relationship count mismatch: loaded {counts['relationships']} expected {data.n_edges}"
        )
    print(f"    {counts['nodes']} nodes, {counts['relationships']} relationships")

    print("  network floor (RETURN 1)")
    floor = network_floor(adapter)

    rng = random.Random(SEED)
    start_ids = list(data.start_ids)
    years = list(data.years) or [2000]

    def id_params():
        while True:
            yield {"id": rng.choice(start_ids)}

    def year_params():
        while True:
            yield {"year": rng.choice(years)}

    cold: dict[str, dict] = {}
    warm: dict[str, dict] = {}

    workloads = [
        ("point_lookup", id_params()),
        ("filtered_lookup", year_params()),
        ("hop1", id_params()),
        ("hop2", id_params()),
        ("hop3", id_params()),
        ("agg_by_year", iter([{}])),
    ]
    for name, params in workloads:
        print(f"  {name}  warmup={warmup} iters={iters}")
        c, w = measure_named(adapter, name, params, warmup, iters)
        cold[name] = c.as_dict()
        warm[name] = w.as_dict()
        print(
            f"    warm p50={w.p50_ms:.2f}ms p95={w.p95_ms:.2f}ms "
            f"err={w.errors} timeout={w.timeouts}"
        )
        if w.timeouts:
            caveats.append(f"{name}: {w.timeouts} timeouts at {QUERY_TIMEOUT_S:.0f}s")
        if w.errors:
            caveats.append(f"{name}: {w.errors} errors")

    mixed_results = []
    for conc in mixed_conc:
        print(f"  mixed workload  concurrency={conc} duration={mixed_duration:.0f}s")
        mix = mixed_workload(adapter, data, conc, mixed_duration)
        mixed_results.append(mix.as_dict())
        print(f"    {mix.qps:.1f} qps  errors={mix.errors}")
        if mix.errors:
            caveats.append(f"mixed c={conc}: {mix.errors} errors")

    print("  footprint")
    foot = adapter.footprint()
    indexes = getattr(adapter, "index_labels", [])

    payload = {
        "platform": adapter.key,
        "display": meta.display,
        "ingest": ingest.as_dict() if ingest else None,
        "network_floor": floor.as_dict(),
        "cold": cold,
        "warm": warm,
        "mixed": mixed_results,
        "footprint": foot.as_dict(),
        "indexes": indexes,
        "counts": counts,
        "caveats": caveats,
        "error": None,
        "warmup": warmup,
        "iterations": iters,
        "seed": SEED,
        "query_timeout_s": QUERY_TIMEOUT_S,
    }
    adapter.close()
    return payload
