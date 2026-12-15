"""How a cited analysis row is shown to a reader on the Ask AI page.

Two jobs, both display-only:

1. `humanise_row` turns one row of an analysis table into one plain sentence.
   Every table the analyst can cite has its own sentence. A table it does not
   know returns None and the page shows the row's name instead — never a dump
   of column names and record ids, which is what a reader saw before
   (`code C6 · n counterfactual 31 · n code 201 · share 0.15 · exemplar ids …`).

2. `example_quote` finds one thing a real person wrote that stands behind the
   number, so a figure arrives with a voice attached. The rule that matters:
   only text found WORD FOR WORD in the original post is put in quote marks.
   The classifier's `counterfactual_text` and `workaround_text` are often its
   own paraphrase (only 83 of 112 and 62 of 166 appear verbatim), so they are
   used only when they pass that check, and every quote is re-checked against
   `records.text_raw` here, at display time, whatever its origin.

Nothing here feeds the verifier: it reads the raw answer before any of this.
"""

from __future__ import annotations

import html
import json
import re
import sqlite3

from lib import framework as F
from lib import story as S

SOURCE_NAME = {"reddit": "Reddit", "youtube": "YouTube", "play": "Google Play review",
               "appstore": "App Store review", "curated": "Published research"}

OUTCOME = {"exit": "end with the shopper dropping the item",
           "defer": "end with the shopper putting the purchase off",
           "na": "state no outcome"}

QUOTE_MAX = 260        # characters; a quote is an illustration, not the record
LATIN_LANGS = ("en", "hi-Latn", "mixed")
MIN_GOOD = 45          # a quote shorter than this rarely says anything on its own
_CODE = re.compile(r"\b(?:[A-DZ]\d+(?:\.\d+)?|Z-99)\b")


# ---------------------------------------------------------------- formatting

def _pct(x) -> str:
    try:
        return f"{float(x) * 100:.0f}%"
    except (TypeError, ValueError):
        return ""


def _num(x) -> str:
    try:
        f = float(x)
    except (TypeError, ValueError):
        return str(x)
    return f"{int(f):,}" if f == int(f) else f"{f:.2f}"


def _stage(stage) -> str:
    return "Not tied to one stage" if stage == "Z" else S.stage_title(stage)


def _code_name(code: str) -> str:
    if "." in code:                                   # a sub-code: C2.4
        label = F.subcode_label(code.split(".")[0], code)
        if label and label != "no specific sub-code":
            return f"“{label}”"
    return S.name(code)


def _names_for_codes(text: str) -> str:
    """Generated text still carries ids ('C2 and C4 co-occur'); name them."""
    return _CODE.sub(lambda m: _code_name(m.group(0)), text)


# Column names the generator wrote into its own sentences, said plainly.
_JARGON = [
    (re.compile(r"co[‑-]occur at lift (\d+(?:\.\d+)?)"),
     lambda m: f"appear together {float(m.group(1)):.1f}× more often than chance"),
    (re.compile(r"\blift (\d+(?:\.\d+)?)"),
     lambda m: f"{float(m.group(1)):.1f}× chance"),
    (re.compile(r"\(n[ _]joint (\d+)\)"), lambda m: f"({m.group(1)} records together)"),
    (re.compile(r"\bn[ _]joint (\d+)"), lambda m: f"{m.group(1)} records together"),
    (re.compile(r"\bmean[ _]confidence\b"), lambda m: "average coding confidence"),
    (re.compile(r"at (0\.\d+) share"), lambda m: f"at {float(m.group(1)) * 100:.0f}%"),
]


def _plain_text(text) -> str:
    t = " ".join(str(text or "").split())
    for pat, fix in _JARGON:
        t = pat.sub(fix, t)
    t = re.sub(r"\b([a-z]+)_([a-z_]+)\b", lambda m: m.group(0).replace("_", " "), t)
    return html.escape(_names_for_codes(t).replace(" -- ", " — "))


# ---------------------------------------------------------------- sentences

def humanise_row(table: str, row: dict) -> str | None:
    """One plain sentence for a cited analysis row, or None if the table is
    unknown (the page then shows the row's name, not its columns)."""
    g = row.get
    try:
        if table == "analysis_code_prevalence":
            return (f"{S.name(g('code'))}: <b>{_num(g('n'))} of {_num(g('denominator'))}</b> "
                    f"records ({_pct(g('share'))}), from {_num(g('n_distinct_authors'))} "
                    f"different people across {_num(g('n_sources'))} sources")
        if table == "analysis_source_code":
            return (f"On {SOURCE_NAME.get(g('source'), g('source'))}: {S.name(g('code'))} in "
                    f"<b>{_num(g('n'))} of {_num(g('denominator'))}</b> records ({_pct(g('share'))})")
        if table == "analysis_segment_code_v2":
            return (f"{g('segment_name')}: {S.name(g('code'))} in <b>{_num(g('n'))} of "
                    f"{_num(g('denominator'))}</b> records in that group ({_pct(g('share'))})")
        if table == "analysis_cooccurrence":
            return (f"{S.name(g('code_a'))} and {S.name(g('code_b'))} appear together in "
                    f"<b>{_num(g('n_joint'))}</b> records — {float(g('lift')):.1f}× what "
                    f"chance would give")
        if table == "analysis_opportunity":
            rank = f"ranked #{_num(g('rank'))}" if g("rank") not in (None, "") else "not ranked"
            return (f"{S.name(g('code'))}: {rank}, opportunity score "
                    f"<b>{float(g('score')):.2f}</b>, on {_num(g('n'))} records")
        if table == "analysis_addressable":
            return (f"{g('label')}: <b>{_num(g('n'))}</b> records "
                    f"({_pct(g('share_of_corpus'))} of the corpus)")
        if table == "analysis_segment_recommendation":
            pick = " — the group the engine recommends building for" if g("recommended") else ""
            return (f"{g('segment_name')}: <b>{_num(g('n'))}</b> records, "
                    f"{_pct(g('share'))} of the addressable discussion{pick}")
        if table == "analysis_method_flags":
            # Shown whole (the longest is ~430 characters): a limitation cut
            # off mid-word reads as a fault in the page, not in the data.
            return html.escape(str(g("statement") or "").replace(" -- ", " — "))

        if table == "analysis_counterfactuals":
            return (f"{S.name(g('code'))}: <b>{_num(g('n_counterfactual'))} of "
                    f"{_num(g('n_code'))}</b> records ({_pct(g('share'))}) say what "
                    f"would have made them buy")
        if table == "analysis_workaround":
            effort = (f", average effort {float(g('mean_effort')):.1f} on a 1–3 scale"
                      if g("mean_effort") is not None else "")
            return (f"{S.name(g('code'))}: <b>{_num(g('n_with_workaround'))} of "
                    f"{_num(g('n_code'))}</b> records ({_pct(g('share'))}) describe "
                    f"working around it{effort}")
        if table == "analysis_evidence_strength":
            return (f"{S.name(g('code'))}: evidence strength <b>{float(g('composite')):.2f}</b> "
                    f"on a 0–1 scale, from {_num(g('n'))} records — "
                    f"{_pct(g('counterfactual_rate'))} say what would have made them buy, "
                    f"{_pct(g('workaround_rate'))} describe a workaround")
        if table == "analysis_stage_outcome":
            return (f"{_stage(g('stage'))}: <b>{_num(g('n'))} of {_num(g('denominator'))}</b> "
                    f"records ({_pct(g('share'))}) {OUTCOME.get(g('outcome'), 'have no outcome')}")
        if table == "analysis_stage_inversion":
            fragile = " The order is fragile." if g("fragile") else ""
            if g("stage") == g("leader"):
                return (f"{_stage(g('stage'))} leads every other stage, with "
                        f"<b>{_num(g('n'))}</b> records ({_pct(g('share'))}).{fragile}")
            return (f"{_stage(g('stage'))}: <b>{_num(g('n'))}</b> records ({_pct(g('share'))}) "
                    f"against {_num(g('leader_n'))} for {_stage(g('leader'))}. It would have "
                    f"to be under-counted {float(g('inversion_factor')):.1f}× to take the "
                    f"lead.{fragile}")
        if table == "analysis_subcode":
            sub = F.subcode_label(g("theme"), g("subcode"))
            thin = " — too few to read on their own" if g("below_min_n") else ""
            return (f"Within {S.name(g('theme'))}: “{html.escape(sub)}” in "
                    f"<b>{_num(g('n'))} of {_num(g('n_theme'))}</b> records "
                    f"({_pct(g('share'))}){thin}")
        if table == "analysis_weight_sensitivity":
            lo, hi = _num(g("p05_rank")), _num(g("p95_rank"))
            span = f"rank {lo}" if lo == hi else f"ranks {lo}–{hi}"
            return (f"{S.name(g('code'))}: ranked #1 in <b>{_pct(g('top_share'))}</b> and "
                    f"in the top 3 in {_pct(g('top3_share'))} of {_num(g('n_draws'))} "
                    f"random re-weightings (usually {span})")
        if table == "analysis_gold_agreement":
            if not g("measurable"):
                return (f"{S.name(g('code'))}: not checked against the human coder — only "
                        f"{_num(g('gold_n'))} hand-labelled examples, below the 5 needed")
            return (f"{S.name(g('code'))}: the model and the human coder agree on "
                    f"<b>{_pct(g('agreement'))}</b> of {_num(g('gold_pool_n'))} hand-labelled "
                    f"records (κ {float(g('kappa')):.2f}, rated {html.escape(str(g('verdict')))})")
        if table == "analysis_cluster_code":
            return (f"Blind cluster {_num(g('cluster_id'))}: <b>{_num(g('n'))} of "
                    f"{_num(g('cluster_size'))}</b> of its records were coded {S.name(g('code'))}")
        if table == "cluster_labels":
            return (f"Without the codebook, the clustering found a group of "
                    f"<b>{_num(g('size'))}</b> records it called “{html.escape(str(g('label')))}”: "
                    f"{html.escape(str(g('description') or ''))}")
        if table == "insights":
            return _plain_text(g("statement"))
        if table == "hypotheses":
            first = str(g("statement") or "").split("Mechanism:")[0]
            return (f"{_plain_text(first)} Supported by <b>{_num(g('supporting_n'))}</b> "
                    f"records from {_num(g('source_diversity'))} sources.")
    except (TypeError, ValueError, KeyError):
        pass
    return None


# ---------------------------------------------------------------- quotes

def _ids(value) -> list[str]:
    if not value:
        return []
    s = str(value).strip()
    if s.startswith("["):
        try:
            return [str(x) for x in json.loads(s)]
        except ValueError:
            return []
    return [x.strip() for x in s.split(",") if x.strip()]


def _around(raw: str, phrase: str) -> str | None:
    """The phrase widened to its sentence, cut to QUOTE_MAX. Verbatim or None."""
    if not phrase or len(phrase.strip()) < 12:
        return None
    at = raw.lower().find(phrase.strip().lower())
    if at < 0:
        return None
    end_of = at + len(phrase.strip())
    start = max((raw.rfind(c, 0, at) for c in ".!?\n"), default=-1) + 1
    stops = [i for i in (raw.find(c, end_of) for c in ".!?\n") if i >= 0]
    end = (min(stops) + 1) if stops else len(raw)
    if end - start > QUOTE_MAX:                       # keep the phrase, trim around it
        end_of = min(end_of, at + QUOTE_MAX)          # a span can itself be too long
        start = max(start, at - 60) if end_of - at < QUOTE_MAX else at
        end = min(end, max(end_of, start + QUOTE_MAX))
        # Never stop mid-word. Spaces, not isalnum(): Devanagari vowel signs
        # are not alphanumeric, so that test cut Hindi words in half.
        while end < len(raw) and end > end_of and not raw[end].isspace():
            end -= 1
        while 0 < start < at and not raw[start - 1].isspace():
            start += 1
    text = " ".join(raw[start:end].split())
    lead = "…" if start > 0 and raw[start - 1] not in ".!?\n" else ""
    tail = "…" if end < len(raw) and raw[end - 1] not in ".!?\n" else ""
    return lead + text + tail


def _candidates(con: sqlite3.Connection, table: str, row: dict) -> tuple[list[str], list[str], str | None]:
    """(record ids in order of preference, codes whose span may be quoted,
    a record_meta text column to try first)."""
    g = row.get
    code = g("code")
    by_code = ("SELECT c.record_id FROM classifications c {join} WHERE c.code = ? {extra} "
               "ORDER BY c.confidence DESC, c.record_id LIMIT 40")

    def q(sql: str, params: tuple) -> list[str]:
        return [r[0] for r in con.execute(sql, params)]

    if table == "analysis_counterfactuals":
        more = q(by_code.format(join="JOIN record_meta m USING(record_id)",
                                extra="AND m.counterfactual = 1"), (code,))
        ids = _ids(g("exemplar_ids"))
        return ids + [i for i in more if i not in ids], [code], "counterfactual_text"
    if table == "analysis_workaround":
        ids = q(by_code.format(join="JOIN record_meta m USING(record_id)",
                               extra="AND m.workaround = 1"), (code,))
        return ids, [code], "workaround_text"
    if table == "cluster_labels":
        return _ids(g("exemplar_ids")), [], None
    if table == "hypotheses":
        return _ids(g("verbatim_ids")), _ids(g("codes")), None
    if table == "analysis_cooccurrence":
        ids = q("SELECT a.record_id FROM classifications a JOIN classifications b "
                "USING(record_id) WHERE a.code = ? AND b.code = ? "
                "ORDER BY a.confidence + b.confidence DESC, a.record_id LIMIT 40",
                (g("code_a"), g("code_b")))
        return ids, [g("code_a"), g("code_b")], None
    if table == "analysis_source_code":
        ids = q(by_code.format(join="JOIN records r USING(record_id)",
                               extra="AND r.source = ?"), (code, g("source")))
        return ids, [code], None
    if table == "analysis_subcode" and g("subcode") not in (None, "", "unclear"):
        ids = q("SELECT record_id FROM subcodes WHERE subcode = ? "
                "ORDER BY confidence DESC, record_id LIMIT 40", (g("subcode"),))
        return ids, [g("theme")], None
    if table in ("analysis_code_prevalence", "analysis_opportunity",
                 "analysis_evidence_strength", "analysis_weight_sensitivity") and code:
        return q(by_code.format(join="", extra=""), (code,)), [code], None
    return [], [], None


def example_quote(con: sqlite3.Connection | None, table: str, row: dict,
                  skip: set[str] | frozenset = frozenset()) -> dict | None:
    """One verbatim line from a real post behind this row, or None.

    `skip` holds record ids the answer already quotes, so the same words are
    not shown twice on one screen."""
    if con is None:
        return None
    try:
        ids, codes, meta_col = _candidates(con, table, row)
        seen = []
        for rid in ids:
            if rid in skip:
                continue
            rec = con.execute("SELECT text_raw, source, source_url, text_available, lang "
                              "FROM records WHERE record_id = ?", (rid,)).fetchone()
            if not rec or not rec[3]:
                continue
            meta = None
            if meta_col:
                hit = con.execute(f"SELECT {meta_col} FROM record_meta WHERE record_id = ?",
                                  (rid,)).fetchone()
                meta = hit[0] if hit else None
            spans = []
            if codes:
                marks = ",".join("?" * len(codes))
                spans = [r[0] for r in con.execute(
                    f"SELECT evidence_span FROM classifications WHERE record_id = ? "
                    f"AND code IN ({marks}) ORDER BY confidence DESC", (rid, *codes))]
            else:
                spans = [rec[0][:QUOTE_MAX]]
            seen.append((rid, rec, meta, spans))

        # Most readers of this page read Latin script, so English and Hinglish
        # quotes come first; a Devanagari quote is still used when nothing
        # else fits. Stable sort: within a group the confidence order holds.
        seen.sort(key=lambda x: 0 if x[1][4] in LATIN_LANGS else 1)

        def found(rid, rec, text):
            return {"quote": html.escape(text), "record_id": rid,
                    "source": rec[1] or "", "url": rec[2] or ""}

        # Pass 1: the person's own words for what would have made them buy (or
        # how they worked around it) — the thing the figure actually counts.
        for rid, rec, meta, _ in seen:
            text = _around(rec[0] or "", meta) if meta else None
            if text:
                return found(rid, rec, text)
        # Pass 2: a coded span long enough to say something; pass 3: any.
        for floor in (MIN_GOOD, 0):
            for rid, rec, _, spans in seen:
                for p in spans:
                    text = _around(rec[0] or "", p) if p else None
                    if text and len(text) >= floor:
                        return found(rid, rec, text)
    except sqlite3.Error:
        return None
    return None
