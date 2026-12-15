"""The app is laid out as the study (2026-12-15): these guard what that promises.

- every sidebar sub-link has an anchor on its page (a link that scrolls nowhere
  is worse than no link);
- the validation data is aggregates only: no names, ages, IDs or free text;
- pages say "barrier"; "pain point" appears only where it is introduced;
- no page still points the reader at a page that no longer exists.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VIEWS = ROOT / "app" / "views"
sys.path.insert(0, str(ROOT / "app"))


def test_every_sidebar_sublink_has_an_anchor():
    from lib import nav
    for filename, _title, _icon, _url, subs in nav.PAGES:
        src = (VIEWS / filename).read_text()
        have = set(re.findall(r'slug="([^"]+)"', src)) | set(
            re.findall(r'nav\.anchor\("([^"]+)"\)', src))
        missing = [s for s, _ in subs if s not in have]
        assert not missing, f"{filename}: sidebar links with no anchor: {missing}"


def test_steps_registry_matches_pages():
    from lib import nav
    files = {row[0] for row in nav.PAGES}
    assert sorted(nav.STEPS) == [1, 2, 3, 4, 5]
    for info in nav.STEPS.values():
        assert info["file"] in files and info["question"] and info["method"]


def test_survey_summary_holds_aggregates_only():
    data = json.loads((ROOT / "data" / "validation" / "survey_summary.json").read_text())
    text = json.dumps(data).lower()
    for field in ("name", "age", "email", "occupation", "respondent id",
                  "submission id", "submitted at", "phone"):
        assert f'"{field}"' not in text, f"personal field {field!r} in survey summary"

    def leaves(x):
        if isinstance(x, dict):
            for v in x.values():
                yield from leaves(v)
        else:
            yield x
    counts = data["survey"]
    for block in counts.values():
        if isinstance(block, dict) and "counts" in block and not block.get("each_item_rated"):
            assert all(isinstance(v, int) for v in block["counts"].values())
            assert sum(block["counts"].values()) == block["base"], block


def _display_strings(path: Path) -> str:
    """String literals, minus docstrings and comments."""
    import ast
    tree = ast.parse(path.read_text())
    doc_nodes = {id(n.body[0].value) for n in ast.walk(tree)
                 if isinstance(n, (ast.Module, ast.FunctionDef)) and n.body
                 and isinstance(n.body[0], ast.Expr)
                 and isinstance(n.body[0].value, ast.Constant)}
    return " ".join(n.value for n in ast.walk(tree)
                    if isinstance(n, ast.Constant) and isinstance(n.value, str)
                    and id(n) not in doc_nodes)


def test_pages_say_barrier_and_pain_point_only_where_introduced():
    """'Barrier' is the study's word. 'Pain point' appears only where the term is
    introduced: step 4's title and first section, and the Overview's intro."""
    allowed = {"pain_points.py": 2, "overview.py": 1}
    for f in VIEWS.glob("*.py"):
        if f.name == "ask.py":
            continue
        text = _display_strings(f)
        n = len(re.findall(r"\bpain[ -]points?\b", text, re.I))
        assert n <= allowed.get(f.name, 0), f"{f.name} says 'pain point' {n} times"


def test_journey_uses_the_deck_drop_off_names():
    from lib import story as S
    assert [S.stage_title(s) for s in S.STAGE_ORDER] == [
        "Did not come back", "Could not find it", "Did not add to bag", "Did not pay"]


def test_no_page_points_at_a_retired_page():
    for f in VIEWS.glob("*.py"):
        text = _display_strings(f)
        for old in ("Data Bank", "on Analysis", "on Insights", "<b>Analysis</b>",
                    "<b>Insights</b>", "Stuck Decider"):
            assert old not in text, f"{f.name} still mentions {old!r}"
