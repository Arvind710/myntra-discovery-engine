"""'How I answered this' — the analyst's reasoning, made visible.

Ask AI is an analyst, not a search box: before it writes a word it decides
what evidence WOULD answer the question, fetches it, checks whether that is
enough, and after writing it checks every number and quote. All of that
already happens on every answer (`analyst.converse`); this module turns the
loop's own records into five plain lines a reader can audit. No model call,
no cost, nothing invented: every line comes from the plan, the gate's verdict
or the verifier's report.

Built once, at answer time, into plain strings, because a transcript is
redrawn on every Streamlit rerun and must not keep whole answer objects alive.
"""

from __future__ import annotations

from lib import retrieval as R

ROUTE_LINE = {
    "FULL": "Yes. Everything it needed was in the data.",
    "PARTIAL": "Partly. It answered what the data supports and named what it does not.",
    "NONE": "No. The question needs data this study does not hold, so it declined.",
}


def summarise(answer) -> dict:
    """Plain, storable summary of how one answer was reached."""
    plan = getattr(answer, "plan", None) or {}
    verdict = getattr(answer, "verdict", None)
    report = getattr(answer, "report", None)

    checks = [str(q).strip() for q in (plan.get("sub_questions") or []) if str(q).strip()]

    kinds = list(dict.fromkeys((verdict.met if verdict else [])
                               or plan.get("evidence_needed") or []))
    evidence = [R.KIND_PHRASE.get(k, k.replace("_", " ")) for k in kinds
                if k != "method"]

    premise = plan.get("premise") or {}
    corrected = (premise.get("correction") or "").strip() \
        if premise.get("status") == "contradicted" else ""

    route = getattr(answer, "route", "") or (verdict.route if verdict else "")
    gaps = list(verdict.reasons) if verdict and route != "FULL" else []
    limits = list(verdict.caveats) if verdict else []

    if report is None:
        checked = ""
    elif report.ok:
        checked = ("Every number was traced to a figure it was given, and every "
                   "quote was found word for word in its post.")
    else:
        checked = ("One or more claims could not be traced to the evidence; "
                   "they are flagged under the answer.")
    if getattr(answer, "regenerated", False) and report is not None and report.ok:
        checked += " The first draft failed a check and was rewritten."

    return {
        "checks": checks[:5],
        "evidence": evidence,
        "n_figures": len(getattr(answer, "rows", []) or []),
        "n_records": len(getattr(answer, "records", []) or []),
        "route": ROUTE_LINE.get(route, ""),
        "gaps": gaps,
        "limits": limits,
        "premise": corrected,
        "checked": checked,
    }


def steps(info: dict) -> list[tuple[str, str]]:
    """(heading, body) pairs in the order the analyst worked. Body is plain
    text; the page escapes it."""
    if not info:
        return []
    out = []
    if info.get("premise"):
        out.append(("Checked the question's premise", info["premise"]))
    if info.get("checks"):
        out.append(("Planned what a researcher would check first",
                    "\n".join(f"• {c}" for c in info["checks"])))
    if info.get("evidence") or info.get("n_figures") or info.get("n_records"):
        pulled = f"{info.get('n_figures', 0)} figures and {info.get('n_records', 0)} posts"
        kinds = "; ".join(info.get("evidence") or [])
        out.append(("Pulled the evidence",
                    f"{pulled}" + (f", covering {kinds}." if kinds else ".")))
    if info.get("route"):
        body = info["route"]
        if info.get("gaps"):
            body += " Missing: " + "; ".join(info["gaps"]) + "."
        if info.get("limits"):
            body += " Limits: " + "; ".join(info["limits"]) + "."
        out.append(("Judged whether the data can answer it", body))
    if info.get("checked"):
        out.append(("Checked the answer before showing it", info["checked"]))
    return out
