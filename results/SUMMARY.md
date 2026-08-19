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
