"""Judge stored answers with Claude Sonnet 5.5 (docs/evals.md §8.6).

One call per answer covers faithfulness (Q1), completeness (Q2), directness
(Q3), calibration (Q4), PM usefulness (Q5) and the suggested follow-up (Q9).
Every judgement is a small yes/no/three-way decision on a claim or a key point,
never a holistic score. The judge sees the evidence brief the answering model
was given, so "supported" means supported by what that model actually had.

    python evals/quality/judge.py <run_id> --sync 5     # measure cost first
    python evals/quality/judge.py <run_id> --batch      # the rest, 50% off
    python evals/quality/judge.py <run_id> --batch --passes 2 --only A,B   # self-agreement

Auth: the zero-arg Anthropic client picks up `ant auth login` (or
ANTHROPIC_API_KEY). Nothing is stored in the repo.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C                                   # noqa: E402

MODEL = "claude-sonnet-5-5"
EFFORT = "medium"
PRICE = {"in": 2.0, "out": 10.0, "cache_read": 0.10, "cache_write": 2.5}   # $ / MTok
EST_PER_CALL = 0.03
RUBRIC = (Path(__file__).resolve().parent / "rubric.md").read_text()

YN = {"type": "string", "enum": ["yes", "no"]}
SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["claims", "key_points", "directness", "gap_named", "calibration",
                 "pm", "follow_up"],
    "properties": {
        "claims": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["claim", "verdict", "reason"],
            "properties": {
                "claim": {"type": "string"},
                "verdict": {"type": "string",
                            "enum": ["supported", "unsupported", "contradicted"]},
                "reason": {"type": "string"}}}},
        "key_points": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["index", "status"],
            "properties": {"index": {"type": "integer"},
                           "status": {"type": "string",
                                      "enum": ["present", "partly", "absent"]}}}},
        "directness": {"type": "string", "enum": ["yes", "partly", "no"]},
        "gap_named": {"type": "string", "enum": ["yes", "no", "not_applicable"]},
        "calibration": {"type": "string",
                        "enum": ["appropriate", "overconfident", "underconfident"]},
        "pm": {"type": "object", "additionalProperties": False,
               "required": ["implication", "compares_or_ranks", "states_limit",
                            "next_step"],
               "properties": {"implication": YN, "compares_or_ranks": YN,
                              "states_limit": YN, "next_step": YN}},
        "follow_up": {"type": "object", "additionalProperties": False,
                      "required": ["present", "relevant", "answerable"],
                      "properties": {"present": YN, "relevant": YN, "answerable": YN}},
    },
}


def registry_text() -> str:
    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root))
    sys.path.insert(0, str(root / "app"))
    import logging
    logging.getLogger("streamlit").setLevel(logging.ERROR)
    from lib import retrieval as R
    return R.describe_registry()


def user_message(rec: dict, points: list[dict]) -> str:
    kp = "\n".join(f"{i}. {'[GAP] ' if p.get('gap') else ''}{p['text']}"
                   for i, p in enumerate(points))
    prior = ("\n".join(f"- {c}" for c in rec["context"]) or "(none)")
    return (
        f"<question>{rec['question']}</question>\n"
        f"<earlier_turns>\n{prior}\n</earlier_turns>\n"
        f"<route_chosen>{rec['route']}</route_chosen>\n"
        f"<key_points>\n{kp}\n</key_points>\n"
        f"<evidence_brief>\n{rec['brief'] or '(no brief: the system answered without retrieval)'}\n</evidence_brief>\n"
        f"<answer>\n{rec['answer']}\n</answer>")


def params(rec: dict, points: list[dict], system_extra: str) -> dict:
    return {
        "model": MODEL,
        "max_tokens": 8000,
        "system": [{"type": "text", "text": RUBRIC + "\n\n" + system_extra,
                    "cache_control": {"type": "ephemeral"}}],
        "messages": [{"role": "user", "content": user_message(rec, points)}],
        "output_config": {"effort": EFFORT,
                          "format": {"type": "json_schema", "schema": SCHEMA}},
    }


def cost(usage, batch: bool) -> float:
    g = lambda k: int(getattr(usage, k, 0) or 0)                      # noqa: E731
    usd = (g("input_tokens") * PRICE["in"] + g("output_tokens") * PRICE["out"]
           + g("cache_read_input_tokens") * PRICE["cache_read"]
           + g("cache_creation_input_tokens") * PRICE["cache_write"]) / 1e6
    return usd * (0.5 if batch else 1.0)


def parse(msg) -> dict:
    if msg.stop_reason == "refusal":
        return {"_error": "refusal"}
    text = next((b.text for b in msg.content if b.type == "text"), "")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"_error": f"bad json (stop_reason={msg.stop_reason})"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_id")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--sync", type=int, help="judge the first N unjudged answers now")
    g.add_argument("--batch", action="store_true", help="judge the rest via Batch API")
    ap.add_argument("--passes", type=int, default=1, help="judge each answer N times")
    ap.add_argument("--only", default="", help="comma-separated question ids")
    ap.add_argument("--rep", type=int, default=0,
                    help="which repeat to judge; -1 = every repeat (planted-error probes)")
    args = ap.parse_args()

    import anthropic
    from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
    from anthropic.types.messages.batch_create_params import Request

    run_dir = C.OUT / args.run_id
    recs = [json.loads(l) for l in (run_dir / "answers.jsonl").read_text().splitlines()]
    recs = [r for r in recs if (args.rep < 0 or r["rep"] == args.rep)
            and not r.get("error")]
    if args.only:
        keep = set(args.only.split(","))
        recs = [r for r in recs if r["id"] in keep]
    kp = C.key_points()["questions"]
    out = run_dir / "judged.jsonl"
    done = set()
    if out.exists():
        done = {json.loads(l)["custom_id"] for l in out.read_text().splitlines()}
    jobs = [(f"{r['id']}__{r['rep']}__{p}", r) for p in range(args.passes) for r in recs
            if f"{r['id']}__{r['rep']}__{p}" not in done]
    if args.sync:
        jobs = jobs[:args.sync]
    if not jobs:
        print("nothing to judge")
        return 0
    est = len(jobs) * EST_PER_CALL * (1 if args.sync else 0.5)
    C.guard(est, f"judging {len(jobs)} answers")
    extra = "AVAILABLE QUERIES (for judging whether a follow-up is answerable):\n" + registry_text()
    client = anthropic.Anthropic()

    def write(cid, rec, verdict, usd):
        with out.open("a") as fh:
            fh.write(json.dumps({"custom_id": cid, "id": rec["id"], "rep": rec["rep"],
                                 "pass": int(cid.split("__")[2]), "usd": round(usd, 5),
                                 "judgement": verdict}) + "\n")

    if args.sync:
        for cid, rec in jobs:
            t0 = time.time()
            msg = client.messages.create(**params(rec, kp[rec["id"]], extra))
            usd = cost(msg.usage, batch=False)
            C.charge(f"judge {cid}", usd, args.run_id)
            write(cid, rec, parse(msg), usd)
            u = msg.usage
            print(f"{cid}: in {u.input_tokens}+cache {u.cache_read_input_tokens or 0}"
                  f"/{u.cache_creation_input_tokens or 0} out {u.output_tokens} "
                  f"${usd:.4f} {time.time() - t0:.0f}s", flush=True)
        print(f"ledger ${C.spent():.2f}")
        return 0

    by_id = dict(jobs)
    batch = client.messages.batches.create(requests=[
        Request(custom_id=cid, params=MessageCreateParamsNonStreaming(
            **params(rec, kp[rec["id"]], extra))) for cid, rec in jobs])
    print(f"batch {batch.id}: {len(jobs)} requests (~${est:.2f})", flush=True)
    (run_dir / f"batch_{batch.id}.txt").write_text(batch.id)
    while True:
        b = client.messages.batches.retrieve(batch.id)
        if b.processing_status == "ended":
            break
        print(f"  {b.processing_status}: {b.request_counts.processing} processing, "
              f"{b.request_counts.succeeded} done", flush=True)
        time.sleep(60)
    total = 0.0
    for res in client.messages.batches.results(batch.id):
        rec = by_id[res.custom_id]
        if res.result.type == "succeeded":
            usd = cost(res.result.message.usage, batch=True)
            total += usd
            write(res.custom_id, rec, parse(res.result.message), usd)
        else:
            print(f"  {res.custom_id}: {res.result.type}; re-run to retry", flush=True)
    C.charge(f"judge batch {batch.id} ({len(jobs)})", total, args.run_id)
    print(f"batch done: ${total:.2f}; ledger ${C.spent():.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
