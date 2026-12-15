"""Generate Ask AI answers for the quality eval and store everything the judge
and the scorer need: the answer, the evidence brief the model was given, the
rows retrieved and cited, the verifier's findings, time and cost.

    python evals/quality/run.py --split dev
    python evals/quality/run.py --split all --repeat 3 --subset consistency
    python evals/quality/run.py --split dev --limit 2          # smoke test

Each run writes evals/reports/quality/<run_id>/answers.jsonl and charges the
OpenAI cost to the ledger. Resumable: re-running with --run-id skips answers
already written.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import common as C                                   # noqa: E402

EST_PER_ANSWER = 0.03


def select(split: str, subset: str | None, limit: int | None) -> list[dict]:
    qs = C.questions()
    if split != "all":
        qs = C.split(qs)[split]
    if subset == "consistency":
        qs = [q for q in qs if q["id"] in C.CONSISTENCY]
    qs = sorted(qs, key=lambda q: q["id"])
    return qs[:limit] if limit else qs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["dev", "test", "all"], default="dev")
    ap.add_argument("--subset", choices=["consistency"], default=None)
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--label", default="baseline")
    args = ap.parse_args()

    qs = select(args.split, args.subset, args.limit)
    run_id = args.run_id or (f"{args.label}-{args.split}"
                             f"{'-cons' if args.subset else ''}-"
                             f"{datetime.now(timezone.utc):%Y%m%d-%H%M%S}")
    out_dir = C.OUT / run_id
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "answers.jsonl"
    done = set()
    if path.exists():
        for line in path.read_text().splitlines():
            r = json.loads(line)
            done.add((r["id"], r["rep"]))
    todo = [(q, rep) for rep in range(args.repeat) for q in qs if (q["id"], rep) not in done]
    C.guard(len(todo) * EST_PER_ANSWER, f"{len(todo)} answers")
    print(f"run {run_id}: {len(todo)} answers to write "
          f"(~${len(todo) * EST_PER_ANSWER:.2f}); ledger ${C.spent():.2f}", flush=True)

    from pipeline.common import env as envm
    envm.load()
    from openai import OpenAI
    from lib import analyst as A
    from lib import db as appdb

    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"], timeout=120.0, max_retries=2)
    con = appdb.connection()
    meta = {"run_id": run_id, "planner": A.PLANNER_MODEL, "synth": A.SYNTHESIS_MODEL,
            "prompt_version": getattr(A, "PROMPT_VERSION", ""), "split": args.split,
            "subset": args.subset, "repeat": args.repeat, "label": args.label}
    (out_dir / "meta.json").write_text(json.dumps(meta, indent=1))

    run_cost = 0.0
    with path.open("a") as fh:
        for i, (q, rep) in enumerate(todo, 1):
            if C.spent() + EST_PER_ANSWER > C.BUDGET_USD:
                print("STOPPING: ledger would pass the budget", flush=True)
                break
            history = [{"question": c, "restated": c} for c in q["context"]]
            t0 = time.time()
            a = A.ask(client, con, q["question"], history=history)
            secs = time.time() - t0
            brief = ""
            if a.retrieved is not None and a.verdict is not None:
                brief = A.brief(a.plan, a.retrieved, a.verdict, q["question"])
            rows = a.retrieved.analysis_rows() if a.retrieved else []
            rec = {
                "id": q["id"], "rep": rep, "category": q["category"],
                "question": q["question"], "context": q["context"],
                "expected": sorted(C.expected_routes(q["expect_route"])),
                "route": a.route, "restated": a.restated, "answer": a.text,
                "error": a.error, "brief": brief,
                "retrieved_keys": sorted({f"{r['_cite']['table']}|{r['_cite']['key']}"
                                          for r in rows if r.get("_cite")}),
                "cited_keys": sorted(C.cited_keys(a.text)),
                "record_ids": [r.get("record_id") for r in a.records],
                "verified": bool(a.report.ok) if a.report else False,
                "problems": a.report.problems() if a.report else [],
                "regenerated": a.regenerated,
                "gate_reasons": a.verdict.reasons if a.verdict else [],
                "seconds": round(secs, 1), "cost_usd": round(a.cost_usd, 5),
            }
            fh.write(json.dumps(rec, default=str) + "\n")
            fh.flush()
            run_cost += a.cost_usd
            C.charge(f"answer {q['id']}#{rep}", a.cost_usd, run_id)
            print(f"[{i}/{len(todo)}] {q['id']:7} rep{rep} {a.route:7} "
                  f"{secs:5.1f}s ${a.cost_usd:.3f} {'ok' if rec['verified'] else 'UNVERIFIED'}"
                  f"{' ERR ' + a.error[:60] if a.error else ''}", flush=True)
    print(f"done: ${run_cost:.2f} this run, ledger ${C.spent():.2f} -> {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
