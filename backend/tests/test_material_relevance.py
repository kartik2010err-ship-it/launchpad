"""An attachment is used only when the question is about it, and graph advice
stays honest about small samples, chance and unusual readings."""

from __future__ import annotations

import re
import uuid
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import material
from app.services.ai.assistant_heuristic import refers_to_material
from app.services.ai.prompts import ASSISTANT_SYSTEM_PROMPT

client = TestClient(app)

# The example from review: three readings per group, one Pop reading far from the others.
MUSIC_COLUMNS = ["Music", "Score"]
MUSIC_ROWS = [["Silence", "82"], ["Silence", "85"], ["Silence", "80"], ["Pop", "74"], ["Pop", "71"], ["Pop", "52"]]
PASSAGE = (
    "We tested 60 students reading with and without lyrics. Results show that music with lyrics reduced "
    "comprehension compared to silence (p = 0.03). Students were randomly assigned to each condition."
)

# General questions that have nothing to do with whatever is attached.
UNRELATED = [
    "How many plants do I need for a fair experiment?",
    "What is a control group?",
    "How do I write a hypothesis?",
    "What's the difference between independent and dependent variables?",
    "How do I cite a website in APA?",
    "Do I need safety approval to test on people?",
    "How long should my abstract be?",
    "What should I put on my poster?",
    "How do I find credible sources?",
    "What do judges look for?",
    "What is a p-value?",
    "How do I choose a topic?",
    "How many trials should I run?",
    "What's the difference between mean and standard deviation?",
]

# The page's own starter prompts (ResearchAssistant.tsx) and follow-ups must reach the material.
ABOUT_THE_GRAPH = [
    "What does this graph show?",
    "Is anything unusual in my data?",
    "What would a judge ask about this?",
    "Is this significant?",
    "Is the difference significant?",
    "Why is Pop lower than Silence?",
    "What does the spread in my data mean?",
    "Are these results reliable?",
]
ABOUT_THE_TEXT = [
    "What did they find?",
    "How does this relate to my project?",
    "What are the limits of this study?",
    "How do I cite this?",
    "What sample size did the authors use?",
    "Is this source credible?",
    "Summarise it",
]


@pytest.fixture(scope="module")
def setup() -> dict:
    email = f"relevance-{uuid.uuid4().hex[:10]}@example.com"
    r = client.post("/auth/register", json={"name": "Relevance Tester", "email": email, "password": "relevance-pass-1",
                                            "birth_month": 1, "birth_year": 2008})
    assert r.status_code == 201, r.text
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    r = client.post("/projects", json={"title": "Music and studying", "initial_question": "Does music affect concentration?",
                                       "grade_level": 10, "project_type": "scientific",
                                       "category": "behavioral_social_science"}, headers=headers)
    assert r.status_code in (200, 201), r.text
    pid = r.json()["id"]
    r = client.post(f"/projects/{pid}/graphs", json={"title": "Music and test scores", "kind": "bar", "columns": MUSIC_COLUMNS,
                                                     "rows": MUSIC_ROWS, "x_column": 0, "y_columns": [1]}, headers=headers)
    assert r.status_code == 201, r.text
    gid = r.json()["id"]
    r = client.post(f"/projects/{pid}/bookmarks", json={"url": "https://example.org/lyrics", "title": "Lyrics and reading",
                                                        "note": PASSAGE}, headers=headers)
    assert r.status_code == 201, r.text
    return {
        "headers": headers,
        "pid": pid,
        "attachments": {
            "graph": {"kind": "graph", "id": gid},
            "bookmark": {"kind": "bookmark", "id": r.json()["id"]},
            "passage": {"kind": "passage", "title": "Lyrics study", "text": PASSAGE},
        },
    }


def _ask(setup: dict, text: str, attachment: dict | None) -> str:
    r = client.post("/assistant/conversations", json={"project_id": setup["pid"]}, headers=setup["headers"])
    assert r.status_code == 201, r.text
    r = client.post(f"/assistant/conversations/{r.json()['id']}/messages",
                    json={"content": text, "attachment": attachment}, headers=setup["headers"])
    assert r.status_code == 200, r.text
    return r.json()["content"]


# --------------------------------------------- 1. only when it's about it -- #


@pytest.mark.parametrize("kind", ["graph", "bookmark", "passage"])
@pytest.mark.parametrize("question", UNRELATED)
def test_an_unrelated_question_gets_the_normal_answer(setup: dict, kind: str, question: str) -> None:
    with_it = _ask(setup, question, setup["attachments"][kind])
    without = _ask(setup, question, None)
    assert with_it == without
    for summary in ("What “", "Reading guide for", "I only have the title"):
        assert summary not in with_it


def test_the_review_example_gets_the_sample_size_answer(setup: dict) -> None:
    body = _ask(setup, "How many plants do I need for a fair experiment?", setup["attachments"]["graph"])
    assert "Rule of thumb" in body and "Music and test scores" not in body


@pytest.mark.parametrize("question", ABOUT_THE_GRAPH)
def test_questions_about_the_graph_use_it(setup: dict, question: str) -> None:
    assert "What “Music and test scores” shows" in _ask(setup, question, setup["attachments"]["graph"])


@pytest.mark.parametrize("kind", ["bookmark", "passage"])
@pytest.mark.parametrize("question", ABOUT_THE_TEXT)
def test_questions_about_the_reading_use_it(setup: dict, kind: str, question: str) -> None:
    assert "Reading guide for" in _ask(setup, question, setup["attachments"][kind])


def test_a_question_nothing_else_covers_falls_back_to_the_attachment(setup: dict) -> None:
    # No topic matches "Thoughts?", so with a graph attached it is read as being about the graph.
    assert "What “Music and test scores” shows" in _ask(setup, "Thoughts?", setup["attachments"]["graph"])


def test_common_column_names_alone_dont_count_as_a_reference() -> None:
    graph = {"kind": "graph", "title": "T", "x_label": "Day", "numeric_x": True,
             "series": [{"name": "Score", "groups": [{"x": "1"}, {"x": "2"}]}]}
    assert not refers_to_material("What's a good score for a judge?", graph)
    assert not refers_to_material("How many days should my experiment run?", graph)


# ----------------------------------------- 2. honest about small samples -- #


def _summary(rows=MUSIC_ROWS, columns=MUSIC_COLUMNS) -> dict:
    graph = SimpleNamespace(title="Music and test scores", kind="bar", columns=columns, rows=rows, x_column=0,
                            y_columns=[1], x_label=None, y_label=None, caption=None)
    return material.summarize_graph(graph)


def test_welch_matches_known_values() -> None:
    # The review example: t ≈ 2.37 on ≈ 2.18 degrees of freedom, p ≈ 0.13.
    [series] = _summary()["series"]
    c = series["comparison"]
    assert (c["a"], c["b"], c["test"]) == ("Silence", "Pop", "welch")
    assert c["t"] == pytest.approx(2.368, abs=0.01)
    assert c["df"] == pytest.approx(2.18, abs=0.01)
    assert c["p"] == pytest.approx(0.131, abs=0.002)
    # Textbook point: t = 2.228 on 10 df is the two-sided 0.05 cut-off.
    assert material._incomplete_beta(5, 0.5, 10 / (10 + 2.228139**2)) == pytest.approx(0.05, abs=1e-6)


def test_welch_needs_two_readings_and_some_spread() -> None:
    assert material.welch_test({"n": 1, "mean": 5, "sd": None}, {"n": 3, "mean": 4, "sd": 1}) is None
    assert material.welch_test({"n": 3, "mean": 5, "sd": 0.0}, {"n": 3, "mean": 4, "sd": 0.0}) is None


def test_a_reading_far_from_its_small_group_is_found() -> None:
    [series] = _summary()["series"]
    [o] = series["outliers"]
    assert (o["x"], o["value"], o["others"]) == ("Pop", 52.0, [74.0, 71.0])
    assert o["mean_with"] == pytest.approx(65.67, abs=0.01) and o["mean_without"] == pytest.approx(72.5)


def test_the_review_example_reply_is_honest() -> None:
    from app.services.ai.assistant_heuristic import _reply

    body = _reply("What does this graph show?", {"attachment": _summary()}).reply
    assert "**Small samples:** Score has only 3 readings in each group" in body
    assert "can easily come from chance" in body
    assert "Welch's t-test comparing Silence with Pop gives p ≈ 0.13" in body
    assert "can't show the difference is real yet" in body
    assert "52 for Pop is far from the other readings there (74 and 71)" in body
    assert "65.7 with it, 72.5 without" in body
    assert "Keep it in your data" in body
    # No SD-overlap reasoning, no verdict that the difference is real, no advice to delete.
    assert "overlap" not in body and "good sign" not in body
    assert not re.search(r"\bdelet|\bthrow (it )?out|\bdrop (it|that)", body, re.IGNORECASE)


def test_a_clear_difference_with_enough_readings_is_reported_carefully() -> None:
    from app.services.ai.assistant_heuristic import _reply

    rows = [["A", str(v)] for v in (20, 21, 22, 20, 21, 22)] + [["B", str(v)] for v in (30, 31, 29, 30, 31, 29)]
    body = _reply("What does this graph show?", {"attachment": _summary(rows)}).reply
    assert "p < 0.001" in body and "below the usual 0.05 cut-off" in body
    assert "**Small samples:**" not in body and "real" not in body.split("How sure can you be?")[1].split("\n")[0]


def test_more_than_two_groups_get_no_highest_versus_lowest_p_value() -> None:
    from app.services.ai.assistant_heuristic import _reply

    rows = MUSIC_ROWS + [["Classical", "78"], ["Classical", "80"], ["Classical", "77"]]
    summary = _summary(rows)
    assert summary["series"][0]["comparison"] is None
    body = _reply("What does this graph show?", {"attachment": summary}).reply
    assert "p ≈" not in body and "ANOVA" in body


def test_the_ai_is_told_the_same_rules() -> None:
    assert "Use it only if the question is about it" in ASSISTANT_SYSTEM_PROMPT
    assert "Never treat non-overlapping error bars" in ASSISTANT_SYSTEM_PROMPT
    assert "Never tell the student to delete it" in ASSISTANT_SYSTEM_PROMPT
