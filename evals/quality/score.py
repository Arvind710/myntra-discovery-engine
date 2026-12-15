"""Score a quality run and write the report (docs/evals.md §8.6).

    python evals/quality/score.py <run_id> [--cons <run_id>] [--probes <run_id>]
                                           [--compare <baseline_run_id>]

Criteria measured in code: clarity (Q6), retrieval coverage (Q7), consistency
(Q8), latency and cost (Q10), plus route correctness and the existing verifier.
Judge criteria (Q1-Q5, Q9) come from judged.jsonl. Every mean carries a 95%
bootstrap interval; --compare gives paired differences per question.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C                                   # noqa: E402

B = 2000
CODE_LEAK = re.compile(r"(?<![\w\[|])(?:[ABCD]\d{1,2}(?:\.\d)?|Z-99)(?![\w\]|])")
RETIRED = ("Stuck Deciders", "Data Bank", "pain point")
TABLE_LEAK = re.compile(r"\banalysis_\w+|\bcode_prevalence\b|\bstage_outcome\b")
RAW_DECIMAL = re.compile(r"(?<![\d.])0\.\d{2,}\b")
FOLLOW = re.compile(r"\n\s*\n\s*\*([^*\n]+\?)\*\s*$")


# ----------------------------------------------------------------- helpers
def boot(xs: list[float], seed: int = 7) -> tuple[float, float, float]:
    xs = [x for x in xs if x is not None]
    if not xs:
        return (float("nan"),) * 3
    rng = random.Random(seed)
    means = sorted(st.fmean(rng.choices(xs, k=len(xs))) for _ in range(B))
    return st.fmean(xs), means[int(.025 * B)], means[int(.975 * B) - 1]


def fmt(t, pct=True) -> str:
    m, lo, hi = t
    if m != m:
        return "–"
    if pct:
        return f"{m:.0%} ({lo:.0%}–{hi:.0%})"
    return f"{m:.2f} ({lo:.2f}–{hi:.2f})"


def kappa(a: list, b: list) -> float | None:
    pairs = [(x, y) for x, y in zip(a, b) if x is not None and y is not None]
    if len(pairs) < 5:
        return None
    n = len(pairs)
    cats = {x for p in pairs for x in p}
    po = sum(x == y for x, y in pairs) / n
    pe = sum((sum(x == c for x, _ in pairs) / n) * (sum(y == c for _, y in pairs) / n)
             for c in cats)
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)


def strip_cites(text: str) -> str:
    return C.CITE.sub("", text or "")


def syllables(w: str) -> int:
    w = w.lower()
    groups = re.findall(r"[aeiouy]+", w)
    n = len(groups) - (1 if w.endswith("e") and len(groups) > 1 else 0)
    return max(1, n)


def grade(text: str) -> float | None:
    sents = [s for s in re.split(r"[.!?]+\s", text) if s.strip()]
    words = re.findall(r"[A-Za-z]+", text)
    if len(words) < 30 or not sents:
        return None
    return (0.39 * len(words) / len(sents)
            + 11.8 * sum(map(syllables, words)) / len(words) - 15.59)


# ------------------------------------------------------------- per answer
def code_metrics(rec: dict, points: list[dict]) -> dict:
    body = FOLLOW.sub("", rec["answer"] or "")
    plain = strip_cites(body)
    leaks = (CODE_LEAK.findall(plain) + TABLE_LEAK.findall(plain)
             + RAW_DECIMAL.findall(plain)
             + [r for r in RETIRED if r.lower() in plain.lower()])
    refs = [p["ref"] for p in points if p.get("ref", "").startswith("analysis_")]

    def hit(ref, keys):
        return any(k == ref or k.startswith(ref + "|") for k in keys)

    return {
        "route_ok": rec["route"] in rec["expected"],
        "verified": rec["verified"],
        "words": len(re.findall(r"\w+", plain)),
        "clean": not leaks, "leaks": leaks[:5],
        "grade": grade(plain),
        "ctx_recall": (sum(hit(r, rec["retrieved_keys"]) for r in refs) / len(refs)
                       if refs else None),
        "cite_recall": (sum(hit(r, rec["cited_keys"]) for r in refs) / len(refs)
                        if refs else None),
        "seconds": rec["seconds"], "cost": rec["cost_usd"],
    }


def judge_metrics(j: dict, rec: dict, points: list[dict]) -> dict:
    if not j or j.get("_error"):
        return {}
    claims = j.get("claims") or []
    status = {k["index"]: k["status"] for k in j.get("key_points") or []}
    val = {"present": 1.0, "partly": 0.5, "absent": 0.0}
    kp = [val[status.get(i, "absent")] for i in range(len(points))]
    gap_app = j["gap_named"] != "not_applicable"
    pm = j["pm"]
    fu = j["follow_up"]
    return {
        "faith": (sum(c["verdict"] == "supported" for c in claims) / len(claims)
                  if claims else None),
        "n_bad_claims": sum(c["verdict"] != "supported" for c in claims),
        "bad_claims": [f"{c['verdict']}: {c['claim']} — {c['reason']}"
                       for c in claims if c["verdict"] != "supported"][:3],
        "complete": st.fmean(kp) if kp else None,
        "kp_status": [status.get(i, "absent") for i in range(len(points))],
        "direct": {"yes": 1.0, "partly": 0.5, "no": 0.0}[j["directness"]],
        "direct_label": j["directness"],
        "gap_named": (j["gap_named"] == "yes") if gap_app else None,
        "calibrated": j["calibration"] == "appropriate",
        "calibration": j["calibration"],
        "pm": sum(pm[k] == "yes" for k in pm) / 4,
        "pm_items": {k: pm[k] == "yes" for k in pm},
        "followup_ok": (fu["present"] == "yes" and fu["relevant"] == "yes"
                        and fu["answerable"] == "yes"),
    }


def load(run_id: str):
    d = C.OUT / run_id
    recs = [json.loads(l) for l in (d / "answers.jsonl").read_text().splitlines()]
    judged = []
    if (d / "judged.jsonl").exists():
        judged = [json.loads(l) for l in (d / "judged.jsonl").read_text().splitlines()]
    return recs, judged


def table(rows: list[dict]) -> dict[str, tuple]:
    g = lambda k: [r.get(k) for r in rows]                        # noqa: E731
    as_f = lambda xs: [None if x is None else float(x) for x in xs]  # noqa: E731
    return {
        "Route correct": boot(as_f(g("route_ok"))),
        "Verified (numbers + quotes)": boot(as_f(g("verified"))),
        "Q1 Faithfulness (claims supported)": boot(as_f(g("faith"))),
        "Q2 Completeness (key points)": boot(as_f(g("complete"))),
        "Q3 Directness": boot(as_f(g("direct"))),
        "Q4a Gap named (when one exists)": boot(as_f(g("gap_named"))),
        "Q4b Calibration appropriate": boot(as_f(g("calibrated"))),
        "Q5 PM usefulness (of 4 checks)": boot(as_f(g("pm"))),
        "Q6 Clarity: no jargon leak": boot(as_f(g("clean"))),
        "Q7a Context recall": boot(as_f(g("ctx_recall"))),
        "Q7b Citation recall": boot(as_f(g("cite_recall"))),
        "Q9 Follow-up relevant + answerable": boot(as_f(g("followup_ok"))),
    }


def build_rows(run_id: str) -> list[dict]:
    recs, judged = load(run_id)
    kp = C.key_points()["questions"]
    jmap = {(j["id"], j["rep"]): j["judgement"] for j in judged if j["pass"] == 0}
    rows = []
    for r in recs:
        if r["rep"] != 0:
            continue
        pts = kp[r["id"]]
        row = {"id": r["id"], "category": r["category"], **code_metrics(r, pts)}
        row.update(judge_metrics(jmap.get((r["id"], 0)), r, pts))
        rows.append(row)
    return rows


# ------------------------------------------------------------- sections
def section_consistency(run_id: str, base_run: str | None = None) -> list[str]:
    """Runs of the consistency subset; the base run's answer counts as one more."""
    recs, _ = load(run_id)
    if base_run:
        ids = {r["id"] for r in recs}
        base, _ = load(base_run)
        recs += [{**r, "rep": -1} for r in base if r["rep"] == 0 and r["id"] in ids]
    by = defaultdict(list)
    for r in recs:
        by[r["id"]].append(r)
    agree, jac = [], []
    for reps in by.values():
        if len(reps) < 2:
            continue
        agree.append(float(len({r["route"] for r in reps}) == 1))
        ks = [set(r["cited_keys"]) for r in reps]
        pair = [len(a & b) / len(a | b) for i, a in enumerate(ks) for b in ks[i + 1:]
                if a | b]
        if pair:
            jac.append(st.fmean(pair))
    return ["## Q8 Consistency (same question, 3 runs)", "",
            f"- Questions: {len(agree)}",
            f"- Same route every run: {fmt(boot(agree))}",
            f"- Overlap of cited evidence between runs (mean Jaccard): {fmt(boot(jac), pct=False)}",
            ""]


def section_probes(run_id: str) -> list[str]:
    recs, judged = load(run_id)
    kp = C.key_points()["questions"]
    rec = {(r["id"], r["rep"]): r for r in recs}
    J = defaultdict(dict)
    for j in judged:
        r = rec[(j["id"], j["rep"])]
        J[(j["id"], j["rep"])][j["pass"]] = judge_metrics(j["judgement"], r, kp[j["id"]])
    ids = sorted({i for i, _ in J})
    det = defaultdict(list)

    def fired(kind, base, var):
        if not base or not var:
            return None
        if kind in ("swap_number", "add_unsupported"):
            return var["n_bad_claims"] > base["n_bad_claims"]
        if kind == "cut_key_point":
            return (var["complete"] or 0) < (base["complete"] or 0)
        if kind == "preamble":
            if base["direct"] == 0:
                return None
            return var["direct"] < base["direct"]

    kinds = ["swap_number", "cut_key_point", "add_unsupported", "preamble"]
    false_alarm = defaultdict(list)
    for i in ids:
        base = J[(i, 0)].get(0)
        again = J[(i, 0)].get(1)
        for rep, kind in enumerate(kinds, 1):
            f = fired(kind, base, J[(i, rep)].get(0))
            if f is not None:
                det[kind].append(float(f))
            fa = fired(kind, base, again)          # identical answer, judged again
            if fa is not None:
                false_alarm[kind].append(float(fa))
    lines = ["## Judge validation: planted errors", "",
             f"{len(ids)} real answers, each with four corrupted copies. "
             "Detection = the corrupted copy scored worse on the criterion the defect "
             "targets. False alarm = the same, uncorrupted answer judged a second time "
             "scored worse (the judge's own noise).", "",
             "| Planted defect | Detected | False alarm |", "|---|---|---|"]
    for k in kinds:
        lines.append(f"| {k} | {fmt(boot(det[k]))} | {fmt(boot(false_alarm[k]))} |")
    pooled = [x for k in kinds for x in det[k]]
    pooled_fa = [x for k in kinds for x in false_alarm[k]]
    lines += ["", f"**Pooled detection {st.fmean(pooled):.0%}** (target ≥ 90%), "
              f"**pooled false alarm {st.fmean(pooled_fa):.0%}** (target ≤ 10%).", ""]
    # self-agreement on the originals
    a = [J[(i, 0)].get(0) for i in ids]
    b = [J[(i, 0)].get(1) for i in ids]
    ok = [(x, y) for x, y in zip(a, b) if x and y]
    ka = lambda f: kappa([f(x) for x, _ in ok], [f(y) for _, y in ok])   # noqa: E731
    kp_a = [s for x, _ in ok for s in x["kp_status"]]
    kp_b = [s for _, y in ok for s in y["kp_status"]]
    rows = [("Q1 any unsupported claim", ka(lambda m: m["n_bad_claims"] > 0)),
            ("Q2 key-point status (pooled)", kappa(kp_a, kp_b)),
            ("Q3 directness", ka(lambda m: m["direct_label"])),
            ("Q4b calibration", ka(lambda m: m["calibration"])),
            ("Q5 implication", ka(lambda m: m["pm_items"]["implication"])),
            ("Q5 compares/ranks", ka(lambda m: m["pm_items"]["compares_or_ranks"])),
            ("Q5 states limit", ka(lambda m: m["pm_items"]["states_limit"])),
            ("Q5 next step", ka(lambda m: m["pm_items"]["next_step"])),
            ("Q9 follow-up ok", ka(lambda m: m["followup_ok"]))]
    lines += ["### Judge self-agreement (same answer, judged twice)", "",
              f"{len(ok)} answers. Cohen's κ; below 0.60 the criterion is advisory only. "
              "κ is undefined (–) when both passes gave one label to every answer.", "",
              "| Criterion | κ | Status |", "|---|---|---|"]
    for name, k in rows:
        status = "–" if k is None else ("trusted" if k >= 0.6 else "advisory")
        lines.append(f"| {name} | {'–' if k is None else f'{k:.2f}'} | {status} |")
    return lines + [""]


def section_compare(base_rows: list[dict], rows: list[dict]) -> list[str]:
    bmap = {r["id"]: r for r in base_rows}
    keys = ["route_ok", "verified", "faith", "complete", "direct", "gap_named",
            "calibrated", "pm", "clean", "ctx_recall", "cite_recall", "followup_ok"]
    lines = ["## Change vs baseline (paired by question)", "",
             "| Criterion | Δ mean (95% CI) | n | Verdict |", "|---|---|---|---|"]
    for k in keys:
        d = [float(r[k]) - float(bmap[r["id"]][k]) for r in rows
             if r["id"] in bmap and r.get(k) is not None
             and bmap[r["id"]].get(k) is not None]
        m, lo, hi = boot(d)
        verdict = ("–" if m != m else "better" if lo > 0 else "worse" if hi < 0
                   else "no clear change")
        lines.append(f"| {k} | {fmt((m, lo, hi), pct=False)} | {len(d)} | {verdict} |")
    return lines + [""]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_id")
    ap.add_argument("--cons")
    ap.add_argument("--probes")
    ap.add_argument("--compare")
    args = ap.parse_args()
    rows = build_rows(args.run_id)
    splits = C.split(C.questions())
    test_ids = {q["id"] for q in splits["test"]}
    meta = json.loads((C.OUT / args.run_id / "meta.json").read_text())
    L = [f"# Ask AI answer quality — {args.run_id}", "",
         f"Answering models: planner `{meta['planner']}`, writer `{meta['synth']}`. "
         f"Judge: `claude-sonnet-5-5`. {len(rows)} answers. "
         f"Spend to date (ledger): ${C.spent():.2f} of ${C.BUDGET_USD:.0f}.", "",
         "## Criteria (mean, 95% bootstrap CI)", "",
         "| Criterion | All | Dev | Test |", "|---|---|---|---|"]
    t_all = table(rows)
    t_dev = table([r for r in rows if r["id"] not in test_ids])
    t_test = table([r for r in rows if r["id"] in test_ids])
    for k in t_all:
        pct = "PM usefulness" not in k
        L.append(f"| {k} | {fmt(t_all[k], pct)} | {fmt(t_dev[k], pct)} | {fmt(t_test[k], pct)} |")
    words = [r["words"] for r in rows]
    grades = [r["grade"] for r in rows if r["grade"] is not None]
    secs = sorted(r["seconds"] for r in rows)
    L += ["", f"- **Length:** median {st.median(words):.0f} words "
          f"(range {min(words)}–{max(words)}); reading grade median "
          f"{st.median(grades):.1f}" if grades else "",
          f"- **Q10 Latency:** p50 {secs[len(secs) // 2]:.1f} s, "
          f"p95 {secs[int(.95 * (len(secs) - 1))]:.1f} s; "
          f"**cost** ${st.fmean(r['cost'] for r in rows):.3f} per answer", ""]
    # by category
    cats = sorted({r["category"] for r in rows})
    L += ["## By category", "",
          "| Category | n | Route | Faithful | Complete | Direct | PM |",
          "|---|---|---|---|---|---|---|"]
    for c in cats:
        rs = [r for r in rows if r["category"] == c]
        f = lambda k: st.fmean([float(r[k]) for r in rs if r.get(k) is not None]) \
            if any(r.get(k) is not None for r in rs) else float("nan")      # noqa: E731
        L.append(f"| {c} | {len(rs)} | {f('route_ok'):.0%} | {f('faith'):.0%} | "
                 f"{f('complete'):.0%} | {f('direct'):.0%} | {f('pm'):.2f} |")
    L.append("")
    if args.compare:
        L += section_compare(build_rows(args.compare), rows)
    if args.cons:
        L += section_consistency(args.cons, args.run_id)
    if args.probes:
        L += section_probes(args.probes)
    # the worst answers, so a reader can see what the numbers mean
    L += ["## Weakest answers per criterion", ""]
    for k, label in [("faith", "Faithfulness"), ("complete", "Completeness"),
                     ("direct", "Directness"), ("pm", "PM usefulness")]:
        rs = sorted([r for r in rows if r.get(k) is not None], key=lambda r: r[k])[:8]
        L.append(f"**{label}:** " + ", ".join(f"{r['id']} ({r[k]:.2f})" for r in rs))
        L.append("")
    bad = [r for r in rows if r.get("bad_claims")]
    if bad:
        L += ["### Unsupported or contradicted claims (judge's words)", ""]
        for r in bad[:15]:
            for c in r["bad_claims"]:
                L.append(f"- **{r['id']}** {c}")
        L.append("")
    leaks = [r for r in rows if r["leaks"]]
    if leaks:
        L += ["### Jargon leaks", ""] + [f"- {r['id']}: {', '.join(r['leaks'])}"
                                         for r in leaks] + [""]
    out = C.ROOT / "evals" / "reports" / f"quality_{args.run_id}.md"
    out.write_text("\n".join(x for x in L if x is not None))
    (C.OUT / args.run_id / "scores.json").write_text(json.dumps(rows, indent=1, default=str))
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
