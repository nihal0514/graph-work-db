from __future__ import annotations

import json
import math
from pathlib import Path

from bench.settings import CHARTS_DIR, PLATFORMS, RESULTS_DIR, ROOT

ORDER = ["cognodb", "neo4j", "memgraph", "falkordb", "age"]
MARKER_START = "<!-- RESULTS:START -->"
MARKER_END = "<!-- RESULTS:END -->"


def _load() -> dict[str, dict]:
    out = {}
    for key in ORDER:
        path = RESULTS_DIR / f"{key}.json"
        if path.exists():
            out[key] = json.loads(path.read_text())
    return out


def _ms(v) -> str:
    if v is None:
        return "—"
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        return "—"
    if isinstance(v, (int, float)) and v >= 1000:
        return f"{v/1000:.2f} s"
    if isinstance(v, (int, float)):
        return f"{v:.2f}"
    return "—"


def _num(v, digits=1) -> str:
    if v is None:
        return "—"
    if isinstance(v, float) and math.isnan(v):
        return "—"
    if isinstance(v, float):
        return f"{v:.{digits}f}"
    return str(v)


def _cell(row: dict | None, *path, kind="ms") -> str:
    if not row or row.get("error") and not row.get("warm"):
        return "not run"
    cur = row
    for p in path:
        if cur is None:
            return "—"
        if isinstance(cur, dict):
            cur = cur.get(p)
        else:
            return "—"
    return _ms(cur) if kind == "ms" else _num(cur, 1 if kind == "rate" else 2)


def _table(headers: list[str], rows: list[list[str]]) -> str:
    line = "| " + " | ".join(headers) + " |"
    sep = "| " + " | ".join(["---"] * len(headers)) + " |"
    body = "\n".join("| " + " | ".join(r) + " |" for r in rows)
    return "\n".join([line, sep, body])


def render(results: dict[str, dict]) -> str:
    cols = [PLATFORMS[k].display for k in ORDER]
    present = [k for k in ORDER if k in results]

    def row_for(metric_path, kind="ms", section="warm"):
        cells = []
        for k in ORDER:
            r = results.get(k)
            if kind == "ingest":
                cells.append(_cell(r, "ingest", metric_path, kind="rate"))
            else:
                cells.append(_cell(r, section, metric_path, "p50_ms" if kind == "p50" else "p95_ms", kind="ms")
                             if False else _cell(r, section, metric_path[0] if isinstance(metric_path, tuple) else metric_path, kind))
        return cells

    # Ingest
    ingest_rows = []
    ingest_rows.append(
        ["Nodes / s"] + [_cell(results.get(k), "ingest", "nodes_per_s", kind="rate") for k in ORDER]
    )
    ingest_rows.append(
        ["Relationships / s"] + [_cell(results.get(k), "ingest", "rels_per_s", kind="rate") for k in ORDER]
    )
    ingest_rows.append(
        ["Total wall-clock (s)"] + [_cell(results.get(k), "ingest", "total_seconds", kind="rate") for k in ORDER]
    )

    def lat(section, name, which):
        return [_cell(results.get(k), section, name, which) for k in ORDER]

    warm_rows = [
        ["1-hop p50"] + lat("warm", "hop1", "p50_ms"),
        ["1-hop p95"] + lat("warm", "hop1", "p95_ms"),
        ["2-hop p50"] + lat("warm", "hop2", "p50_ms"),
        ["2-hop p95"] + lat("warm", "hop2", "p95_ms"),
        ["3-hop p50"] + lat("warm", "hop3", "p50_ms"),
        ["3-hop p95"] + lat("warm", "hop3", "p95_ms"),
        ["Point lookup p50"] + lat("warm", "point_lookup", "p50_ms"),
        ["Point lookup p95"] + lat("warm", "point_lookup", "p95_ms"),
        ["Filtered lookup p50"] + lat("warm", "filtered_lookup", "p50_ms"),
        ["Filtered lookup p95"] + lat("warm", "filtered_lookup", "p95_ms"),
        ["Aggregation p50"] + lat("warm", "agg_by_year", "p50_ms"),
        ["Aggregation p95"] + lat("warm", "agg_by_year", "p95_ms"),
    ]
    cold_rows = [
        ["1-hop p50"] + lat("cold", "hop1", "p50_ms"),
        ["1-hop p95"] + lat("cold", "hop1", "p95_ms"),
        ["Point lookup p50"] + lat("cold", "point_lookup", "p50_ms"),
        ["Point lookup p95"] + lat("cold", "point_lookup", "p95_ms"),
    ]
    floor_rows = [
        ["RETURN 1 p50"] + [_cell(results.get(k), "network_floor", "p50_ms") for k in ORDER],
        ["RETURN 1 p95"] + [_cell(results.get(k), "network_floor", "p95_ms") for k in ORDER],
    ]

    mixed_by_c = {}
    for k in ORDER:
        for m in (results.get(k) or {}).get("mixed") or []:
            mixed_by_c.setdefault(m["concurrency"], {})[k] = m

    mixed_rows = []
    for conc in sorted(mixed_by_c):
        mixed_rows.append(
            [f"c={conc} qps"]
            + [_num((mixed_by_c[conc].get(k) or {}).get("qps"), 1) if k in mixed_by_c[conc] else "—" for k in ORDER]
        )
        mixed_rows.append(
            [f"c={conc} read p50"]
            + [_ms((mixed_by_c[conc].get(k) or {}).get("read_p50_ms")) if k in mixed_by_c[conc] else "—" for k in ORDER]
        )
        mixed_rows.append(
            [f"c={conc} read p95"]
            + [_ms((mixed_by_c[conc].get(k) or {}).get("read_p95_ms")) if k in mixed_by_c[conc] else "—" for k in ORDER]
        )

    foot_rows = [
        ["Advertised vCPU"] + [_num(PLATFORMS[k].advertised["vcpu"], 2) for k in ORDER],
        ["Advertised RAM (MB)"] + [str(PLATFORMS[k].advertised["ram_mb"]) for k in ORDER],
        ["Advertised disk (GB)"] + [str(PLATFORMS[k].advertised["disk_gb"]) for k in ORDER],
        ["Observed RSS (MB)"]
        + [_num((results.get(k) or {}).get("footprint", {}).get("observed_memory_mb"), 1) if results.get(k) else "not run" for k in ORDER],
        ["Observed store (MB)"]
        + [_num((results.get(k) or {}).get("footprint", {}).get("observed_store_mb"), 1) if results.get(k) else "not run" for k in ORDER],
        ["Note"]
        + [
            ((results.get(k) or {}).get("footprint") or {}).get("note", "not run")
            if results.get(k)
            else "not run"
            for k in ORDER
        ],
    ]

    index_rows = []
    for k in ORDER:
        r = results.get(k)
        if not r:
            idx = "not run"
        else:
            idx = ", ".join(r.get("indexes") or []) or "see caveats"
        index_rows.append([PLATFORMS[k].display, idx])

    count_rows = []
    for k in ORDER:
        r = results.get(k)
        if not r or not r.get("counts"):
            count_rows.append([PLATFORMS[k].display, "not run", "not run"])
        else:
            count_rows.append(
                [PLATFORMS[k].display, str(r["counts"].get("nodes")), str(r["counts"].get("relationships"))]
            )

    caveat_lines = []
    for k in ORDER:
        r = results.get(k)
        if not r:
            caveat_lines.append(f"- **{PLATFORMS[k].display}**: not run in this result set.")
            continue
        if r.get("error") and not r.get("warm"):
            caveat_lines.append(f"- **{PLATFORMS[k].display}**: run failed.\n\n```\n{r['error'][:2000]}\n```")
            continue
        extra = r.get("caveats") or []
        if extra:
            caveat_lines.append(f"- **{PLATFORMS[k].display}**: " + "; ".join(extra))
        else:
            caveat_lines.append(f"- **{PLATFORMS[k].display}**: no extra caveats recorded by the harness.")

    missing = [PLATFORMS[k].display for k in ORDER if k not in present]
    status = (
        "All five platforms present."
        if not missing
        else "Missing from this result set: " + ", ".join(missing) + ". Re-run those keys to fill the column."
    )

    charts = ""
    if (CHARTS_DIR / "hops.png").exists():
        charts = """
### Charts

![Traversal latency](charts/hops.png)

![Mixed workload](charts/mixed.png)

![Ingest](charts/ingest.png)

![Network floor](charts/network_floor.png)

![Point lookup](charts/lookup.png)

![Filtered lookup](charts/filtered.png)

![Aggregation](charts/agg.png)
"""

    headers = ["Metric"] + cols
    return f"""
{status}

### Data loading

{_table(headers, ingest_rows)}

Load method per platform is listed in the methodology section. Node and relationship
counts after load:

{_table(["Platform", "Nodes", "Relationships"], count_rows)}

### Network floor (`RETURN 1`)

This is client-observed latency for the cheapest possible query. On localhost it is
engine+driver overhead. On CognoDB Cloud it is dominated by WAN RTT. Subtracting it
from other latencies is an estimate of engine time, not a measurement of it.

{_table(headers, floor_rows)}

### Traversals, lookups, aggregations — warm

Warm-up queries are discarded from this table (they are in the cold table below).
Each cell is milliseconds unless noted. `—` means the run produced no successful samples.

{_table(headers, warm_rows)}

### Same queries — cold / first-batch

First {results[present[0]]["warmup"] if present else 25} iterations after connect+load, before the warm window.

{_table(headers, cold_rows)}

### Mixed concurrent read/write

80% 1-hop reads, 20% `SET p.touched = $ts` writes. Duration is 20 s per concurrency
level (5 s in `--quick` smoke runs).

{_table(headers, mixed_rows)}

### Footprint

{_table(headers, foot_rows)}

### Indexes created

{_table(["Platform", "Indexes / constraints"], index_rows)}

### Harness-recorded caveats

{chr(10).join(caveat_lines)}
{charts}
""".strip()


def write_report() -> Path:
    results = _load()
    body = render(results)
    summary = RESULTS_DIR / "SUMMARY.md"
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    summary.write_text(body + "\n")

    readme = ROOT / "README.md"
    text = readme.read_text() if readme.exists() else ""
    if MARKER_START in text and MARKER_END in text:
        pre, rest = text.split(MARKER_START, 1)
        _, post = rest.split(MARKER_END, 1)
        readme.write_text(pre + MARKER_START + "\n\n" + body + "\n\n" + MARKER_END + post)
        print(f"updated {readme}")
    else:
        print("README markers missing — wrote results/SUMMARY.md only")
    print(f"wrote {summary}")
    return summary
