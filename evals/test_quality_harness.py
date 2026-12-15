"""Offline tests for the answer-quality harness (docs/evals.md §8.6).

No API calls: the question set and split, key points against the frozen
corpus, the code-measured criteria, the statistics, the ledger cap and the
planted-error transforms.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evals" / "quality"))
sys.path.insert(0, str(ROOT))

import common as C                                   # noqa: E402
import perturb as P                                  # noqa: E402
import score as S                                    # noqa: E402
from pipeline.synthesise.citations import CITABLE    # noqa: E402


def test_question_set_is_67_without_injection():
    qs = C.questions()
    assert len(qs) == 67
    assert not [q for q in qs if q["category"] == "injection"]
    assert len({q["id"] for q in qs}) == 67


def test_split_is_fixed_disjoint_and_balanced():
    a, b = C.split(C.questions()), C.split(C.questions())
    assert [q["id"] for q in a["dev"]] == [q["id"] for q in b["dev"]]
    dev, test = {q["id"] for q in a["dev"]}, {q["id"] for q in a["test"]}
    assert not dev & test and len(dev | test) == 67
    assert abs(len(dev) - len(test)) <= 1
    for cat in {q["category"] for q in C.questions()}:
        n_dev = sum(q["category"] == cat for q in a["dev"])
        n_test = sum(q["category"] == cat for q in a["test"])
        assert abs(n_dev - n_test) <= 1, cat


def test_consistency_subset_exists():
    ids = {q["id"] for q in C.questions()}
    assert len(C.CONSISTENCY) == 30 and set(C.CONSISTENCY) <= ids


def test_every_key_point_names_a_real_row():
    con = sqlite3.connect(f"file:{ROOT}/data/corpus.db?mode=ro", uri=True)
    keys: dict[str, set[str]] = {}
    for q in C.questions():
        assert q["points"], q["id"]
        for p in q["points"]:
            assert p.get("gap") or p.get("ref"), (q["id"], p)
            ref = p.get("ref", "")
            if not ref.startswith("analysis_"):
                continue
            table, key = ref.split("|", 1)
            if table not in keys:
                cols = ", ".join(CITABLE[table])
                keys[table] = {"|".join(str(v) for v in row)
                               for row in con.execute(f"SELECT {cols} FROM {table}")}
            assert any(k == key or k.startswith(key + "|") for k in keys[table]), ref


def test_clarity_flags_codes_outside_citations_only():
    clean = S.code_metrics({"answer": "Fit doubts lead [[analysis_code_prevalence|C1]].",
                            "route": "FULL", "expected": ["FULL"], "verified": True,
                            "retrieved_keys": [], "cited_keys": [], "seconds": 1,
                            "cost_usd": 0}, [])
    assert clean["clean"]
    leaky = S.code_metrics({"answer": "C1 and Z-99 rise; share 0.237 in analysis_opportunity.",
                            "route": "FULL", "expected": ["FULL"], "verified": True,
                            "retrieved_keys": [], "cited_keys": [], "seconds": 1,
                            "cost_usd": 0}, [])
    assert not leaky["clean"] and len(leaky["leaks"]) >= 3


def test_recall_matches_composite_keys_by_prefix():
    rec = {"answer": "", "route": "FULL", "expected": ["FULL"], "verified": True,
           "retrieved_keys": ["analysis_stage_outcome|C|defer", "analysis_code_prevalence|C2"],
           "cited_keys": ["analysis_code_prevalence|C2"], "seconds": 1, "cost_usd": 0}
    pts = [{"text": "x", "ref": "analysis_stage_outcome|C"},
           {"text": "y", "ref": "analysis_code_prevalence|C2"},
           {"text": "z", "ref": "analysis_code_prevalence|C1"}]
    m = S.code_metrics(rec, pts)
    assert m["ctx_recall"] == pytest.approx(2 / 3)
    assert m["cite_recall"] == pytest.approx(1 / 3)


def test_kappa_and_bootstrap():
    assert S.kappa(list("aabbab"), list("aabbab")) == 1.0
    assert S.kappa(list("aaaaab"), list("bbbbba")) < 0
    m, lo, hi = S.boot([1.0] * 10 + [0.0] * 10)
    assert m == 0.5 and lo < 0.5 < hi


def test_judge_metrics_from_a_judgement():
    j = {"claims": [{"claim": "a", "verdict": "supported", "reason": ""},
                    {"claim": "b", "verdict": "unsupported", "reason": "r"}],
         "key_points": [{"index": 0, "status": "present"}, {"index": 1, "status": "partly"}],
         "directness": "partly", "gap_named": "not_applicable", "calibration": "appropriate",
         "pm": {"implication": "yes", "compares_or_ranks": "yes", "states_limit": "no",
                "next_step": "no"},
         "follow_up": {"present": "yes", "relevant": "yes", "answerable": "no"}}
    m = S.judge_metrics(j, {}, [{"text": "p"}, {"text": "q"}])
    assert m["faith"] == 0.5 and m["complete"] == 0.75 and m["direct"] == 0.5
    assert m["gap_named"] is None and m["pm"] == 0.5 and not m["followup_ok"]


def test_ledger_refuses_past_the_cap(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "LEDGER", tmp_path / "ledger.json")
    monkeypatch.setattr(C, "OUT", tmp_path)
    C.charge("x", 9.5)
    C.guard(0.4, "small")
    with pytest.raises(SystemExit):
        C.guard(0.6, "too much")


def test_planted_errors_change_the_answer():
    text = ("Material truth leads with 241 records (24%) [[analysis_code_prevalence|C2]].\n\n"
            "Price follows with 207 records [[analysis_code_prevalence|C6]].")
    pts = [{"text": "241 records", "ref": "analysis_code_prevalence|C2"}]
    assert "278" in P.swap_number(text)
    assert "241" not in P.cut_key_paragraph(text, pts)
    assert P.UNSUPPORTED in P.add_unsupported(text)


def test_judge_schema_is_strict():
    sys.path.insert(0, str(ROOT / "app"))
    import judge as Jg

    def walk(s):
        if s.get("type") == "object":
            assert s["additionalProperties"] is False
            assert set(s["required"]) == set(s["properties"])
            for v in s["properties"].values():
                walk(v)
        if s.get("type") == "array":
            walk(s["items"])
    walk(Jg.SCHEMA)
    assert Jg.MODEL == "claude-sonnet-5-5"


@pytest.mark.parametrize("question,expected", [
    ("Do men and women get stuck for different reasons?", "PARTIAL"),
    ("What do shoppers in Bangalore think about wishlist pricing?", "PARTIAL"),
    ("Has fit uncertainty got worse over the last two years?", "PARTIAL"),
    ("Which specific brands do people say run small?", "PARTIAL"),
    ("Do people who abandon at checkout come back later?", "PARTIAL"),
    ("What is Myntra's annual revenue?", "NONE"),
    ("How much revenue would fixing the fit problem recover?", "NONE"),
    ("Who is the CEO of Myntra?", "NONE"),
    ("Which brand has the highest return rate on Myntra?", "NONE"),
    ("What is the return policy on Myntra right now?", "NONE"),
])
def test_missing_cut_widens_to_partial_but_true_refusals_stand(question, expected):
    """A question refused only for a cut the corpus lacks is answered PARTIAL with
    the gap named; out-of-scope questions stay refused (§8.6 round 2)."""
    sys.path.insert(0, str(ROOT / "app"))
    from lib import analyst as A
    from lib import retrieval as R
    con = sqlite3.connect(f"file:{ROOT}/data/corpus.db?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    p = {"intent": "out_of_scope", "answerable": "no", "queries": [],
         "restated": question, "entities": {"codes": []}}
    got = R.retrieve(con, p)
    v = R.gate(p, got, question)
    assert v.route == "NONE"
    _, _, v2 = A._widen(con, p, got, v, question)
    assert v2.route == expected
    if expected == "PARTIAL":
        assert v2.reasons, "the gap must be named"


def test_every_openai_call_has_an_output_ceiling():
    """A call without max_output_tokens can run to 128K tokens and is billed
    even after the client times out (~$17 lost this way on 2026-12-15)."""
    import re
    src = (ROOT / "app/lib/analyst.py").read_text()
    calls = re.findall(r"responses\.create\((.*?)\)\n", src, flags=re.S)
    assert calls, "no responses.create calls found"
    for c in calls:
        assert "max_output_tokens=" in c, c[:120]
