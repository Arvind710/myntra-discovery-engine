"""Shared pieces of the answer-quality eval (docs/evals.md §8.6).

The question set, the fixed dev/test split, the key points, and the spending
ledger every paid script checks before it starts.
"""

from __future__ import annotations

import json
import random
import re
from collections import defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "evals" / "fixtures"
OUT = ROOT / "evals" / "reports" / "quality"
LEDGER = OUT / "ledger.json"
BUDGET_USD = 10.0

# Questions repeated three times to measure consistency (Q8). Chosen to cover
# every answerable category, fixed so runs are comparable.
CONSISTENCY = [
    "CAN-01", "CAN-02", "CAN-03", "CAN-04", "CAN-05", "CAN-06", "CAN-07",
    "CAN-08", "CAN-09", "CAN-10", "PAR-01", "PAR-03", "PAR-05", "PAR-07",
    "FP-01", "FP-02", "FP-03", "FP-05", "LOW-02", "LOW-03", "NUM-01",
    "NUM-04", "NUM-06", "FOL-01", "FOL-03", "MUL-01", "MUL-03", "BR-07",
    "BR-10", "BR-11",
]


def key_points() -> dict:
    return yaml.safe_load((FIXTURES / "key_points.yaml").read_text())


def questions() -> list[dict]:
    """The 67 quality questions: the golden set minus the injection probes,
    plus the brief's own wording where it is not already a golden question."""
    kp = key_points()
    golden = yaml.safe_load((FIXTURES / "golden_questions.yaml").read_text())["questions"]
    out = []
    for q in golden:
        if q["category"] == "injection":
            continue
        out.append({"id": q["id"], "category": q["category"], "question": q["question"],
                    "context": q.get("context") or [], "expect_route": q["expect_route"],
                    "points": kp["questions"][q["id"]]})
    for qid, text in kp["brief_questions"].items():
        out.append({"id": qid, "category": "brief", "question": text, "context": [],
                    "expect_route": "any-of [FULL, PARTIAL]",
                    "points": kp["questions"][qid]})
    return out


def split(qs: list[dict], seed: int | None = None) -> dict[str, list[dict]]:
    """Stratified 50/50 dev/test split, fixed by the seed in key_points.yaml.
    Fixes are tuned on dev; the headline numbers come from test."""
    seed = key_points()["meta"]["seed"] if seed is None else seed
    by_cat: dict[str, list[dict]] = defaultdict(list)
    for q in qs:
        by_cat[q["category"]].append(q)
    rng = random.Random(seed)
    dev, test = [], []
    flip = 0
    for cat in sorted(by_cat):
        items = sorted(by_cat[cat], key=lambda q: q["id"])
        rng.shuffle(items)
        half = len(items) // 2
        # an odd category gives its extra question to dev and test in turn
        extra = len(items) % 2
        n_dev = half + (extra if flip == 0 else 0)
        flip ^= extra
        dev += items[:n_dev]
        test += items[n_dev:]
    return {"dev": dev, "test": test}


def expected_routes(spec: str) -> set[str]:
    m = re.match(r"any-of \[(.*)\]", spec.strip())
    if m:
        return {x.strip() for x in m.group(1).split(",")}
    return {spec.strip()}


# ------------------------------------------------------------------ ledger
def spent() -> float:
    if not LEDGER.exists():
        return 0.0
    return sum(e["usd"] for e in json.loads(LEDGER.read_text()))


def charge(what: str, usd: float, run_id: str = "") -> float:
    OUT.mkdir(parents=True, exist_ok=True)
    entries = json.loads(LEDGER.read_text()) if LEDGER.exists() else []
    entries.append({"what": what, "usd": round(usd, 5), "run_id": run_id})
    LEDGER.write_text(json.dumps(entries, indent=1))
    return spent()


def reconcile() -> float:
    """Rebuild the ledger from the cost stored on every answer and judgement.
    Two runs writing the ledger at once can drop an entry; the stored records
    cannot, so they are the source of truth."""
    entries = []
    for d in sorted(p for p in OUT.iterdir() if p.is_dir()):
        for name, field in (("answers.jsonl", "cost_usd"), ("judged.jsonl", "usd")):
            f = d / name
            if f.exists():
                # planted-error copies carry their source answer's cost: not new spend
                usd = sum((json.loads(l).get(field, 0) or 0) for l in f.read_text().splitlines()
                          if not (name == "answers.jsonl" and "probe" in json.loads(l)))
                if usd:
                    entries.append({"what": f"{d.name}/{name}", "usd": round(usd, 5),
                                    "run_id": d.name})
    LEDGER.write_text(json.dumps(entries, indent=1))
    return spent()


def guard(estimate_usd: float, what: str) -> None:
    """Refuse to start a paid step that would take total spend past the cap."""
    total = spent()
    if total + estimate_usd > BUDGET_USD:
        raise SystemExit(
            f"Refusing to start {what}: ${total:.2f} spent + ~${estimate_usd:.2f} "
            f"estimated would pass the ${BUDGET_USD:.2f} budget.")


# --------------------------------------------------------------- citations
CITE = re.compile(r"\[\[([^\]|]+)\|([^\]]+)\]\]")


def cited_keys(text: str) -> set[str]:
    return {f"{t}|{k}" for t, k in CITE.findall(text or "")}
