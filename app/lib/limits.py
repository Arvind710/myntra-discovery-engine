"""Plain-language titles for the pipeline's registered limitations.

`analysis_method_flags` holds the audit wording, which carries code ids and
pipeline vocabulary. Pages show a short title and what the limit means for the
findings; the stored statement stays one click away, unedited. Keyed on flag_id,
so a new flag still renders with its own first sentence.
"""

import streamlit as st

from lib import ui

PLAIN = {
    "proxy_not_funnel": (
        "Shares of talk, not drop-off rates",
        "Every percentage is how often something is raised by people who chose to "
        "post. No funnel or user data was used, so none of it is a conversion rate."),
    "stage_a_underdetection": (
        "Drop-off A is under-reported by design",
        "Forgetting produces no complaint, so a low count for A · Did not come back "
        "does not mean it is small. Step 2's prioritisation check tests this."),
    "narrow_relevance_rubric": (
        "The relevance rule is narrow",
        "The barrier ranking describes what people say under this rule, not all "
        "decision talk. Price and delivery-and-trust barriers may be under-counted."),
    "gold_thresholds_failed": (
        "Two validation checks fail, and are reported",
        "Agreement with a human coder clears the usual bar for only 2 of 5 measurable "
        "barriers, and relevance recall is an estimate from a small sample."),
    "c10_unreliable": (
        "“Someone else's approval” is unreliable",
        "The machine read it as app permissions (κ 0.10). Any claim resting on it is a "
        "lead for interviews, not a finding."),
    "store_scrape_low_yield": (
        "Untargeted collection is mostly noise",
        "It adds volume, not signal, so the source mix is shown beside every "
        "per-source claim."),
    "min_n_floor": (
        "Under 30 posts: shown, never ranked",
        "Below 15 posts nothing is reported as a finding, in charts or in Ask AI "
        "answers. A barrier missing from a ranking may simply be thin."),
    "myntra_specific_share": (
        "About a third of the data is about Myntra",
        "Barriers tied to Myntra's own app (finding the item, availability, checkout) "
        "are scored on the Myntra posts only, a smaller pool."),
    "three_independent_source_types": (
        "Three independent sources, not four",
        "Play Store and App Store reviews share the same bias, so agreement between "
        "them is weaker evidence than two separate sources."),
    "segments_derived_not_observed": (
        "Segments are derived, not observed",
        "'Undecided' means a post raises an unresolved doubt, so doubt barriers cannot "
        "appear in some groups by definition. The ranking does not use that lift."),
    "no_monetary_incentive": (
        "Price cannot be fixed with a discount",
        "Price & timing is the second-largest barrier, but the research scope rules "
        "out monetary fixes. It has to be met with transparency, anchoring and timing."),
}

SEVERITY = {"binding": ("CHANGES THE READING", ui.BAD),
            "important": ("IMPORTANT", ui.WARN),
            "context": ("CONTEXT", ui.MUTED)}


def table(flags) -> None:
    """Render flags (flag_id, severity, statement, basis) as a two-column table."""
    hair, muted = ui.HAIR, ui.MUTED
    cells = []
    for _, f in flags.iterrows():
        stmt = str(f["statement"])
        title, impact = PLAIN.get(str(f.get("flag_id", "")),
                                  (stmt.split(". ")[0], ""))
        tag, col = SEVERITY.get(str(f["severity"]), (str(f["severity"]).upper(), muted))
        cells.append(
            f"<div style='padding:.65rem .8rem;border-top:1px solid {hair};"
            f"border-left:4px solid {col}'>"
            f"<div style='font-size:.6rem;font-weight:800;letter-spacing:.1em;"
            f"color:{col}'>{tag}</div>"
            f"<div style='font-weight:700;font-size:.92rem;margin-top:.15rem'>{title}"
            f"</div></div>"
            f"<div style='padding:.65rem .8rem;border-top:1px solid {hair};"
            f"font-size:.86rem;line-height:1.5'>{impact}"
            f"<details style='margin-top:.3rem'><summary style='font-size:.76rem;"
            f"color:{muted};cursor:pointer'>As recorded</summary>"
            f"<div style='font-size:.8rem;color:{muted};line-height:1.5;"
            f"margin-top:.25rem'>{stmt} <i>Source: {f['basis']}</i></div></details>"
            f"</div>")
    head = (f"padding:.45rem .8rem;font-size:.66rem;font-weight:800;letter-spacing:.1em;"
            f"color:{muted};border-top:1px solid {hair}")
    st.html(f"<div style='display:grid;grid-template-columns:minmax(190px,1fr) 2.4fr;"
            f"border:1px solid {hair};border-top:none;border-radius:8px;"
            f"overflow:hidden;margin:.3rem 0'>"
            f"<div style='{head}'>LIMIT</div>"
            f"<div style='{head}'>WHAT IT MEANS FOR THE FINDINGS</div>"
            + "".join(cells) + "</div>")
