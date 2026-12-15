"""The deck's names reach every reader, and Ask AI's reasoning panel is built
only from the loop's own records.

The deck (NLMyntra.pdf) renamed the target segment and six barrier themes.
Renames are display-only: the frozen database still says "Stuck Deciders",
so these tests hold the display layer to translating it everywhere a reader
or the model can see it — and to never touching numbers or verbatim records.
"""

import sqlite3
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from lib import framework as F  # noqa: E402
from lib import reasoning as RSN  # noqa: E402


@pytest.mark.parametrize("code,name", [
    ("C1", "Size & fit"), ("C2", "Material truth"), ("C2.4", "Material truth"),
    ("C3", "Styling & self-image"), ("C4", "Buyer proof"),
    ("C6", "Price & timing"), ("C7", "Return risk"),
    ("C10", "Someone else's approval"),
])
def test_deck_names(code, name):
    assert F.name_of(code) == name


def test_approval_is_not_called_buyer_proof():
    # Engine C10 translates to framework C4.5; keyed by framework theme it
    # would have inherited C4's new name.
    assert F.name_of("C10") != F.name_of("C4")


def test_codes_the_deck_does_not_name_keep_engine_names():
    assert F.name_of("C5") == "Comparison & decision load"
    assert F.name_of("A1.1") == "No trigger to return"


def test_segment_is_undecided_buyers():
    assert F.SEGMENTS[F.TARGET_SEGMENT][0] == "Undecided Buyers"


def test_rename_text_leaves_numbers_alone():
    s = "Stuck Deciders: 392 records (43.9%), 2.2× for Stuck Deciders"
    assert F.rename_text(s) == "Undecided Buyers: 392 records (43.9%), 2.2× for Undecided Buyers"
    assert F.rename_text(392) == 392


def test_rename_row_skips_record_text():
    row = {"segment_name": "Stuck Deciders", "text_raw": "Stuck Deciders"}
    F.rename_row(row)
    assert row == {"segment_name": "Undecided Buyers", "text_raw": "Stuck Deciders"}


def test_retrieval_hands_the_model_the_new_name():
    from lib import retrieval as R
    path = ROOT / "data" / "corpus.db"
    if not path.exists():
        pytest.skip("no corpus")
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    plan = {"intent": "segment", "restated": "who to build for",
            "entities": {"codes": [], "stages": [], "segments": [], "sources": []},
            "evidence_needed": ["recommendation", "segment_split"],
            "queries": [{"query": "segment_recommendation", "args": {}},
                        {"query": "segment_breakdown", "args": {}}]}
    got = R.retrieve(con, plan)
    names = {r.get("segment_name") for r in got.analysis_rows()} - {None}
    assert "Undecided Buyers" in names and "Stuck Deciders" not in names


def _answer(route="PARTIAL", ok=True):
    return SimpleNamespace(
        plan={"sub_questions": ["Does it hold per source?", "What is n?"],
              "evidence_needed": ["prevalence"],
              "premise": {"status": "contradicted", "correction": "Price is not first."}},
        verdict=SimpleNamespace(route=route, met=["prevalence", "verbatim"],
                                reasons=["how this differs between kinds of shopper"],
                                caveats=[]),
        report=SimpleNamespace(ok=ok), route=route, regenerated=False,
        rows=[1, 2, 3], records=[1])


def test_reasoning_panel_comes_from_the_loop():
    info = RSN.summarise(_answer())
    heads = [h for h, _ in RSN.steps(info)]
    assert heads == ["Checked the question's premise",
                     "Planned what a researcher would check first",
                     "Pulled the evidence",
                     "Judged whether the data can answer it",
                     "Checked the answer before showing it"]
    body = dict(RSN.steps(info))
    assert "3 figures and 1 posts" in body["Pulled the evidence"]
    assert "Missing: how this differs" in body["Judged whether the data can answer it"]


def test_reasoning_panel_admits_a_failed_check():
    info = RSN.summarise(_answer(route="FULL", ok=False))
    assert "could not be traced" in info["checked"]
    assert "Missing" not in dict(RSN.steps(info))["Judged whether the data can answer it"]


def test_reasoning_summary_is_plain_data():
    import json
    json.dumps(RSN.summarise(_answer()))     # storable in the transcript
