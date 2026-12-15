"""Planted-error probes: does the judge catch mistakes we know are there?

Takes real answers from a baseline run and makes corrupted copies, each with
one known defect. The judge grades originals and copies blind; score.py then
checks that each defect moved the right score (§3 of the plan):

  rep 0  original                     (judged twice: the noise floor)
  rep 1  a cited number changed       -> more unsupported/contradicted claims
  rep 2  the key-point paragraph cut  -> lower completeness
  rep 3  an unsupported claim added   -> more unsupported claims
  rep 4  a method preamble prepended  -> worse directness

    python evals/quality/perturb.py <source_run_id> [--n 16]

Writes evals/reports/quality/<source_run_id>-probes/answers.jsonl. No API calls.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C                                   # noqa: E402

NUM = re.compile(r"\b(\d{2,3})(%| records| people| distinct)")
UNSUPPORTED = ("This means roughly two-thirds of all Myntra shoppers never complete a "
               "purchase from their wishlist, mostly because delivery takes too long.")
PREAMBLE = ("Before answering, it helps to know how this study was built: public posts "
            "from YouTube, Reddit and the app stores were collected, filtered for "
            "relevance and classified against a fixed codebook of barriers. Each post "
            "was then placed at a step of the wishlist journey and counted.")


def swap_number(text: str) -> str | None:
    for m in NUM.finditer(text):
        n = int(m.group(1))
        new = n + 37 if m.group(2) != "%" else (n + 19 if n < 80 else n - 31)
        return text[:m.start(1)] + str(new) + text[m.end(1):]
    return None


def cut_key_paragraph(text: str, points: list[dict]) -> str | None:
    """Remove the paragraph carrying the first key point's first number."""
    paras = re.split(r"\n\s*\n", text)
    for p in points:
        if p.get("gap"):
            continue
        nums = re.findall(r"\d{2,3}", p["text"])
        for n in nums:
            hit = [i for i, para in enumerate(paras) if re.search(rf"\b{n}\b", para)]
            if hit and len(paras) > 1:
                del paras[hit[0]]
                return "\n\n".join(paras)
    return None


def add_unsupported(text: str) -> str:
    paras = re.split(r"\n\s*\n", text)
    paras.insert(min(1, len(paras)), UNSUPPORTED)
    return "\n\n".join(paras)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("source_run")
    ap.add_argument("--n", type=int, default=16)
    args = ap.parse_args()
    src = C.OUT / args.source_run / "answers.jsonl"
    recs = [json.loads(l) for l in src.read_text().splitlines()]
    kp = C.key_points()["questions"]
    pool = [r for r in recs if r["rep"] == 0 and r["route"] in ("FULL", "PARTIAL")
            and not r.get("error") and swap_number(r["answer"])
            and cut_key_paragraph(r["answer"], kp[r["id"]])]
    random.Random(20261215).shuffle(pool)
    chosen = sorted(pool[:args.n], key=lambda r: r["id"])
    out_dir = C.OUT / f"{args.source_run}-probes"
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for r in chosen:
        variants = [r["answer"], swap_number(r["answer"]),
                    cut_key_paragraph(r["answer"], kp[r["id"]]),
                    add_unsupported(r["answer"]), PREAMBLE + " " + r["answer"]]
        for rep, text in enumerate(variants):
            rows.append({**r, "rep": rep, "answer": text,
                         "probe": ["original", "swap_number", "cut_key_point",
                                   "add_unsupported", "preamble"][rep]})
    (out_dir / "answers.jsonl").write_text("\n".join(json.dumps(x) for x in rows) + "\n")
    print(f"{len(chosen)} answers x 5 variants -> {out_dir / 'answers.jsonl'}"
          f" (pool {len(pool)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
