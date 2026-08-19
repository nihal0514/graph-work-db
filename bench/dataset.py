from __future__ import annotations

import gzip
import json
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from bench.settings import (
    DATES_URL,
    EDGES_URL,
    PROCESSED_DIR,
    RAW_DIR,
    SNAP_EDGES,
    START_NODE_SAMPLE,
    SEED,
)


@dataclass
class GraphData:
    nodes: list[dict]  # {paper_id: str, year: int}
    edges: list[dict]  # {src: str, dst: str}
    start_ids: list[str]
    years: list[int]
    n_nodes: int = 0
    n_edges: int = 0

    def __post_init__(self) -> None:
        self.n_nodes = len(self.nodes)
        self.n_edges = len(self.edges)


def _download(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    print(f"  downloading {url}")
    req = urllib.request.Request(url, headers={"User-Agent": "graph-bench/1.0"})
    with urllib.request.urlopen(req, timeout=120) as resp, dest.open("wb") as fh:
        while True:
            chunk = resp.read(1 << 16)
            if not chunk:
                break
            fh.write(chunk)
    return dest


def _read_gz_lines(path: Path):
    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            yield line


def download() -> tuple[Path, Path]:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    edges = _download(EDGES_URL, RAW_DIR / "cit-HepTh.txt.gz")
    dates = _download(DATES_URL, RAW_DIR / "cit-HepTh-dates.txt.gz")
    return edges, dates


def build(force: bool = False) -> GraphData:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    cache = PROCESSED_DIR / "hepth.json"
    if cache.exists() and not force:
        payload = json.loads(cache.read_text())
        data = GraphData(
            nodes=payload["nodes"],
            edges=payload["edges"],
            start_ids=payload["start_ids"],
            years=payload["years"],
        )
        if not (PROCESSED_DIR / "age_nodes.csv").exists():
            _write_age_csv(data)
        print(f"  cached graph: {data.n_nodes} nodes, {data.n_edges} edges")
        return data

    edges_path, dates_path = download()

    year_by_id: dict[str, int] = {}
    for line in _read_gz_lines(dates_path):
        parts = line.split()
        if len(parts) < 2:
            continue
        paper_id, date = parts[0], parts[1]
        try:
            year_by_id[paper_id] = int(date.split("-")[0])
        except ValueError:
            continue

    edges: list[dict] = []
    ids: set[str] = set()
    for line in _read_gz_lines(edges_path):
        parts = line.split()
        if len(parts) < 2:
            continue
        src, dst = parts[0], parts[1]
        edges.append({"src": src, "dst": dst})
        ids.add(src)
        ids.add(dst)

    nodes = [
        {"paper_id": pid, "year": year_by_id.get(pid, 0)}
        for pid in sorted(ids)
    ]

    # Out-degree for sampling start nodes that actually traverse.
    out_deg: dict[str, int] = {}
    for e in edges:
        out_deg[e["src"]] = out_deg.get(e["src"], 0) + 1

    # Prefer papers with a useful but bounded neighbourhood so 3-hop
    # queries finish on a 0.5 vCPU box instead of exploding.
    candidates = [pid for pid, d in out_deg.items() if 3 <= d <= 25]
    candidates.sort()
    rng = _lcg(SEED)
    rng.shuffle(candidates)
    start_ids = candidates[:START_NODE_SAMPLE]

    years = sorted({n["year"] for n in nodes if n["year"] > 0})

    data = GraphData(nodes=nodes, edges=edges, start_ids=start_ids, years=years)
    cache.write_text(
        json.dumps(
            {
                "nodes": data.nodes,
                "edges": data.edges,
                "start_ids": data.start_ids,
                "years": data.years,
            }
        )
    )
    _write_age_csv(data)
    print(
        f"  built graph: {data.n_nodes} nodes, {data.n_edges} edges "
        f"(SNAP lists {SNAP_EDGES} edges; extras come from nodes that only appear in the dates file)"
    )
    return data


def _write_age_csv(data: GraphData) -> None:
    """CSV files for Apache AGE load_labels_from_file / load_edges_from_file."""
    import csv

    id_map = {n["paper_id"]: i + 1 for i, n in enumerate(data.nodes)}
    nodes_path = PROCESSED_DIR / "age_nodes.csv"
    edges_path = PROCESSED_DIR / "age_edges.csv"
    with nodes_path.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "paper_id", "year"])
        for n in data.nodes:
            w.writerow([id_map[n["paper_id"]], n["paper_id"], n["year"]])
    with edges_path.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["start_id", "start_vertex_type", "end_id", "end_vertex_type", "properties"])
        for e in data.edges:
            w.writerow([id_map[e["src"]], "Paper", id_map[e["dst"]], "Paper", "{}"])



class _lcg:
    """Tiny deterministic RNG so we don't depend on random.Random pickle/state."""

    def __init__(self, seed: int) -> None:
        self.state = seed & 0xFFFFFFFF

    def _next(self) -> int:
        self.state = (1664525 * self.state + 1013904223) & 0xFFFFFFFF
        return self.state

    def shuffle(self, seq: list) -> None:
        n = len(seq)
        for i in range(n - 1, 0, -1):
            j = self._next() % (i + 1)
            seq[i], seq[j] = seq[j], seq[i]
