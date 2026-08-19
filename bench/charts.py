from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

from bench.settings import CHARTS_DIR, RESULTS_DIR

ORDER = ["cognodb", "neo4j", "memgraph", "falkordb", "age"]
COLORS = {
    "cognodb": "#E85D04",
    "neo4j": "#018BFF",
    "memgraph": "#7B2CBF",
    "falkordb": "#D90429",
    "age": "#2A9D8F",
}
LABELS = {
    "cognodb": "CognoDB Cloud",
    "neo4j": "Neo4j Community",
    "memgraph": "Memgraph",
    "falkordb": "FalkorDB",
    "age": "Apache AGE",
}


def _load() -> list[dict]:
    rows = []
    for key in ORDER:
        path = RESULTS_DIR / f"{key}.json"
        if not path.exists():
            continue
        payload = json.loads(path.read_text())
        if payload.get("error") and not payload.get("warm"):
            continue
        rows.append(payload)
    return rows


def _short(display: str) -> str:
    for key, label in LABELS.items():
        if key in display.lower() or display.startswith(label.split()[0]):
            return LABELS.get(key, display)
    return display


def _label(row: dict) -> str:
    return LABELS.get(row["platform"], row.get("display", row["platform"]))


def _color(row: dict) -> str:
    return COLORS.get(row["platform"], "#444")


def _style():
    plt.rcParams.update(
        {
            "font.size": 11,
            "axes.titlesize": 13,
            "axes.titleweight": "semibold",
            "figure.facecolor": "white",
            "axes.facecolor": "#FAFAFA",
            "axes.grid": True,
            "grid.alpha": 0.35,
            "grid.linestyle": "--",
        }
    )


def _save(fig, name: str) -> Path:
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    path = CHARTS_DIR / name
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return path


def chart_ingest(rows: list[dict]) -> None:
    labels, node_r, rel_r, colors = [], [], [], []
    for row in rows:
        ingest = row.get("ingest") or {}
        if not ingest:
            continue
        labels.append(_label(row))
        node_r.append(ingest.get("nodes_per_s") or 0)
        rel_r.append(ingest.get("rels_per_s") or 0)
        colors.append(_color(row))
    if not labels:
        return
    fig, ax = plt.subplots(figsize=(9.5, 4.6))
    x = range(len(labels))
    w = 0.38
    ax.bar([i - w / 2 for i in x], node_r, w, label="nodes / s", color=colors, alpha=0.85)
    ax.bar([i + w / 2 for i in x], rel_r, w, label="relationships / s", color=colors, alpha=0.45)
    ax.set_xticks(list(x), labels, rotation=15, ha="right")
    ax.set_ylabel("throughput")
    ax.set_title("Ingest throughput (UNWIND batches of 1,000)")
    ax.legend()
    ax.set_yscale("log")
    _save(fig, "ingest.png")


def chart_latency(rows: list[dict], metric: str, title: str, filename: str) -> None:
    labels = [_label(r) for r in rows]
    p50 = []
    p95 = []
    for r in rows:
        warm = (r.get("warm") or {}).get(metric) or {}
        p50.append(warm.get("p50_ms") if warm.get("p50_ms") == warm.get("p50_ms") else 0)
        p95.append(warm.get("p95_ms") if warm.get("p95_ms") == warm.get("p95_ms") else 0)
    fig, ax = plt.subplots(figsize=(9.5, 4.6))
    x = range(len(labels))
    w = 0.38
    colors = [_color(r) for r in rows]
    ax.bar([i - w / 2 for i in x], p50, w, label="p50", color=colors, alpha=0.9)
    ax.bar([i + w / 2 for i in x], p95, w, label="p95", color=colors, alpha=0.4)
    ax.set_xticks(list(x), labels, rotation=15, ha="right")
    ax.set_ylabel("latency (ms)")
    ax.set_title(title)
    ax.legend()
    _save(fig, filename)


def chart_hops(rows: list[dict]) -> None:
    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    hops = ["hop1", "hop2", "hop3"]
    x = range(len(hops))
    n = max(len(rows), 1)
    w = 0.8 / n
    for i, row in enumerate(rows):
        ys = []
        for h in hops:
            v = ((row.get("warm") or {}).get(h) or {}).get("p50_ms")
            ys.append(v if isinstance(v, (int, float)) and not math.isnan(v) else 0)
        offset = [xi - 0.4 + w / 2 + i * w for xi in x]
        ax.bar(offset, ys, w, label=_label(row), color=_color(row))
    ax.set_xticks(list(x), ["1-hop", "2-hop", "3-hop"])
    ax.set_ylabel("warm p50 latency (ms)")
    ax.set_title("Traversal latency by hop depth (warm p50)")
    ax.legend(ncols=2, fontsize=9)
    _save(fig, "hops.png")


def chart_mixed(rows: list[dict]) -> None:
    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    for row in rows:
        mixed = row.get("mixed") or []
        if not mixed:
            continue
        xs = [m["concurrency"] for m in mixed]
        ys = [m["qps"] for m in mixed]
        ax.plot(xs, ys, marker="o", label=_label(row), color=_color(row), linewidth=2)
    ax.set_xlabel("client concurrency")
    ax.set_ylabel("sustained queries / second")
    ax.set_title("Mixed workload (80% 1-hop reads / 20% property writes)")
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.legend()
    _save(fig, "mixed.png")


def chart_floor(rows: list[dict]) -> None:
    labels, vals, colors = [], [], []
    for row in rows:
        floor = row.get("network_floor") or {}
        v = floor.get("p50_ms")
        if v is None or (isinstance(v, float) and math.isnan(v)):
            continue
        labels.append(_label(row))
        vals.append(v)
        colors.append(_color(row))
    if not labels:
        return
    fig, ax = plt.subplots(figsize=(9.5, 4.2))
    ax.bar(labels, vals, color=colors)
    ax.set_ylabel("p50 (ms)")
    ax.set_title("Network floor: RETURN 1 (client-observed)")
    plt.xticks(rotation=15, ha="right")
    _save(fig, "network_floor.png")


def write_charts() -> list[Path]:
    _style()
    rows = _load()
    if not rows:
        print("no results/*.json yet — run the benchmark first")
        return []
    chart_ingest(rows)
    chart_hops(rows)
    chart_mixed(rows)
    chart_floor(rows)
    chart_latency(rows, "point_lookup", "Point lookup latency (indexed paper_id)", "lookup.png")
    chart_latency(rows, "filtered_lookup", "Filtered lookup latency (indexed year)", "filtered.png")
    chart_latency(rows, "agg_by_year", "Aggregation latency (count CITES by year)", "agg.png")
    paths = sorted(CHARTS_DIR.glob("*.png"))
    print(f"wrote {len(paths)} charts to {CHARTS_DIR}")
    return paths
