# The 512 MB graph-database bake-off

*How to compare CognoDB Cloud with four other Cypher engines without lying to yourself.*

A graph database vendor that speaks Bolt and Cypher is making a specific promise: *your Neo4j driver already works; point it at us.* That is a testable claim. It is also the kind of claim that dies in the usual way benchmarks die — by comparing a free toy to a paid box, or a laptop Docker daemon to a managed instance a continent away, and then writing a winner on the slide.

This write-up is the opposite of that slide. It is the lab notebook for a 48-hour bake-off of **CognoDB Cloud’s free `c0` instance** against four other engines, all forced onto **0.5 vCPU and 512 MB of RAM**, all loaded with the same public citation graph, all asked the same Cypher questions. The repo is here; the numbers are generated, not typed.

If you only remember one thing: **a latency number without a network floor is a marketing number.**

---

## The temptation

CognoDB publishes a free tier that looks almost too small: burstable half a core, 512 MB, 1 GB of disk, 200 connections, no credit card. The assignment that produced this repo says 256 MB; CognoDB’s own FAQ says 512 MB. We used 512 MB, because that is what the product page advertises, and we wrote the discrepancy down instead of picking the number that made a favourite engine look better.

Four other engines can be squeezed into that box if you are willing to self-host:

- **Neo4j Community** — the baseline. Same driver, same Cypher, your machine.
- **Memgraph** — still Bolt and Cypher, but the working set wants to live in RAM.
- **FalkorDB** — OpenCypher on GraphBLAS matrices, talking Redis protocol.
- **Apache AGE** — OpenCypher shipped as a PostgreSQL extension, so every hop is also a join.

We did not use FalkorDB’s 100 MB cloud free tier, or AuraDB Free (relationship caps, and sometimes a credit card), or Neptune (no always-free 512 MB SKU). Those would have been easier screenshots and a worse experiment.

The graph is SNAP’s **cit-HepTh**: 27,770 arXiv HEP-TH papers and 352,807 citations. It is public, it is above the 100k-edge floor, and it still fits on a 1 GB disk after you add `year` from the dates file and two indexes.

Every paper is a node. Every citation is a directed `CITES` edge. The questions are the ones a citation graph actually gets asked: find a paper, count the papers from 1999, walk one / two / three hops, count citations by year, and keep doing that while ten or forty clients also write a timestamp onto a node.

---

## The trick that makes the table readable

Run `RETURN 1` a few dozen times against every platform and put that number next to the workloads.

On a Docker engine bound to `127.0.0.1` that number is a millisecond or two — driver, session, executor, nothing. On CognoDB Cloud, from a laptop in another region, that number *is the ocean*. Subtract it (carefully, it is an estimate) and a “slow” managed database often turns into a perfectly ordinary executor sitting behind a perfectly ordinary WAN.

That is not a defence of CognoDB and it is not an attack on Neo4j. It is the difference between **what an app in Mumbai sees** and **how fast the storage engine is**. CognoDB currently offers `us-east4`, `us-central1`, and `europe-west1`. None of those is Mumbai. If you provision `europe-west1` you have done the honest thing; you have not eliminated physics.

The harness keeps both views: client-observed p50/p95, and the floor. Warm vs cold is separated the same way. The first 25 queries after load include compile, cache fill, and page-cache warmup. The next 100 are the number you should quote.

---

## What we actually expect to see

You should not need the charts to guess the shape.

**Ingest.** 27k `CREATE` nodes is a shrug. 352k edges as `UNWIND` + two `MATCH`es + `CREATE` is 352k indexed point lookups issued as 353 batches from one client. RAM-first engines will ingest faster. AGE will look like Postgres. CognoDB will look like “batch size × RTT” unless the driver pipelines (it does not, not in this harness — one round trip per batch, on purpose, so every platform pays the same client pattern).

**Lookups.** An index on `paper_id` makes point lookup a storage-engine question. Filtered `year` is a small scan or a btree range. AGE can be boringly good here. That is allowed.

**Hops.** This is the only reason to use a graph database. One hop is a neighbourhood. Three hops on a citation network with clustering 0.31 is a small explosion. Start nodes are sampled from out-degree 3–25 so the explosion is bounded enough to finish on half a core. If an engine times out, the timeout is a result. We do not drop those rows.

**Mixed load, 1 / 10 / 40 clients.** Half a core does not have forty cores of parallelism hiding in it. The curve should bend. If a managed free tier stays flat, look for throttling. If a Docker engine stays linear to 40, look for a cgroup that did not actually apply (Docker Desktop on a Mac is not a Linux workstation). Both belong in the caveats list in the README, not in a footnote you hope nobody reads.

---

## How to read a “winner”

There isn’t one.

If you are choosing a **managed Bolt endpoint for an agent that already speaks Cypher**, CognoDB’s claim is the interesting one: same driver, one URI change, someone else runs the process. The number that matters is client-observed latency from *your* region, plus whatever the console tells you about bursting and noisy neighbours. This repo will give you that number if you put your URI in `.env`.

If you are choosing an **engine to run yourself**, ignore the CognoDB column and read Neo4j / Memgraph / FalkorDB / AGE under the 512 MB cap. That comparison is the closest this study gets to “which kernel is faster,” and even then it is “which kernel is faster when we starve it.”

If you are writing the next benchmark, steal the methodology and change the graph. The code is built so a sixth adapter is a new file in `bench/adapters/` and a row in `PLATFORMS`.

---

## Reproduce it

```bash
./scripts/run_all.sh
```

Fill in CognoDB’s one-time password when you have it. Do not paste it into git. The README’s results block is generated from `results/*.json` — if a number is in the table, a JSON file on disk produced it.

That, more than any p95, is the point of the exercise.
