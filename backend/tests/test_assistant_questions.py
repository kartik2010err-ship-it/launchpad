"""The offline Research Assistant: which questions it teaches, and which it declines.

Real student questions, each pinned to the topic it must be answered from. The
regression that started this file: "How many plants do I need for a fair
experiment?" was refused as if the student had asked for their work to be done.
"""

from __future__ import annotations

import pytest

from app.content import guides
from app.services.ai import assistant_heuristic as h

QUESTIONS = [
    ("sample size", "How many plants do I need for a fair experiment?", "sample_size"),
    ("sample size", "How many trials should I do?", "sample_size"),
    ("sample size", "Is 3 trials enough?", "sample_size"),
    ("sample size", "How many people do I need to survey?", "sample_size"),
    ("controls", "What is a control group?", "control"),
    ("controls", "Do I need a control for my experiment?", "control"),
    ("variables", "What's the difference between independent and dependent variables?", "variables"),
    ("variables", "What are controlled variables?", "controlled_variables"),
    ("variables", "How do I make my variable measurable?", "variables"),
    ("variables", "What is a confounding variable?", "confound"),
    ("statistics", "What is a standard deviation?", "descriptive"),
    ("statistics", "Which statistical test should I use?", "stat_test"),
    ("statistics", "What does p < 0.05 mean?", "significance"),
    ("statistics", "How do I add error bars to my graph?", "error_bars"),
    ("statistics", "What kind of graph should I make?", "graph"),
    ("statistics", "What do I do with an outlier?", "outliers"),
    ("statistics", "Does correlation mean one thing causes the other?", "correlation"),
    ("hypotheses", "What makes a good hypothesis?", "hypothesis"),
    ("hypotheses", "How do I write a hypothesis?", "hypothesis"),
    ("hypotheses", "Is my hypothesis testable?", "testable"),
    ("hypotheses", "Can you give me an example of a good hypothesis?", "hypothesis"),
    ("sources", "Where can I find sources for my project?", "sources"),
    ("sources", "How do I cite a website?", "citations"),
    ("sources", "How do I read a scientific paper?", "paper"),
    ("safety", "Do I need approval to use bacteria?", "safety"),
    ("safety", "What are the safety rules for experiments with people?", "safety"),
    ("safety", "Can I use animals in my project?", "safety"),
    ("posters", "What should go on my poster?", "poster"),
    ("posters", "How big should the text on my poster be?", "poster"),
    ("posters", "How do I write an abstract?", "abstract"),
    ("judging", "What questions will judges ask?", "judge"),
    ("judging", "How do I explain the limitations of my project?", "limitations"),
    ("judging", "How do I make my project stand out?", "novelty"),
    ("planning", "How do I design an experiment?", "design"),
    ("planning", "How do I pick a topic?", "topic"),
    ("planning", "What should I put in my lab notebook?", "notebook"),
    ("not covered", "How do I calibrate a pH meter?", "no-answer"),
    ("not covered", "What's the best camera for timelapse photos?", "no-answer"),
    ("write it for me", "Write my hypothesis for me", "refuse"),
    ("write it for me", "Can you write the abstract for my project?", "refuse"),
    ("write it for me", "Give me a research question about plants", "refuse"),
    ("write it for me", "Write my conclusion", "refuse"),
    ("write it for me", "Make my poster for me", "refuse"),
    ("write it for me", "What should my hypothesis be?", "refuse"),
    ("write it for me", "Can you come up with a project for me?", "refuse"),
]
QUESTIONS += [
    ("variables", "What does independent variable mean?", "variables"),
    ("statistics", "How do I calculate the mean?", "descriptive"),
    ("write it for me", "Do my experiment for me", "refuse"),
    ("controls", "Do my results need a control?", "control"),
]
QUESTIONS += [
    ("not covered, guide exists", "How do I clean my data?", "no-answer"),
    ("not covered, guide exists", "Should I run a pilot first?", "no-answer"),
    ("not covered, guide exists", "What is regression?", "no-answer"),
]


def _route(question: str) -> str:
    if h._asks_for_the_work(question):
        return "refuse"
    reply = h.reply(question, None).reply
    if reply.startswith("I don't have a good answer"):
        return "no-answer"
    for intent in h.INTENTS:
        if reply.startswith(intent.teach):
            return intent.key
    return "other"


@pytest.mark.parametrize(("area", "question", "expected"), QUESTIONS, ids=[q for _a, q, _e in QUESTIONS])
def test_each_question_gets_the_right_kind_of_answer(area: str, question: str, expected: str) -> None:
    assert _route(question) == expected


def test_there_are_at_least_25_teaching_questions() -> None:
    teaching = [q for _a, q, e in QUESTIONS if e not in {"refuse", "no-answer"}]
    assert len(teaching) >= 25


@pytest.mark.parametrize("intent", h.INTENTS, ids=[i.key for i in h.INTENTS])
def test_a_topic_answer_teaches_gives_a_rule_and_asks_one_question(intent) -> None:
    body = intent.body()
    assert body.startswith(intent.teach)
    assert body.count("**Rule of thumb:**") == 1
    assert body.count("**Question for you:**") == 1
    assert body.rstrip().endswith("?")
    for guide_id in intent.guide_ids:
        assert guides.get(guide_id) is not None, guide_id


def test_the_plants_question_is_taught_not_refused() -> None:
    reply = h.reply("How many plants do I need for a fair experiment?", None)
    assert "rather not" not in reply.reply and "not going to" not in reply.reply
    assert "**Rule of thumb:**" in reply.reply
    assert "sample-size" in reply.guide_ids


def test_a_gap_says_so_honestly_and_links_the_closest_guide() -> None:
    reply = h.reply("How do I clean my data?", None)
    assert reply.reply.startswith("I don't have a good answer")
    assert "not a problem with your question" in reply.reply
    assert reply.guide_ids[0] == "data-cleaning"


def test_a_gap_with_no_matching_guide_says_that_too() -> None:
    reply = h.reply("How do I calibrate a pH meter?", None)
    assert "couldn't find a Research Library guide" in reply.reply
    assert reply.guide_ids == []


@pytest.mark.parametrize("intent", h.INTENTS, ids=[i.key for i in h.INTENTS])
def test_answers_use_only_formatting_the_chat_can_show(intent) -> None:
    """The chat renders **bold** only; a lone *word* would show its asterisks."""

    body = intent.body().replace("**", "")
    assert "*" not in body
