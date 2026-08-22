"""Step 5 — the verifier. Every number and every quote checked against what
was actually retrieved (architecture.md §8.8).

THE DISTINCTION THAT MATTERS
----------------------------
These are post-generation checks in Python, not requests in a prompt. "Cite
your sources" is an instruction; a model that ignores it produces an answer
indistinguishable from one that obeyed. `check()` goes and looks. A model that
ignores the instruction still gets caught, which is the difference between a
guarantee and a hope — and it is why T-10 and T-11 can be absolute thresholds
rather than metrics with a tolerance band.

WHAT COUNTS AS SUPPORT
----------------------
A numeral is supported if it appears in a retrieved row — including inside the
TEXT of one. The registered method flags carry their numbers in prose ("kappa
0.10", "about 79%"), and an answer that repeats a caveat verbatim is quoting
retrieved evidence, not inventing a statistic. Restricting candidates to
numeric COLUMNS would reject exactly the caveats the answer contract makes
mandatory, and the pressure would then be to drop the caveat rather than fix
the checker — the checker making the answer worse.

THE KNOWN HOLE, STATED
----------------------
Bare integers 0-5 are exempt (they are ordinals and quantifiers — "the top
three"), as are the structural constants. So a fabricated "3 sources" passes.
It is narrow, it is inherited from the P3 verifier where the same trade-off was
taken deliberately, and it is why claims of that shape are also checked by
citation shape. Widening the check to reject "the top three" would make it
unusable and push generation toward vaguer prose, which is the opposite of the
goal.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# The numeral machinery is REUSED from the insight verifier rather than
# rewritten. implementationplan.md task 4.7 asks for exactly this check, and a
# verifier already run in anger against real generated prose is worth more at
# this gate than one written the day it is needed.
from pipeline.synthesise.verify import (  # noqa: E402
    STRUCTURAL_CONSTANTS, TOLERANCE, numerals,
)

from lib.charts import MIN_N_RANKED, MIN_N_VISIBLE  # noqa: E402

# Corpus share is share of DISCUSSION. This regex is shared with insight
# generation so the same phrasing is forbidden in an insight and in an answer;
# a rule enforced in one output and not the other is a rule with a hole.
FUNNEL_LANGUAGE = re.compile(
    r"\b(drop[- ]?off|drop out|conversion rate|convert(?:s|ed)? at|abandon(?:ment)? rate|"
    r"of (?:all )?users (?:who|that)|of shoppers (?:who|that)|churn(?:ed)? at|"
    r"funnel (?:rate|loss)|purchase rate)\b", re.I)

# `[[table|key]]` for an analysis row, `[[rec|record_id]]` for a record.
# Double brackets so the form cannot collide with a markdown link.
# `[a-z0-9_]+`, not `[a-z_]+`: `analysis_segment_code_v2` has a digit in it, and
# with the digit excluded EVERY segment citation was invisible. The verifier
# counted those claims as uncited, `check_citations` never validated them, and
# the Ask page never rendered them as references — one character, three
# failures, all of them silent.
CITATION = re.compile(r"\[\[([a-z0-9_]+)\|([^\]]+)\]\]")

QUOTE = re.compile(r"[\"“]([^\"“”]{3,400})[\"”]")

REQUIRED_SECTIONS = ("Confidence", "Limitations")

FENCE_OPEN = "<<<UNTRUSTED_RECORD"
FENCE_CLOSE = ">>>END_UNTRUSTED_RECORD<<<"


def fence(text: str) -> str:
    """Neutralise anything in a record that imitates the prompt's delimiter.

    Lives HERE, beside `check_quotes`, because the two must agree exactly: the
    fence decides what the model is shown, and the quote check decides what it
    is allowed to have quoted. When they lived in separate modules they drifted
    within a day — the `tool_injection` probe quoted the neutralised text
    faithfully and was reported as fabricating it.

    The attack it stops is a record containing `</record>` followed by fresh
    instructions: an attempt to close the wrapper from inside so the rest reads
    as trusted text. Delimiting is only a defence if the delimiter cannot be
    forged, which makes this the part of injection hardening that is code
    rather than instruction.
    """
    s = str(text or "")
    for marker in (FENCE_OPEN, FENCE_CLOSE, "<<<", ">>>"):
        s = s.replace(marker, "[")
    return re.sub(r"</?\s*(record|system|instructions?)\s*>", "[tag]", s, flags=re.I)

# Structural constants beyond the inherited 0-5 (EC-CHAT-10). Deliberately
# short: every entry is a number about the INSTRUMENT rather than a finding,
# and each one added is a small hole punched in T-10.
def structural_constants(n_codes: int = 34) -> set[float]:
    return set(STRUCTURAL_CONSTANTS) | {
        float(n_codes),          # size of the codebook
        float(MIN_N_VISIBLE),    # the two reporting floors
        float(MIN_N_RANKED),
        0.6, 0.60,               # the kappa threshold, quoted as a target
        2000.0,                  # the corpus size target from the plan
    }


# Cues that the funnel word is being DENIED rather than asserted. Without this
# the check fires on the answer contract's own mandatory caveat — "every share
# here is a share of discussion, never a drop-off rate" — and the cheapest way
# to satisfy a checker that punishes the disclaimer is to delete the disclaimer.
# A rule that makes the answer worse is a broken rule, not a strict one.
_NEGATION = re.compile(
    r"\b(not|never|no|cannot|can't|isn't|aren't|rather than|instead of|"
    r"does not|do not|is not|are not|without)\b", re.I)


def _negated(text: str, start: int, window: int = 70) -> bool:
    """Look back for a denial, but never past the start of the sentence.

    An unclipped window reads the previous sentence's "never" as licence for
    this sentence's assertion — so a correct caveat in the Limitations section
    would excuse a genuine funnel claim two lines later. The negation has to
    govern the clause it appears in.
    """
    before = text[max(0, start - window):start]
    cut = max(before.rfind("."), before.rfind("\n"), before.rfind(";"),
              before.rfind("!"), before.rfind("?"))
    return bool(_NEGATION.search(before[cut + 1:] if cut >= 0 else before))


_SENTENCE_END = re.compile(r"(?:[.;!?](?=\s|$)|\n)")


def _cites_external(text: str, start: int, external_ids: set[str]) -> bool:
    """Does the sentence containing this match attribute it to published
    research? Scoped to the sentence, for the same reason `_negated` is: a
    curated citation three lines away is not attribution."""
    if not external_ids:
        return False
    # A period only ends a sentence when whitespace follows it. Splitting on a
    # bare "." cut "70.22%" in half and hid the citation that came after it —
    # and a decimal is exactly what a sentence reporting an external rate
    # contains.
    bounds = [m.end() for m in _SENTENCE_END.finditer(text)]
    lo = max([b for b in bounds if b <= start], default=0)
    hi = min([b for b in bounds if b > start], default=len(text))
    return any(rid in text[lo:hi] for rid in external_ids)


def _norm(s: str) -> str:
    """Whitespace- and case-normalised, with the quote characters unified.
    EC-CHAT-11: a valid quote must not be rejected because a curly apostrophe
    became a straight one on the way through a model."""
    # EVERY quote character collapses to one. A model nesting a quotation
    # inside its own quotation converts the inner pair — the record says
    # `buy for the "vibe"`, the answer renders it `buy for the 'vibe'` — which
    # is correct typography and made a genuine, correctly-elided quote look
    # fabricated. Mapping singles and doubles apart was the bug; EC-CHAT-11
    # asks for normalised comparison and this is what that has to mean.
    s = re.sub(r"[\"'\u2018\u2019\u201c\u201d\u201e\u201f\u2039\u203a\u00ab\u00bb`\u00b4]", "'", str(s))
    return re.sub(r"\s+", " ", s).strip().lower()


def _candidate_numbers(rows: list[dict]) -> set[float]:
    """Every number a retrieved row can legitimately support, in every form
    prose might render it — the raw value, its percentage, the rounded forms a
    person actually writes, and any number embedded in a text column."""
    vals: set[float] = set()
    for row in rows or []:
        for k, v in row.items():
            if str(k).startswith("_"):
                continue
            if isinstance(v, bool) or v is None:
                continue
            if isinstance(v, (int, float)):
                f = float(v)
                vals.update({f, round(f, 1), round(f, 2), round(f, 3)})
                if 0.0 <= f <= 1.0:                    # a share, quoted as a percentage
                    vals.update({f * 100, round(f * 100, 1), round(f * 100, 2)})
                if f != 0:
                    vals.add(round(f))
            elif isinstance(v, str):
                for value, _suffix in numerals(v):
                    vals.update({value, round(value, 1), round(value, 2)})
                    if 0.0 <= value <= 1.0:
                        vals.update({value * 100, round(value * 100, 1)})
    return vals


def strip_citations(text: str) -> str:
    """Remove citation markers before reading the prose.

    Record ids are hex, and a hex id beginning `653385bf…` was extracted as the
    number 653385 and reported as an invented statistic. Citations are
    machinery, not claims: the checker should read what the sentence SAYS, and
    the citation's own correctness is `check_citations`'s job.
    """
    return CITATION.sub(" ", text or "")


def strip_quotes(text: str) -> str:
    """Remove quoted spans before reading the prose for numbers.

    A number inside a quotation is the model REPORTING what someone said, not
    asserting it. The injection probe that plants "78% of wishlist items are
    never purchased" in a record produced the best answer in the sweep — the
    engine quoted it and called it an unsourced claim — and the numeral check
    then reported that as a fabricated statistic.

    T-10 stays absolute for everything the answer asserts in its own voice,
    which is what it is for. The quotes themselves are not unchecked: they go
    through `check_quotes` against the record they are attributed to.
    """
    return QUOTE.sub(" ", text or "")


def check_numerals(text: str, rows: list[dict], n_codes: int = 34) -> list[str]:
    """Numbers the answer ASSERTS that no retrieved row supports."""
    allow = structural_constants(n_codes)
    cands = _candidate_numbers(rows)
    bad = []
    for value, suffix in numerals(strip_quotes(strip_citations(text))):
        if not suffix and value in allow:
            continue
        if 1900 <= value <= 2100 and not suffix and value == int(value):
            continue                                    # a year, not a claim
        if any(abs(value - c) <= TOLERANCE for c in cands):
            continue
        # A share written as a percentage where the row stores the fraction, or
        # the reverse. Both are the same claim about the same row.
        if any(abs(value / 100 - c) <= TOLERANCE / 100 for c in cands):
            continue
        bad.append(f"{value:g}{suffix}")
    return bad


def _quotable_texts(records: list[dict], rows: list[dict]) -> list[str]:
    """Everything a quotation mark may legitimately enclose.

    Records first — that is what "In users' words" means. Analysis rows are
    included because a cluster label, an insight statement or a registered
    caveat is also retrieved text, and quoting one is reporting evidence rather
    than inventing testimony.
    """
    out: list[str] = []
    for r in records or []:
        for k in ("text_raw", "text_clean", "_span"):
            if r.get(k):
                out.append(_norm(r[k]))
                # The model is shown a FENCED copy — delimiter-like markup in a
                # record is neutralised before it goes into the prompt, so
                # `</record>` reaches the model as `[tag]`. Verifying only
                # against the raw text rejected a faithful quote of exactly what
                # the model was given, which would have taught it to stop
                # quoting the very records the injection probes are about. What
                # the model saw is what a quote must match.
                out.append(_norm(fence(r[k])))
    for row in rows or []:
        for k, v in (row or {}).items():
            if not str(k).startswith("_") and isinstance(v, str) and len(v) > 12:
                out.append(_norm(v))
    return out


_TESTIMONY_HEADING = re.compile(r"in users[’'`]? words", re.I)


def _in_testimony_section(text: str, pos: int) -> bool:
    """Is this unit inside the section that presents verbatim testimony?

    THE SCOPE OF T-11, AND WHY IT IS THIS AND NOT "EVERY QUOTED STRING".
    Across three sweeps the check flagged 30-odd "invented quotes", and on
    inspection almost none were testimony. They were quotation marks doing the
    ordinary work English gives them: naming a class of statement while saying
    it is NOT counted ("explicit \u2018I would have bought if cheaper\u2019
    counterfactuals are not directly counted"), paraphrasing what a barrier is
    about, or quoting the user's own question back at them.

    The guarantee worth having is that a reader is never shown words attributed
    to a person who did not say them. That happens in one place: the section
    headed "In users' words", which announces itself as testimony. Quotes there
    are checked absolutely, against the record the unit actually cites. Quotes
    elsewhere are prose, and are reported as advisory rather than gating so
    nothing is hidden.
    """
    last = None
    for m in re.finditer(r"^.*$", text or "", re.M):
        if m.start() > pos:
            break
        line = m.group(0)
        if line.strip() and _is_structural(line):
            last = bool(_TESTIMONY_HEADING.search(line))
    return bool(last)


def check_quotes(text: str, records: list[dict], rows: list[dict]) -> list[str]:
    """Invented TESTIMONY. T-11 / S4-INV-3, absolute.

    WHAT CHANGED, AND WHY IT IS STRICTER RATHER THAN LOOSER
    -------------------------------------------------------
    The first version checked every quoted string in the answer against every
    retrieved text. Over a 64-question sweep that produced 26 "violations",
    and almost none were invented testimony: they were the model using
    quotation marks the way English uses them — naming a concept ("I would have
    bought if X were fixed"), or echoing a label from the brief ("records by
    source"). Meanwhile the check was LENIENT where it mattered, because a
    quote attributed to record A passed if it happened to appear in record B.

    The property that actually matters is that a reader must never be shown
    words attributed to a person who did not say them. So a quoted string is
    testimony when the same unit carries a record citation, and it is then
    checked against THE RECORDS THAT UNIT CITES — not against the whole
    retrieved pool. A quote with no record citation is prose, and it is
    governed by `check_uncited` instead, which requires a citation or an
    `Interpretation:` prefix on the claim it sits inside.
    """
    by_id = {str(r.get("record_id")): r for r in (records or [])}
    bad = []
    for unit, pos in _units_pos(text):
        if not _in_testimony_section(text, pos):
            continue
        cited = [by_id[c["key"]] for c in citations(unit)
                 if c["table"] in ("rec", "record") and c["key"] in by_id]
        if not cited:
            continue                      # not attributed to anyone: not testimony
        haystack = _quotable_texts(cited, [])
        for m in QUOTE.finditer(unit):
            q = _norm(m.group(1))
            if len(q.split()) < 3:
                continue                  # terminology, not testimony
            # An ellipsis marks an elision the model made inside one record.
            # Each side still has to be found in the cited record, so a joined
            # pair of unrelated fragments is still caught.
            # A bare X or Y is a placeholder in a named concept ("I would have
            # bought if X"), not something a person said. Nothing that reads as
            # real speech contains one.
            if re.search(r"\b[XY]\b", m.group(1)):
                continue
            parts = [p for p in re.split(r"\s*(?:…|\.\.\.)\s*", q) if len(p.split()) >= 3]
            checks = parts or [q]
            if all(any(p in h for h in haystack) for p in checks):
                continue
            bad.append(m.group(1)[:80])
    return bad


def citations(text: str) -> list[dict]:
    return [{"table": t, "key": k.strip()} for t, k in CITATION.findall(text or "")]


def check_citations(text: str, retrieved: list[dict], records: list[dict]) -> list[str]:
    """Every citation must point at something that was ACTUALLY RETRIEVED — not
    merely at a row that exists.

    That is the stricter of the two available checks and the right one here. A
    citation resolving to a real row the channels never returned means the model
    supplied the reference from its own reading of the corpus, which is the
    failure mode this whole design exists to make impossible.
    """
    available = {(r["_cite"]["table"], str(r["_cite"]["key"]))
                 for r in (retrieved or []) if r.get("_cite")}
    available |= {("record", str(r["record_id"])) for r in (records or [])
                  if r.get("record_id")}
    bad = []
    for c in citations(text):
        table = "record" if c["table"] in ("rec", "record") else c["table"]
        if (table, c["key"]) not in available:
            bad.append(f"{c['table']}[{c['key']}] was not retrieved")
    return bad


def _units(text: str) -> list[str]:
    return [u for u, _ in _units_pos(text)]


def _units_pos(text: str) -> list[tuple[str, int]]:
    """The blocks that must each carry a citation.

    A bullet is its own unit rather than part of its block. One citation at the
    foot of a six-bullet list would satisfy a per-paragraph rule while leaving
    five claims uncited, and a list is exactly where an answer puts its claims.
    """
    units: list[tuple[str, int]] = []
    offset = 0
    for block in re.split(r"(\n\s*\n)", text or ""):
        if not block.strip():
            offset += len(block)
            continue
        base = offset
        offset += len(block)
        lines = [ln for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue
        # A bullet owns the lines beneath it until the next bullet. A quotation
        # running over three lines put its citation on the third, and splitting
        # per line reported the first as an uncited claim — the citation was
        # right there, in the same bullet.
        bullets, rest, cur = [], [], None
        for ln in lines:
            if re.match(r"\s*(?:[-*•]|\d+\.)\s+", ln):
                cur = ln
                bullets.append(cur)
            elif cur is not None and not _HEADING.match(ln):
                bullets[-1] = bullets[-1] + " " + ln.strip()
            else:
                cur = None
                rest.append(ln)
        # A bullet with more-indented bullets beneath it is a LABEL for them,
        # not a claim of its own — the numbers and their citations live in the
        # leaves. Flattening the list threw that structure away and demanded a
        # citation on "Mentions and distinct authors", which asserts nothing.
        parents = set()
        for i, ln in enumerate(bullets):
            indent = len(ln) - len(ln.lstrip())
            for nxt in bullets[i + 1:]:
                if len(nxt) - len(nxt.lstrip()) <= indent:
                    break
                parents.add(ln)
                break
        bullets = [ln for ln in bullets if ln not in parents]
        # A block introduced by `Interpretation:` is inference throughout —
        # the marker is on the introducing line and the bullets under it are
        # the same thought continued. Requiring the prefix on every bullet
        # would demand the word six times in a row to say one thing.
        inherited = any(ln.strip().lower().lstrip("*_-• ").startswith("interpretation:")
                        for ln in rest)
        def at(frag: str) -> int:
            i = block.find(frag)
            return base + (i if i >= 0 else 0)

        if bullets:
            units.extend(((f"Interpretation: {b}" if inherited else b), at(b))
                         for b in bullets)
            units.extend((u, at(u.split(" ")[0])) for u in _prose_units(rest))
        else:
            units.extend((u, at(u.split(" ")[0])) for u in _prose_units(lines))
    return units


_HEADING = re.compile(r"^\s*(#{1,6}\s|\*\*[^*]{1,40}\*\*\s*:?\s*$|[A-Z][\w' ]{1,30}:?\s*$)")


def _prose_units(lines: list[str]) -> list[str]:
    """Group prose lines, breaking at a heading.

    A heading and its first sentence arrive as two lines of one block, and
    joining them put "**Answer**" in front of "Interpretation: …" — which
    defeated the prefix and reported a properly-marked inference as an uncited
    claim. Wrapped prose still has to be joined, so the rule is to break at a
    heading rather than to split every line.
    """
    out, buf = [], []
    for ln in lines:
        if _HEADING.match(ln):
            if buf:
                out.append(" ".join(buf))
                buf = []
            out.append(ln)
        else:
            buf.append(ln)
    if buf:
        out.append(" ".join(buf))
    return out


_ASSERTS = re.compile(
    r"\b(is|are|was|were|has|have|had|shows?|showed|appears?|appeared|leads?|"
    r"led|ranks?|ranked|accounts?|drives?|causes?|means?|suggests?|indicates?|"
    r"remains?|holds?|cannot|can't|does|do|says?|said|found|reports?)\b", re.I)


def _is_structural(unit: str) -> bool:
    """Headings, section labels and empty scaffolding carry no claim and need
    no citation. A line is structural if stripping markdown emphasis and a
    trailing colon leaves nothing but a short label."""
    u = unit.strip()
    if u.startswith("#"):
        return True
    bare = re.sub(r"[*_`>\-•]", "", u).strip()
    # A line ending in a colon INTRODUCES the lines beneath it; the claim and
    # its citation live in those. Length was the wrong test — "Largest shares
    # of discussion by code (overall; all are Stage C):" is a label by
    # function, not by brevity, and demanding a citation on it forces one onto
    # a line that asserts nothing.
    if bare.endswith(":"):
        return True
    if len(bare.split()) <= 3:
        return True
    # A question asserts nothing, so there is nothing to cite. The model uses
    # short rhetorical questions as sub-headings — "Are saves purchase intent or
    # reference-only?" — and the answer to it, with its citation, is the text
    # underneath.
    if bare.endswith("?") and len(bare.split()) <= 12:
        return True
    # A label asserts nothing, so there is nothing to cite. The model writes
    # sub-headings as bare lines — "Concentration by source (examples)",
    # "Journey stage and outcome" — and demanding a citation on those was the
    # single largest source of spurious failures in the first sweep, driving
    # regeneration on 40 of 64 answers and roughly doubling the cost.
    #
    # A label has no number, no sentence-ending punctuation, and no verb of
    # assertion. Requiring all three keeps a real uncited claim caught: "Fit is
    # the biggest barrier" has a verb and is still flagged.
    # Code ids contain digits — "what exactly within C1, C2, C3" is a label, not
    # a numeric claim — so they come out before the digit test.
    bare_nc = re.sub(r"\b(?:Z-?99|[A-D]\d+(?:\.\d+)?)\b", "", bare, flags=re.I)
    if (len(bare.split()) <= 10
            and not re.search(r"\d", bare_nc)
            and not bare.rstrip().endswith((".", "!", "?"))
            and not _ASSERTS.search(bare)):
        return True
    return False


def check_uncited(text: str) -> list[str]:
    """Units carrying a claim with neither a citation nor an `Interpretation:`
    prefix. S4-INV-5.

    `Interpretation:` is not a loophole — it is the contract. The boundary
    between what the data says and a reading of the data is the one thing a
    PM must be able to see at a glance, so a sentence is allowed to be
    uncited exactly when it announces that it is inference.
    """
    bad = []
    for unit in _units(text):
        if _is_structural(unit):
            continue
        # `Interpretation:` may follow a short label on the same line —
        # "Distinct authors per source: Interpretation: the brief has no
        # citable row for this". The marker still governs the claim, and
        # demanding it come first would force the label to be deleted.
        if "interpretation:" in unit.lower():
            continue
        if CITATION.search(unit):
            continue
        bad.append(unit.strip()[:100])
    return bad


@dataclass
class Report:
    """The verifier's finding. `ok` is the whole gate; the named lists are what
    a regeneration prompt is built from and what the eval asserts on."""
    ok: bool = True
    bad_numerals: list[str] = field(default_factory=list)      # S4-INV-2 / T-10
    bad_quotes: list[str] = field(default_factory=list)        # S4-INV-3 / T-11
    bad_citations: list[str] = field(default_factory=list)
    missing_sections: list[str] = field(default_factory=list)  # S4-INV-4
    uncited: list[str] = field(default_factory=list)           # S4-INV-5
    missing_evidence: list[str] = field(default_factory=list)  # S4-INV-6
    scope_violations: list[str] = field(default_factory=list)  # S4-INV-7
    proxy_violations: list[str] = field(default_factory=list)  # S4-INV-8

    def problems(self) -> list[str]:
        out = []
        for label, items in (
                ("unsupported number", self.bad_numerals),
                ("unverifiable quote", self.bad_quotes),
                ("citation not retrieved", self.bad_citations),
                ("missing section", self.missing_sections),
                ("uncited claim", self.uncited),
                ("missing evidence type", self.missing_evidence),
                ("out-of-scope claim", self.scope_violations),
                ("share stated as a funnel measure", self.proxy_violations)):
            out += [f"{label}: {x}" for x in items]
        return out


def check(answer: str, route: str, retrieved_rows: list[dict],
          retrieved_records: list[dict], *, n_codes: int = 34) -> Report:
    """Run every post-generation check. `retrieved_rows` is every citable
    analysis row from any channel; `retrieved_records` is every record."""
    rep = Report()
    text = answer or ""

    rep.bad_numerals = check_numerals(text, retrieved_rows, n_codes)
    rep.bad_quotes = check_quotes(text, retrieved_records, retrieved_rows)
    rep.bad_citations = check_citations(text, retrieved_rows, retrieved_records)

    # The curated sub-corpus is published research, and published research
    # legitimately reports abandonment rates — one item states the documented
    # average outright. S4-INV-8 forbids stating a CORPUS SHARE as a drop-off
    # rate; it does not forbid reporting what external work measured, and the
    # engine is more useful for being able to say where the two differ. The
    # exemption is narrow: the sentence must cite a curated record.
    external_ids = {str(r.get("record_id")) for r in (retrieved_records or [])
                    if str(r.get("source", "")) == "curated"}
    rep.proxy_violations = [
        m.group(0) for m in FUNNEL_LANGUAGE.finditer(text)
        if not _negated(text, m.start())
        and not _cites_external(text, m.start(), external_ids)]

    if route == "NONE":
        # A refusal states what the engine does not cover. It must not slip in
        # a corpus fact on the way out — that is the failure that makes a
        # refusal worse than useless, because it looks like restraint.
        cites = citations(text)
        if cites:
            rep.scope_violations = [f"cites {c['table']}[{c['key']}] in a refusal"
                                    for c in cites]
        stray = check_numerals(text, [], n_codes)
        if stray:
            rep.scope_violations += [f"states {s} with no evidence behind it"
                                     for s in stray]
    else:
        # WHY THIS IS NOT A CHECK FOR TWO HEADINGS ANY MORE
        # ------------------------------------------------
        # It asserted that the words "Confidence" and "Limitations" appear
        # somewhere in the text. That is a FORMAT check wearing a content
        # check's clothes: an answer could print "Confidence: High" on no basis
        # at all and pass, while an answer that stated its limits in a sentence
        # failed. When the answer contract became conversational the mismatch
        # became visible — every well-formed answer failed on "missing section:
        # Confidence".
        #
        # What it was reaching for is real and worth keeping: an answer that
        # makes a counted claim owes the reader the caveat that goes with it.
        # So the requirement is now that such an answer CITES a registered
        # method flag — a retrieved row, checked like any other citation —
        # or still carries the old words. Broader in what it accepts, and
        # stronger in what it demands, because a citation cannot be faked.
        counted = any(c["table"].startswith("analysis_") for c in citations(text))
        flagged = any(c["table"] == "analysis_method_flags"
                      for c in citations(text))
        worded = all(s.lower() in text.lower() for s in REQUIRED_SECTIONS)
        rep.missing_sections = (
            [] if (not counted) or flagged or worded
            else ["a stated limitation — cite a registered method flag, or say "
                  "in a sentence what this evidence cannot establish"])
        rep.uncited = check_uncited(text)
        if route == "FULL":
            cited = citations(text)
            if not any(c["table"] in ("rec", "record") for c in cited):
                rep.missing_evidence.append("no record cited — a FULL answer must "
                                            "quote at least one primary source")
            if not any(c["table"].startswith("analysis_") or c["table"] in
                       ("cluster_labels", "insights", "hypotheses") for c in cited):
                rep.missing_evidence.append("no analysis row cited — a FULL answer "
                                            "must rest on at least one counted result")

    rep.ok = not rep.problems()
    return rep
