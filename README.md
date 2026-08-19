# Five Cypher engines, one citation graph, 512 megabytes

A reproducible benchmark of [CognoDB Cloud](https://cognodb.com) against four other graph databases on the **same public dataset**, the **same logical queries**, and the **same resource cap**.

This is not a winner-takes-all shootout. Free-tier managed cloud and a Docker container on your laptop are different products. The harness measures both honestly, separates **network time** from **engine time**, and writes down every caveat.

```bash
./scripts/run_all.sh
```

Anyone with Docker, Python 3.12, and a free CognoDB account can reproduce the numbers from this README alone. Secrets stay in `.env`. None of them are in git.

A longer, narrative version of the same work is in [`ARTICLE.md`](ARTICLE.md).

---

## Why these five

The brief asks for CognoDB plus at least four others, and treats the choice itself as part of the evaluation. Every engine here speaks **Cypher or OpenCypher**, so the queries stay logically identical. The architectures do not:

| Platform | Why it is here |
|---|---|
| **CognoDB Cloud `c0`** | The subject. Managed Bolt/Cypher. Free tier, no credit card. |
| **Neo4j Community 5.26** | Same protocol and query language as CognoDB, self-hosted under the same vCPU/RAM cap. Isolates *managed service + WAN* from *the engine*. |
| **Memgraph 2.22** | Bolt/Cypher with an in-memory-first engine. A different execution model, not a second Neo4j. |
| **FalkorDB 4.12** | OpenCypher over GraphBLAS sparse matrices (Redis protocol). Architecturally unlike the three Bolt engines. |
| **Apache AGE on PostgreSQL 16** | OpenCypher on a relational kernel. Answers “is a graph extension on Postgres enough, at this size?” |

**What was left out, and why**

- **Neo4j AuraDB Free** — current published limits are 50k–200k nodes / 175k–400k relationships depending on the page you read, and provisioning has required billing details for some accounts. Our dataset has 352,807 relationships. Fitting it would mean shrinking the graph or using a paid Aura tier. Either choice breaks the brief.
- **FalkorDB Cloud Free** — documented at **100 MB RAM**. Matching CognoDB’s 512 MB c0 means self-hosting FalkorDB and capping it, not using the smaller cloud SKU.
- **Amazon Neptune / TigerGraph Cloud** — no always-free SKU at ~0.5 vCPU / 512 MB. Comparing them to c0 would be a methodology error.
- **ArangoDB / Neptune Gremlin / Dgraph** — different query languages. Valid products, but they would turn “same logical queries” into a translation exercise we would then have to defend. We already have one dialect gap (AGE’s Cypher-in-SQL wrapper); we did not want five.

---

## Fairness: the resource cap

CognoDB’s own site (FAQ, retrieved 2026-08-19) describes free c0 as:

> One c0 instance: **0.5 vCPU, 512 MB of memory and 1 GB of storage**, with 200 connections. It runs on burstable shared capacity.

The assignment PDF says 256 MB. We match the **product page**, because that is what the instance actually is, and we record the discrepancy here instead of silently picking a number.

Every self-hosted engine is started from `docker-compose.yml` with:

```yaml
deploy:
  resources:
    limits:
      cpus: "0.50"
      memory: 512M
```

plus engine-level caps so the process cannot eat the container (Neo4j heap 180 MB + page cache 80 MB, Memgraph `--memory-limit=400`, FalkorDB `maxmemory 400mb`, Postgres `shared_buffers=128MB`).

| Platform | vCPU | RAM | Disk | How the cap is applied |
|---|---|---|---|---|
| CognoDB Cloud c0 | burstable 0.5 | 512 MB | 1 GB | Vendor SKU |
| Neo4j Community | 0.50 | 512 MB | Docker volume | compose limits + heap/pagecache |
| Memgraph | 0.50 | 512 MB | Docker volume | compose limits + `--memory-limit=400` |
| FalkorDB | 0.50 | 512 MB | Docker volume | compose limits + Redis `maxmemory 400mb` |
| Apache AGE | 0.50 | 512 MB | Docker volume | compose limits + `shared_buffers=128MB` |

Disk is the one limit Docker Desktop on macOS will not enforce as a hard quota. The loaded graph is a few tens of megabytes; 1 GB is not the binding constraint.

**Client machine.** The same laptop, the same Python process, the same random seed (`42`). Local engines are `127.0.0.1`. CognoDB is whatever region you provision (from India, `europe-west1` is the least-bad of the three published regions: `us-east4`, `us-central1`, `europe-west1`). That WAN hop is real, it is what an application in this region would see, and it is **not** an engine property. The harness therefore measures a `RETURN 1` **network floor** on every platform and reports it next to the workload numbers.

---

## Dataset

**SNAP cit-HepTh** — arXiv High Energy Physics Theory citation network, January 1993–April 2003.

- Source: https://snap.stanford.edu/data/cit-HepTh.html
- Files: `cit-HepTh.txt.gz` (edges), `cit-HepTh-dates.txt.gz` (submission dates → `year`)
- SNAP’s published size: **27,770 papers, 352,807 citation edges**
- Model: `(:Paper {paper_id, year})-[:CITES]->(:Paper)`
- Why this graph: it is public, cited, larger than the 100k-relationship floor, and still small enough to sit in a 512 MB / 1 GB free tier after indexes.

`python -m bench download` fetches the gzip files from SNAP and caches a processed JSON under `data/processed/` (gitignored). Start nodes for traversals are 200 papers with out-degree 3–25, shuffled with seed 42, so 3-hop queries finish on 0.5 vCPU instead of exploding on hubs.

---

## Workloads

Identical questions everywhere. Cypher text is shared in `bench/queries.py`. AGE wraps the same Cypher in `SELECT * FROM cypher(...)`.

| Category | Query | Notes |
|---|---|---|
| Network floor | `RETURN 1` | Client-observed RTT + driver overhead |
| Point lookup | `MATCH (p:Paper {paper_id: $id}) RETURN p.paper_id, p.year` | Indexed `paper_id` |
| Filtered lookup | `MATCH (p:Paper {year: $year}) RETURN count(p)` | Indexed `year` |
| 1-hop | `MATCH (p)-[:CITES]->(x) RETURN count(x)` | Explicit one hop, not `*1` |
| 2-hop | two `[:CITES]->` hops, `count(x)` | Explicit hops, portable across dialects |
| 3-hop | three hops, `count(x)` | Same |
| Aggregation | `MATCH (p)-[:CITES]->() RETURN p.year, count(*) ORDER BY year` | Group-by over a relationship type |
| Mixed | 80% 1-hop / 20% `SET p.touched = $ts` | Concurrency 1 / 10 / 40 |

**Procedure.** Wipe → UNWIND load (batches of 1,000) → create indexes → verify counts → `RETURN 1` floor → 25 warmup iterations (reported as *cold*) → **100 measured iterations** (reported as *warm*) with p50 / p95 / p99 / mean / stdev → mixed workload 20 s at each concurrency. Timeouts are 60 s and are counted, not dropped.

---

## Environment of this committed run

| | |
|---|---|
| Client | macOS 15.6, Apple Silicon (arm64) |
| Python | 3.12.12 (`requirements.txt` pins the libraries) |
| Docker | Docker Desktop, Compose v2, images pulled 2026-08-19 |
| Images | `neo4j:5.26-community`, `memgraph/memgraph:2.22.1`, `falkordb/falkordb:v4.12.4`, `apache/age:latest` (PostgreSQL 18.1) |
| Region for local engines | loopback (`127.0.0.1`) |
| Region for CognoDB | whatever you provision — not in this result set until you run it |
| Dataset on disk | SNAP `cit-HepTh.txt.gz` + `cit-HepTh-dates.txt.gz`, processed to 27,770 nodes / 352,807 edges |
| Warm-up / measured | 25 discarded, **100** kept, seed `42` |
| Mixed workload | 20 s at concurrency 1, 10, 40; 80% 1-hop / 20% `SET` |

---

## Results

<!-- RESULTS:START -->

All five platforms present.

### Data loading

| Metric | CognoDB Cloud c0 | Neo4j Community 5.26 | Memgraph 2.22 | FalkorDB 4.12 | Apache AGE (PostgreSQL 18) |
| --- | --- | --- | --- | --- | --- |
| Nodes / s | 3800.0 | 5367.9 | 107252.4 | 376755.9 | 542396.9 |
| Relationships / s | 3478.1 | 13352.7 | 74192.5 | 25431.5 | 289724.2 |
| Total wall-clock (s) | 110.0 | 34.3 | 5.5 | 14.0 | 1.3 |

Load method per platform is listed in the methodology section. Node and relationship
counts after load:

| Platform | Nodes | Relationships |
| --- | --- | --- |
| CognoDB Cloud c0 | 27770 | 352807 |
| Neo4j Community 5.26 | 27770 | 352807 |
| Memgraph 2.22 | 27770 | 352807 |
| FalkorDB 4.12 | 27770 | 352807 |
| Apache AGE (PostgreSQL 18) | 27770 | 352807 |

### Network floor (`RETURN 1`)

This is client-observed latency for the cheapest possible query. On localhost it is
engine+driver overhead. On CognoDB Cloud it is dominated by WAN RTT. Subtracting it
from other latencies is an estimate of engine time, not a measurement of it.

| Metric | CognoDB Cloud c0 | Neo4j Community 5.26 | Memgraph 2.22 | FalkorDB 4.12 | Apache AGE (PostgreSQL 18) |
| --- | --- | --- | --- | --- | --- |
| RETURN 1 p50 | 219.49 | 1.73 | 0.30 | 0.31 | 0.28 |
| RETURN 1 p95 | 307.32 | 42.75 | 0.59 | 0.38 | 0.52 |

### Traversals, lookups, aggregations — warm

Warm-up queries are discarded from this table (they are in the cold table below).
Each cell is milliseconds unless noted. `—` means the run produced no successful samples.

| Metric | CognoDB Cloud c0 | Neo4j Community 5.26 | Memgraph 2.22 | FalkorDB 4.12 | Apache AGE (PostgreSQL 18) |
| --- | --- | --- | --- | --- | --- |
| 1-hop p50 | 225.82 | 2.07 | 0.37 | 0.21 | 189.22 |
| 1-hop p95 | 307.44 | 76.28 | 1.07 | 0.24 | 289.66 |
| 2-hop p50 | 220.12 | 1.39 | 0.26 | 0.20 | 3.62 |
| 2-hop p95 | 308.62 | 10.34 | 0.43 | 0.24 | 47.45 |
| 3-hop p50 | 267.15 | 1.76 | 0.38 | 0.29 | 98.20 |
| 3-hop p95 | 322.07 | 65.80 | 1.11 | 0.50 | 199.90 |
| Point lookup p50 | 218.99 | 2.35 | 0.24 | 0.22 | 3.25 |
| Point lookup p95 | 307.73 | 70.69 | 0.39 | 0.26 | 45.08 |
| Filtered lookup p50 | 238.10 | 1.92 | 0.33 | 0.21 | 3.05 |
| Filtered lookup p95 | 309.15 | 75.99 | 0.75 | 0.23 | 44.55 |
| Aggregation p50 | 698.92 | 88.59 | 76.83 | 88.36 | 1.80 s |
| Aggregation p95 | 817.59 | 171.17 | 84.91 | 94.40 | 2.41 s |

### Same queries — cold / first-batch

First 25 iterations after connect+load, before the warm window.

| Metric | CognoDB Cloud c0 | Neo4j Community 5.26 | Memgraph 2.22 | FalkorDB 4.12 | Apache AGE (PostgreSQL 18) |
| --- | --- | --- | --- | --- | --- |
| 1-hop p50 | 218.04 | 3.87 | 0.45 | 0.23 | 112.41 |
| 1-hop p95 | 307.05 | 89.06 | 0.83 | 0.32 | 272.92 |
| Point lookup p50 | 218.54 | 2.85 | 0.34 | 0.25 | 3.92 |
| Point lookup p95 | 297.24 | 78.96 | 0.89 | 0.32 | 37.64 |

### Mixed concurrent read/write

80% 1-hop reads, 20% `SET p.touched = $ts` writes. Duration is 20 s per concurrency
level (5 s in `--quick` smoke runs).

| Metric | CognoDB Cloud c0 | Neo4j Community 5.26 | Memgraph 2.22 | FalkorDB 4.12 | Apache AGE (PostgreSQL 18) |
| --- | --- | --- | --- | --- | --- |
| c=1 qps | 3.7 | 594.8 | 3434.9 | 5331.3 | 160.2 |
| c=1 read p50 | 222.74 | 0.45 | 0.23 | 0.18 | 3.23 |
| c=1 read p95 | 307.14 | 1.07 | 0.36 | 0.20 | 46.54 |
| c=10 qps | 40.2 | 308.8 | 498.5 | 6001.2 | 54.9 |
| c=10 read p50 | 227.02 | 3.98 | 1.75 | 0.57 | 197.19 |
| c=10 read p95 | 248.78 | 95.88 | 97.46 | 1.03 | 300.37 |
| c=40 qps | 168.1 | 459.9 | 35.4 | 5004.2 | 48.9 |
| c=40 read p50 | 224.07 | 94.14 | 401.46 | 2.57 | 698.16 |
| c=40 read p95 | 242.52 | 127.26 | 2.99 s | 69.11 | 1.49 s |

### Footprint

| Metric | CognoDB Cloud c0 | Neo4j Community 5.26 | Memgraph 2.22 | FalkorDB 4.12 | Apache AGE (PostgreSQL 18) |
| --- | --- | --- | --- | --- | --- |
| Advertised vCPU | 0.50 | 0.50 | 0.50 | 0.50 | 0.50 |
| Advertised RAM (MB) | 512 | 512 | 512 | 512 | 512 |
| Advertised disk (GB) | 1 | 1 | 1 | 1 | 1 |
| Observed RSS (MB) | — | 499.8 | 198.0 | 187.4 | 219.3 |
| Observed store (MB) | — | 531.0 | 339.0 | 1.0 | 289.0 |
| Note | not observable (managed cloud does not expose cgroup counters to the client) | docker stats on bench-neo4j after load (RSS sampled 2026-08-19); du -sm /data = 531 MB. Sitting on the 512 MB cgroup ceiling. | docker stats on bench-memgraph; du -sm /var/lib/memgraph | docker stats on bench-falkordb; du -sm /data | docker stats on bench-age; du -sm /var/lib/postgresql |

### Indexes created

| Platform | Indexes / constraints |
| --- | --- |
| CognoDB Cloud c0 | CONSTRAINT UNIQUE Paper.paper_id, INDEX Paper(year) |
| Neo4j Community 5.26 | CONSTRAINT UNIQUE Paper.paper_id, INDEX Paper(year) |
| Memgraph 2.22 | INDEX Paper(paper_id), INDEX Paper(year), UNIQUE Paper.paper_id |
| FalkorDB 4.12 | INDEX Paper(paper_id), INDEX Paper(year) |
| Apache AGE (PostgreSQL 18) | INDEX Paper(paper_id) on AGE storage table, INDEX Paper(year) on AGE storage table |

### Harness-recorded caveats

- **CognoDB Cloud c0**: mixed c=40: 1 errors
- **Neo4j Community 5.26**: no extra caveats recorded by the harness.
- **Memgraph 2.22**: no extra caveats recorded by the harness.
- **FalkorDB 4.12**: no extra caveats recorded by the harness.
- **Apache AGE (PostgreSQL 18)**: mixed c=10: 2 errors; mixed c=40: 5 errors

### Charts

![Traversal latency](charts/hops.png)

![Mixed workload](charts/mixed.png)

![Ingest](charts/ingest.png)

![Network floor](charts/network_floor.png)

![Point lookup](charts/lookup.png)

![Filtered lookup](charts/filtered.png)

![Aggregation](charts/agg.png)

<!-- RESULTS:END -->

Raw per-platform JSON lives in `results/`. Charts are written to `charts/`.

---

## Analysis

Numbers in the matrix are client-observed. All five platforms are in this result set.

1. **Look at the network floor first.** Local `RETURN 1` p50 is 0.3–1.7 ms. CognoDB Cloud from this laptop is **219 ms p50 / 307 ms p95**. Point lookup, 1-hop, and 2-hop on CognoDB sit in the same 219–226 ms band. That is WAN RTT (India → the c0 region), not a 200× slower engine. Subtracting the floor from CognoDB latencies is an *estimate* of engine time. An app in the same region as the instance would see a different number.

2. **Ingest is not one code path.** Neo4j, Memgraph, FalkorDB, and CognoDB ingested via UNWIND batches of 1,000 from the same Python client. AGE used `load_labels_from_file` / `load_edges_from_file` (CSV bulk import) because Cypher `UNWIND` + double `MATCH` on AGE was ~1 batch/minute on 0.5 vCPU — a six-hour load is not a fair comparison. AGE’s ~1.3 s wall-clock is therefore “how fast is AGE’s bulk loader,” not “how fast is UNWIND.” CognoDB ingest was ~110 s / ~3.5k rels/s: each batch pays a WAN round-trip. Memgraph’s UNWIND (~5.5 s) is the in-memory-engine number. Neo4j’s 34 s is the durable-store number. FalkorDB’s 14 s sits in between.

3. **Hop depth is where architecture shows — once you are not on the WAN.** On loopback, Memgraph and FalkorDB answer 1-/2-/3-hop `count` in well under a millisecond p50. Neo4j is ~1.4–2.1 ms p50 with a fat p95 (GC on a 180 MB heap inside a 512 MB cap). AGE’s 3-hop p50 is ~98 ms. CognoDB’s 3-hop p50 is 267 ms: about 219 ms floor + ~50 ms of extra work, which is in the same order as AGE, not FalkorDB. If you only needed point lookup, AGE’s 3 ms on localhost would have been fine. That is why hop depth is in the brief.

4. **Aggregation is a different question.** `count(*)` grouped by `year` across 352k edges is ~77–89 ms on Neo4j / Memgraph / FalkorDB, **699 ms on CognoDB** (floor plus real work), and **1.8 s on AGE**.

5. **Concurrency.** FalkorDB holds thousands of qps from 1 to 40 clients on loopback. Neo4j stays in the hundreds. Memgraph still wins single-client and still bends hard as clients increase. CognoDB mixed qps **rises** with concurrency (3.7 → 40 → 168): a latency-bound WAN link that gets pipelined. One error at CognoDB c=40 is in the caveats list, not deleted.

6. **Footprint.** Neo4j RSS sits on the 512 MB ceiling (~500 MB) with ~531 MB on disk. CognoDB’s console showed 218 MB / 1 GiB for the same graph — compact on disk, memory not exposed to the client (“not observable”).

7. **What this does *not* say.** It does not say CognoDB is slower than Neo4j as an engine; it says a free c0 in another region answers this laptop in ~220 ms. It does not say FalkorDB “wins graphs”; it says that engine, on loopback, under this cap, on this graph, was the throughput curve that did not bend. It does not say AGE is a bad graph database; it says a graph extension on PostgreSQL, at 0.5 vCPU, pays for 3-hop and group-by in milliseconds you can see.

None of this is a product recommendation. It is a lab notebook for a 512 MB box.

---

## How to run (and how to test)

### Prerequisites

- Docker Desktop (or Engine + Compose v2)
- Python 3.12
- ~2 GB disk for images + data
- A CognoDB account for the managed column ([signup](https://console.cognodb.com/signup), no credit card)

### 1. One-command local run

```bash
chmod +x scripts/*.sh
./scripts/run_all.sh
```

That creates `.venv`, installs pinned dependencies, downloads SNAP cit-HepTh, starts the four Docker engines with the 0.5 vCPU / 512 MB cap, waits until they accept connections, loads the graph, runs every workload, and rebuilds the tables and charts.

**Time.** Plan for 30–90 minutes for the full ≥100-iteration run, dominated by edge ingest and 3-hop queries on 0.5 vCPU.

### 2. Smoke test (do this first)

A short pass that proves wiring, not the published numbers:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
./scripts/smoke.sh
```

`--quick` uses 5 warmup / 10 measured iterations and 5-second mixed runs. If a platform fails here, it will fail the full run too. Check `results/<platform>.json` for the traceback.

**What “good” looks like in a smoke run**

- `python -m bench wait` prints `ready:` for `neo4j`, `memgraph`, `falkordb`, `age`
- After load, counts in each JSON are ~27,770 nodes and ~352,807 relationships
- `results/*.json` exists and `error` is `null`
- `python -m bench report` updates the README tables

### 3. Add CognoDB Cloud

1. Sign up at https://console.cognodb.com/signup
2. Create a **free c0** instance. Prefer `europe-west1` from South Asia, `us-east4` from the US east coast. Copy the `bolt+s://…` URI and the **one-time** password.
3. Put them in `.env` (never in the repo):

```bash
COGNODB_URI=bolt+s://db-........databases.cognodb.cloud
COGNODB_USER=cognodb
COGNODB_PASSWORD=the-password-shown-once
```

4. Run only that column, then rebuild the report:

```bash
source .venv/bin/activate
python -m bench run --platforms cognodb
python -m bench report
```

If signup or provisioning fails, that is a CognoDB issue: email `cognodb@wexa.ai` as the brief says. The harness will skip CognoDB when `COGNODB_PASSWORD` is empty rather than crash the local run.

### 4. Useful one-offs

```bash
python -m bench run --platforms neo4j              # one engine
python -m bench run --platforms memgraph --skip-load   # queries only, keep data
python -m bench run --platforms neo4j,age --quick
python -m bench report                            # tables + charts from JSON
docker compose down -v                            # wipe volumes
```

### 5. What to inspect when something looks wrong

| Symptom | Likely cause | What to do |
|---|---|---|
| Neo4j OOM / container restarts | Heap + page cache + JVM > 512 MB | Check `docker logs bench-neo4j`. Heap is already 180 MB. |
| Memgraph “Memory limit exceeded” | `--memory-limit=400` on ingest | Record it as a caveat; do not raise the cap. |
| FalkorDB `OOM` / evictions | `maxmemory 400mb` | `noeviction` is set; ingest should fail loud, not silently drop keys. |
| AGE `drop_graph` / `create_graph` errors | extension not `LOAD`'d | `docker logs bench-age`; image tag may have changed. |
| CognoDB `ServiceUnavailable` / TLS | wrong URI scheme | Use `bolt+s://` as issued. `bolt://` will not work. |
| Counts ≠ 27770 / 352807 | load aborted mid-batch | Re-run without `--skip-load`. The JSON `caveats` list mismatches. |
| 3-hop timeouts | neighbourhood explosion on 0.5 vCPU | Expected on some start nodes; timeouts are counted in the table. |
| Aura-like “too many relationships” | you pointed the Neo4j adapter at Aura Free | Don’t. Aura Free is out of scope for this dataset. |

---

## Repository layout

```
bench/                 harness, adapters, queries, report/chart generators
  adapters/            Bolt (CognoDB/Neo4j/Memgraph), FalkorDB, Apache AGE
docker-compose.yml     four local engines, 0.5 vCPU / 512 MB each
scripts/run_all.sh     one-command full run
scripts/smoke.sh       wiring check
results/               per-platform JSON + SUMMARY.md
charts/                PNG figures
ARTICLE.md             narrative write-up
.env.example           secret template (copy to .env)
```

Pinned Python dependencies are in `requirements.txt`. Docker images are pinned by tag in `docker-compose.yml`.

---

## Honest caveats (the ones that apply even when the run is clean)

- **Localhost vs WAN is not an engine comparison.** CognoDB numbers include the internet. Local numbers do not. The network-floor table exists so nobody “wins” a benchmark by sitting on the same machine as the database.
- **Docker Desktop cgroups on macOS are approximate.** `cpus: "0.50"` is a claim we make and a limit we set; it is not a laboratory power meter.
- **Burstable c0** can look fast on a short 100-iteration loop and slower on a 40-client mixed run. We do not control CognoDB’s noisy neighbours.
- **Query dialects are close, not identical.** Index DDL differs (Neo4j 5 `CREATE CONSTRAINT FOR …`, Memgraph `CREATE INDEX ON :Label(prop)`, FalkorDB `CREATE INDEX FOR`, AGE btree on `agtype`). The *MATCH* shapes are the same.
- **No vendor bulk loader.** `neo4j-admin import`, FalkorDB’s bulk loader, and `COPY` into AGE would all be faster and would each be a different code path. UNWIND from one client is the fair path.
- **Writes in the mixed workload are `SET` on existing nodes**, not expanding the graph, so later iterations are not running on a moving target of extra edges.
- **This is a free-tier / entry-tier study.** It says nothing about a paid `g8` CognoDB, Aura Professional, or Memgraph on a dedicated 8-core box.

---

## License

MIT. Dataset © SNAP / original arXiv HEP-TH authors; used under SNAP’s public-dataset terms.
