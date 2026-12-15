"""The 'Analyst's reading' label must never land on a cited sentence.

`present_answer` is display-only, but a display that tags evidence as inference
misinforms the reader as surely as a wrong number. The functions are lifted out
of the page module with `ast`, because importing `views/ask.py` runs the page.
"""

import ast
import html
import re
from pathlib import Path

ASK = Path(__file__).resolve().parents[1] / "app" / "views" / "ask.py"
NAMES = {"ACCENT", "INTERP_TAG", "_BOLD", "_ITAL", "_INTERP_PARA", "_SENTENCE", "_CITED"}
FUNCS = {"_inline_md", "_reading_block", "present_answer", "_hide_open_marks"}


def _load() -> dict:
    ns: dict = {"re": re, "html": html}
    for node in ast.parse(ASK.read_text()).body:
        hit = (isinstance(node, ast.Assign)
               and any(getattr(t, "id", "") in NAMES for t in node.targets)) or (
            isinstance(node, ast.FunctionDef) and node.name in FUNCS)
        if hit:
            exec(compile(ast.Module([node], []), str(ASK), "exec"), ns)
    return ns


def _blocks(text: str) -> list[tuple[str, str]]:
    out = []
    for chunk in _load()["present_answer"](text).split("\n\n"):
        kind = "reading" if "Analyst's reading" in chunk else "evidence"
        out.append((kind, re.sub(r"<[^>]+>", "", chunk.replace("Analyst's reading", ""))))
    return out


def test_cited_sentences_inside_an_interpretation_stay_evidence():
    text = ("Interpretation: Nothing argues against this bet. Doubts ranked highest, "
            "with 241 records. <sup>[1]</sup> That is intent, not a purchase.")
    blocks = _blocks(text)
    assert [k for k, _ in blocks] == ["reading", "evidence", "reading"]
    assert "241" in blocks[1][1]
    assert all("[1]" not in body for kind, body in blocks if kind == "reading")


def test_plain_paragraphs_are_untouched():
    text = "Fit appeared in **19%** of records. <sup>[1]</sup>"
    assert _load()["present_answer"](text) == text


def test_reading_keeps_bold_as_html_not_stars():
    out = _load()["present_answer"]("Interpretation: Test it on **saved items** first.")
    assert "<b>saved items</b>" in out and "**" not in out


def test_an_unclosed_bold_mark_is_hidden_while_streaming():
    hide = _load()["_hide_open_marks"]
    assert hide("Doubt leads at **86% (of 241") == "Doubt leads at 86% (of 241"
    assert hide("Doubt leads at **86%*") == "Doubt leads at 86%"
    assert hide("Doubt leads at **86%** of") == "Doubt leads at **86%** of"
