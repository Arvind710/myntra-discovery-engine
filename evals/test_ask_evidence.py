"""A cited figure must read as evidence, never as a database row.

Before 2026-12-15 eleven of the tables the analyst can cite fell through to a
column dump, and a reader asking about fit versus price was shown
`code C6 · n counterfactual 31 · n code 201 · share 0.15 · exemplar ids e99c…`.
These tests run every row of every citable table through the page's sentence
code, and hold the example quotes to the one rule that matters: whatever is
put in quote marks appears word for word in the original post.
"""

import html
import re
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from lib import evidence as E  # noqa: E402

RETRIEVAL = (ROOT / "app" / "lib" / "retrieval.py").read_text()
CITABLE = sorted(set(re.findall(r'table="([a-z_0-9]+)"', RETRIEVAL))
                 | {"insights", "hypotheses"})
DUMP = re.compile(r"exemplar|_ids|\b[0-9a-f]{40}\b|\bn_[a-z]+|\brun_id\b")


@pytest.fixture(scope="module")
def con():
    path = ROOT / "data" / "corpus.db"
    if not path.exists():
        pytest.skip("corpus.db does not exist yet")
    c = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    return c


def _rows(con, table):
    return [{k: v for k, v in dict(r).items() if k != "run_id"}
            for r in con.execute(f"SELECT * FROM {table}")]


@pytest.mark.parametrize("table", CITABLE)
def test_every_row_of_every_citable_table_reads_as_a_sentence(con, table):
    rows = _rows(con, table)
    assert rows, f"{table} is empty"
    for row in rows:
        line = E.humanise_row(table, row)
        assert line, f"{table}: no sentence for {row}"
        assert not DUMP.search(line), f"{table}: internals leak into {line!r}"


def test_the_reported_counterfactual_row_reads_plainly(con):
    row = dict(con.execute(
        "SELECT * FROM analysis_counterfactuals WHERE code = 'C6'").fetchone())
    line = E.humanise_row("analysis_counterfactuals", row)
    assert line.startswith("Price & timing: <b>")
    assert "say what would have made them buy" in line


def test_an_unknown_table_returns_nothing_rather_than_a_dump():
    assert E.humanise_row("analysis_something_new", {"code": "C1", "n": 3}) is None


@pytest.mark.parametrize("table", CITABLE)
def test_every_example_quote_is_verbatim(con, table):
    for row in _rows(con, table)[:25]:
        ex = E.example_quote(con, table, row)
        if not ex:
            continue
        raw = con.execute("SELECT text_raw FROM records WHERE record_id = ?",
                          (ex["record_id"],)).fetchone()[0]
        said = html.unescape(ex["quote"]).strip("…")
        assert said in " ".join(raw.split()), f"{table}: not verbatim: {said!r}"
        assert len(said) <= E.QUOTE_MAX + 2


def test_a_quote_already_in_the_answer_is_not_repeated(con):
    row = dict(con.execute(
        "SELECT * FROM analysis_counterfactuals WHERE code = 'C6'").fetchone())
    first = E.example_quote(con, "analysis_counterfactuals", row)
    again = E.example_quote(con, "analysis_counterfactuals", row,
                            skip={first["record_id"]})
    assert again and again["record_id"] != first["record_id"]


def test_a_long_quote_is_cut_between_words():
    raw = ("शुरू " * 30) + "the size chart is wrong for every brand " + ("और भी " * 40)
    out = E._around(raw, "the size chart is wrong")
    body = out.strip("…").strip()
    assert "the size chart is wrong" in out
    assert raw.find(body) >= 0
    i = raw.find(body)
    assert i == 0 or raw[i - 1].isspace()
    j = i + len(body)
    assert j == len(raw) or raw[j].isspace()


def test_a_paraphrase_is_never_quoted():
    assert E._around("I wanted it but the price was too high", "would buy if cheaper") is None
