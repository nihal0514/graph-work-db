Missing from this result set: CognoDB Cloud c0. Re-run those keys to fill the column.

### Data loading

| Metric | CognoDB Cloud c0 | Neo4j Community 5.26 | Memgraph 2.22 | FalkorDB 4.12 | Apache AGE (PostgreSQL 18) |
| --- | --- | --- | --- | --- | --- |
| Nodes / s | not run | 5367.9 | 122491.5 | 434136.3 | 357264.8 |
| Relationships / s | not run | 13352.7 | 132109.8 | 25160.5 | 255894.6 |
| Total wall-clock (s) | not run | 34.3 | 3.4 | 14.1 | 1.5 |

Load method per platform is listed in the methodology section. Node and relationship
counts after load:

| Platform | Nodes | Relationships |
| --- | --- | --- |
| CognoDB Cloud c0 | not run | not run |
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
| RETURN 1 p50 | not run | 0.96 | 0.34 | 0.28 | 0.35 |
| RETURN 1 p95 | not run | 40.82 | 0.79 | 0.35 | 0.70 |

### Traversals, lookups, aggregations — warm

Warm-up queries are discarded from this table (they are in the cold table below).
Each cell is milliseconds unless noted. `—` means the run produced no successful samples.

| Metric | CognoDB Cloud c0 | Neo4j Community 5.26 | Memgraph 2.22 | FalkorDB 4.12 | Apache AGE (PostgreSQL 18) |
| --- | --- | --- | --- | --- | --- |
| 1-hop p50 | not run | 0.55 | 0.24 | 0.20 | 3.05 |
| 1-hop p95 | not run | 0.86 | 0.33 | 0.27 | 45.51 |
| 2-hop p50 | not run | 0.70 | 0.25 | 0.20 | 3.30 |
| 2-hop p95 | not run | 2.75 | 0.30 | 0.26 | 46.88 |
| 3-hop p50 | not run | 1.03 | 0.34 | 0.25 | 98.99 |
| 3-hop p95 | not run | 8.31 | 1.14 | 0.48 | 192.25 |
| Point lookup p50 | not run | 0.81 | 0.25 | 0.25 | 2.86 |
| Point lookup p95 | not run | 28.66 | 0.34 | 0.30 | 5.67 |
| Filtered lookup p50 | not run | 0.69 | 0.24 | 0.20 | 2.61 |
| Filtered lookup p95 | not run | 1.07 | 0.30 | 0.24 | 6.83 |
| Aggregation p50 | not run | 86.37 | 74.26 | 88.29 | 2.10 s |
| Aggregation p95 | not run | 188.45 | 82.80 | 93.98 | 2.69 s |

### Same queries — cold / first-batch

First 25 iterations after connect+load, before the warm window.

| Metric | CognoDB Cloud c0 | Neo4j Community 5.26 | Memgraph 2.22 | FalkorDB 4.12 | Apache AGE (PostgreSQL 18) |
| --- | --- | --- | --- | --- | --- |
| 1-hop p50 | not run | 0.60 | 0.23 | 0.24 | 2.91 |
| 1-hop p95 | not run | 0.96 | 0.34 | 0.37 | 3.34 |
| Point lookup p50 | not run | 1.18 | 0.34 | 0.29 | 3.51 |
| Point lookup p95 | not run | 8.26 | 0.51 | 0.51 | 35.01 |

### Mixed concurrent read/write

80% 1-hop reads, 20% `SET p.touched = $ts` writes. Duration is 20 s per concurrency
level (5 s in `--quick` smoke runs).

| Metric | CognoDB Cloud c0 | Neo4j Community 5.26 | Memgraph 2.22 | FalkorDB 4.12 | Apache AGE (PostgreSQL 18) |
| --- | --- | --- | --- | --- | --- |
| c=1 qps | — | 1263.4 | 3985.7 | 5141.6 | 144.1 |
| c=1 read p50 | — | 0.30 | 0.23 | 0.19 | 3.17 |
| c=1 read p95 | — | 0.69 | 0.30 | 0.21 | 46.85 |
| c=10 qps | — | 1361.8 | 348.3 | 5862.5 | 55.0 |
| c=10 read p50 | — | 2.02 | 2.29 | 0.56 | 196.66 |
| c=10 read p95 | — | 63.26 | 134.62 | 1.04 | 298.47 |
| c=40 qps | — | 1040.5 | 43.5 | 4540.7 | 49.5 |
| c=40 read p50 | — | 10.68 | 403.58 | 2.68 | 597.25 |
| c=40 read p95 | — | 101.93 | 1.10 s | 70.93 | 1.50 s |

### Footprint

| Metric | CognoDB Cloud c0 | Neo4j Community 5.26 | Memgraph 2.22 | FalkorDB 4.12 | Apache AGE (PostgreSQL 18) |
| --- | --- | --- | --- | --- | --- |
| Advertised vCPU | 0.50 | 0.50 | 0.50 | 0.50 | 0.50 |
| Advertised RAM (MB) | 512 | 512 | 512 | 512 | 512 |
| Advertised disk (GB) | 1 | 1 | 1 | 1 | 1 |
| Observed RSS (MB) | not run | 499.8 | 145.7 | 109.5 | 85.3 |
| Observed store (MB) | not run | 531.0 | 399.0 | 1.0 | 177.0 |
| Note | not run | docker stats on bench-neo4j; du -sm /data | docker stats on bench-memgraph; du -sm /var/lib/memgraph | docker stats on bench-falkordb; du -sm /data | docker stats on bench-age; du -sm /var/lib/postgresql |

### Indexes created

| Platform | Indexes / constraints |
| --- | --- |
| CognoDB Cloud c0 | not run |
| Neo4j Community 5.26 | CONSTRAINT UNIQUE Paper.paper_id, INDEX Paper(year) |
| Memgraph 2.22 | INDEX Paper(paper_id), INDEX Paper(year), UNIQUE Paper.paper_id |
| FalkorDB 4.12 | INDEX Paper(paper_id), INDEX Paper(year) |
| Apache AGE (PostgreSQL 18) | INDEX Paper(paper_id) on AGE storage table, INDEX Paper(year) on AGE storage table |

### Harness-recorded caveats

- **CognoDB Cloud c0**: not run in this result set.
- **Neo4j Community 5.26**: no extra caveats recorded by the harness.
- **Memgraph 2.22**: mixed c=40: 1 errors
- **FalkorDB 4.12**: no extra caveats recorded by the harness.
- **Apache AGE (PostgreSQL 18)**: mixed c=10: 3 errors; mixed c=40: 10 errors

### Charts

![Traversal latency](charts/hops.png)

![Mixed workload](charts/mixed.png)

![Ingest](charts/ingest.png)

![Network floor](charts/network_floor.png)

![Point lookup](charts/lookup.png)

![Filtered lookup](charts/filtered.png)

![Aggregation](charts/agg.png)
