from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from datetime import datetime, timezone

from bench.adapters import build_adapter
from bench.dataset import build, download
from bench.harness import run_platform
from bench.settings import (
    ITERS,
    MIXED_CONCURRENCY,
    MIXED_DURATION_S,
    PLATFORMS,
    RESULTS_DIR,
    WARMUP,
)


def cmd_download(_args: argparse.Namespace) -> int:
    download()
    data = build()
    print(f"dataset ready: {data.n_nodes} nodes, {data.n_edges} edges")
    return 0


def cmd_wait(_args: argparse.Namespace) -> int:
    local = ["neo4j", "memgraph", "falkordb", "age"]
    deadline = time.time() + 180
    pending = set(local)
    while pending and time.time() < deadline:
        ready = set()
        for key in pending:
            adapter = build_adapter(key)
            try:
                adapter.connect()
                adapter.ping()
                adapter.close()
                print(f"  ready: {key}", flush=True)
                ready.add(key)
            except Exception as exc:
                print(f"  waiting: {key} ({type(exc).__name__}: {exc})", flush=True)
        pending -= ready
        if pending:
            time.sleep(3)
    if pending:
        print(f"timed out waiting for: {', '.join(sorted(pending))}", file=sys.stderr)
        return 1
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    platforms = [p.strip() for p in args.platforms.split(",") if p.strip()]
    unknown = [p for p in platforms if p not in PLATFORMS]
    if unknown:
        print(f"unknown platforms: {unknown}", file=sys.stderr)
        return 2

    warmup = 5 if args.quick else args.warmup
    iters = 10 if args.quick else args.iters
    mixed_conc = (1, 4) if args.quick else MIXED_CONCURRENCY
    mixed_duration = 5.0 if args.quick else MIXED_DURATION_S

    data = build()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    rc = 0
    for key in platforms:
        if key == "cognodb":
            try:
                from bench.settings import env

                env("COGNODB_URI")
                env("COGNODB_PASSWORD")
            except RuntimeError as exc:
                print(f"skipping cognodb: {exc}")
                continue
        adapter = build_adapter(key)
        try:
            payload = run_platform(
                adapter,
                data,
                warmup=warmup,
                iters=iters,
                mixed_conc=mixed_conc,
                mixed_duration=mixed_duration,
                skip_load=args.skip_load,
            )
        except Exception:
            rc = 1
            payload = {
                "platform": key,
                "display": PLATFORMS[key].display,
                "error": traceback.format_exc(),
                "caveats": ["run aborted with an exception — see error"],
            }
            print(f"FAILED {key}:\n{payload['error']}", file=sys.stderr)
            fail_path = RESULTS_DIR / f"{key}.failed.json"
            fail_path.write_text(json.dumps(payload, indent=2))
            print(f"  wrote failure log {fail_path} (previous successful results kept)")
            continue
        payload["generated_at"] = datetime.now(timezone.utc).isoformat()
        payload["quick"] = bool(args.quick)
        out = RESULTS_DIR / f"{key}.json"
        out.write_text(json.dumps(payload, indent=2))
        print(f"  wrote {out}")
    return rc


def cmd_report(_args: argparse.Namespace) -> int:
    from bench.report import write_report
    from bench.charts import write_charts

    write_report()
    write_charts()
    return 0


def cmd_charts(_args: argparse.Namespace) -> int:
    from bench.charts import write_charts

    write_charts()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m bench",
        description="Fair graph-database cloud benchmark (CognoDB c0 vs 4 Cypher engines).",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("download", help="Download and cache SNAP cit-HepTh")
    sub.add_parser("wait", help="Wait until local Docker engines accept connections")

    run = sub.add_parser("run", help="Load data and measure one or more platforms")
    run.add_argument("--platforms", default="neo4j,memgraph,falkordb,age")
    run.add_argument("--warmup", type=int, default=WARMUP)
    run.add_argument("--iters", type=int, default=ITERS)
    run.add_argument("--quick", action="store_true", help="Short smoke run (not for published numbers)")
    run.add_argument("--skip-load", action="store_true")
    run.set_defaults(func=cmd_run)

    sub.add_parser("report", help="Rebuild README results tables + charts from results/*.json")
    sub.add_parser("charts", help="Rebuild charts only")

    args = parser.parse_args(argv)
    if args.cmd == "download":
        return cmd_download(args)
    if args.cmd == "wait":
        return cmd_wait(args)
    if args.cmd == "report":
        return cmd_report(args)
    if args.cmd == "charts":
        return cmd_charts(args)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
