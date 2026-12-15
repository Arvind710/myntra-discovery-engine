"""The shared numbers the step pages are built on.

The old Analysis and Insights pages each computed these at the top and then
used them in every section below. With those sections now spread across the
five step pages, the computations live here once, unchanged, and a page takes
the names it needs: `globals().update(pagedata.analysis())`. Every value is
still a SELECT from a materialised table (db.query is cached), so loading the
same context on several pages costs nothing.

Both loaders stop the page with a plain message when the pipeline has not
run, exactly as the old pages did.
"""

from __future__ import annotations

import streamlit as st

from lib import charts, db, framework as F, story as S


def _require_db() -> None:
    status, detail = db.db_status()
    if status != "ok":
        (st.error if status in ("missing", "unreadable") else st.info)(detail)
        st.stop()


def analysis() -> dict:
    """Journey, segment and reliability context (was the top of Analysis)."""
    _require_db()
    prev = db.query("SELECT * FROM analysis_code_prevalence ORDER BY n DESC").copy()
    if prev.empty:
        st.info("Classification has not run yet.")
        st.stop()
    denom = int(prev["denominator"].iloc[0])
    prev["stage"] = prev["code"].map(S.stage_of)

    stage_n = db.query("SELECT stage, sum(n) AS n FROM analysis_stage_outcome GROUP BY stage")
    stage_n = {r["stage"]: int(r["n"]) for _, r in stage_n.iterrows()}
    band_total = sum(stage_n.get(s, 0) for s in S.STAGE_ORDER) or 1

    inv = db.query("SELECT * FROM analysis_stage_inversion ORDER BY n DESC")
    seg = db.query("""SELECT segment_id, segment_name, count(*) AS n FROM segments_v2
                      GROUP BY segment_id, segment_name ORDER BY segment_id""")
    rel = db.query("SELECT code, kappa, verdict, measurable FROM analysis_gold_agreement")
    rel_by_code = {r["code"]: r for _, r in rel.iterrows()} if not rel.empty else {}

    lead = max(S.STAGE_ORDER, key=lambda s: stage_n.get(s, 0))
    lead_share = stage_n.get(lead, 0) / band_total
    c_barriers = prev[(prev["stage"] == lead) & (prev["n"] >= charts.MIN_N_RANKED)]
    tightest = None
    if not inv.empty and inv["inversion_factor"].notna().any():
        tightest = inv[inv["inversion_factor"].notna()].sort_values("inversion_factor").iloc[0]
    seg_by_id = ({int(r["segment_id"]): int(r["n"]) for _, r in seg.iterrows()}
                 if not seg.empty else {})
    target_n = seg_by_id.get(F.TARGET_SEGMENT, 0)
    return dict(prev=prev, denom=denom, stage_n=stage_n, band_total=band_total,
                inv=inv, seg=seg, rel=rel, rel_by_code=rel_by_code, lead=lead,
                lead_share=lead_share, c_barriers=c_barriers, tightest=tightest,
                seg_by_id=seg_by_id, target_n=target_n)


def insights() -> dict:
    """Opportunity, segment-recommendation and robustness context (was the
    top of Insights)."""
    _require_db()
    opp = db.query("SELECT * FROM analysis_opportunity").copy()
    if opp.empty:
        st.info("Synthesis has not run yet — `pipeline/synthesise/opportunity.py`.")
        st.stop()
    addr = db.query("SELECT * FROM analysis_addressable").set_index("bucket")
    opp["fw"] = opp["code"].map(F.to_framework)
    sens = db.query("SELECT * FROM analysis_weight_sensitivity ORDER BY top_share DESC")
    rec = db.query("SELECT * FROM analysis_segment_recommendation ORDER BY score DESC")

    n_corpus = int(addr.loc["corpus", "n"])
    n_addr = int(addr.loc["addressable", "n"])
    lead_row = opp[opp["rank"] == 1]
    return dict(
        opp=opp, addr=addr, sens=sens, rec=rec, n_corpus=n_corpus, n_addr=n_addr,
        n_removed=n_corpus - n_addr, lead_row=lead_row,
        lead_code=str(lead_row["code"].iloc[0]) if not lead_row.empty else "",
        winner=rec[rec["recommended"] == 1],
        top_hold=float(sens["top_share"].iloc[0]) if not sens.empty else None,
        n_draws=int(sens["n_draws"].iloc[0]) if not sens.empty else 0,
        hyp_n=int(db.query("SELECT count(*) AS n FROM hypotheses").iloc[0]["n"]))
