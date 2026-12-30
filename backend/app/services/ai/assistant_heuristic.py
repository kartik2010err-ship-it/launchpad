"""The Research Assistant, offline.

This is the default. A club running the app on a school network with no API key
still gets a mentor that reads the project context, recognises what is being
asked, teaches the concept, challenges the student, and cites the right guide.

The design is intent routing, not text generation. Each intent owns:

* the patterns that select it,
* a short teaching passage written by a human,
* follow-up questions that push the work back to the student,
* guide ids from the Research Library.

Section 14 is enforced here rather than hoped for: a request to produce the
student's science ("write my hypothesis") is intercepted before any topic match
and redirected into a question. The assistant never hands over an answer the
student is supposed to arrive at.
"""

from __future__ import annotations

import re

from app.content import guides
from app.schemas.assistant import AssistantReply

# --------------------------------------------------------------------------- #
# Section 14 — do the teaching, not the project
# --------------------------------------------------------------------------- #

# Only a request for the assistant to produce the student's work is refused:
# "write my hypothesis", "can you write the abstract", "give me a research
# question", "... for me", "what should my hypothesis be?". A question about
# how to do something ("how do I write a hypothesis?", "how many plants do I
# need for a fair experiment?") is teaching, and gets taught.
_WORK = (
    r"(hypothes[ie]s|research question|question|abstract|procedure|methodology|method|"
    r"conclusion|analysis|discussion|introduction|background|results|project|experiment|"
    r"title|poster|report|paper|essay|summary)"
)
_MAKE = r"(write|generate|create|make|draft|come up with|think of|give me|finish|complete|pick|choose)"
_ASKING_YOU = (
    r"^\W*(hey|hi|ok|okay|so|um|pls|please)?\W*"
    r"((can|could|would|will) you\s+(please\s+)?|please\s+|i (need|want) you to\s+|just\s+)?"
)
_DO_IT_FOR_ME = re.compile(
    # An instruction or request aimed at the assistant: "write my...", "can you write the...".
    _ASKING_YOU + _MAKE + r"\b[^.?!]{0,40}\b(my|the|a|an|me a|me an|some)\b[^.?!]{0,30}\b" + _WORK + r"\b"
    # "... for me" anywhere, with a piece of work named.
    r"|\b" + _MAKE + r"\b[^.?!]{0,50}\b" + _WORK + r"\b[^.?!]{0,30}\bfor me\b"
    r"|\b" + _MAKE + r"\b[^.?!]{0,15}\bfor me\b[^.?!]{0,30}\b" + _WORK + r"\b"
    # "Can you do my project?" / "do my experiment for me" ("Do I need a control?" is a question).
    r"|\b(can|could|would|will) you (please )?do (my|the)\b[^.?!]{0,30}\b" + _WORK + r"\b"
    r"|\bdo (my|the)\b[^.?!]{0,30}\b" + _WORK + r"\b[^.?!]{0,20}\bfor me\b"
    # "What should my hypothesis be?"
    r"|\bwhat (should|could|would) (my|the) (hypothes[ie]s|research question|question|conclusion|title) be\b",
    re.IGNORECASE,
)
# "Give me an example of a good hypothesis" is teaching, unless it's for their project.
_EXAMPLE = re.compile(r"\bexamples?\b", re.IGNORECASE)
_THEIRS = re.compile(r"\bmy\b|\bfor me\b", re.IGNORECASE)


def _asks_for_the_work(text: str) -> bool:
    if not _DO_IT_FOR_ME.search(text):
        return False
    if _EXAMPLE.search(text) and not _THEIRS.search(text):
        return False
    return True


_REDIRECTS: dict[str, tuple[str, list[str], list[str]]] = {
    "hypothesis": (
        "I'm not going to write it for you — a hypothesis you didn't reason your way to "
        "falls apart in the first judge question. But I'll get you there fast.\n\n"
        "A hypothesis is a prediction plus a reason. The prediction says which way the "
        "measurement moves; the reason says why you expect that, based on something you "
        "already know about the mechanism.",
        [
            "What relationship do you expect between your variables — and in which direction?",
            "Why do you expect that? What's the underlying mechanism?",
        ],
        ["writing-a-hypothesis", "independent-dependent-variables"],
    ),
    "research question": (
        "That one has to be yours — it's the single thing judges probe hardest, and a "
        "question you can't defend the origin of is obvious within about thirty seconds.\n\n"
        "What I can do is take a rough idea and help you sharpen it until it names a "
        "population, a variable you change, and an outcome you can record as a number.",
        [
            "What's the rough version — even one messy sentence?",
            "What made you interested in this topic in the first place?",
        ],
        ["idea-to-research-question", "measurable-variables"],
    ),
    "abstract": (
        "An abstract is a compression of work only you did, so it has to come from you. "
        "The structure is fixed and short, though: purpose, method, results, conclusion — "
        "roughly one to two sentences each, usually under 250 words.\n\n"
        "Draft each of those four in your own words and I'll tell you which one is doing "
        "the least work.",
        [
            "In one sentence: what did you set out to find out?",
            "What's your single most important result?",
        ],
        ["abstract", "explaining-limitations"],
    ),
    "procedure": (
        "Your procedure has to be yours — it's the part a judge will ask you to walk "
        "through step by step, and it has to match what you actually did.\n\n"
        "Write it as though someone else has to reproduce your results without asking you "
        "a single question. Then I'll look for the gaps.",
        [
            "Walk me through what you'd physically do, start to finish.",
            "What would someone repeating this need to know that you haven't written down?",
        ],
        ["designing-a-controlled-experiment", "research-notebook"],
    ),
}

_REDIRECT_DEFAULT = (
    "That part needs to be written by you — it's your project, and judges can tell when "
    "the words aren't yours. I can help you build it, though.\n\n"
    "Tell me what you're thinking, even roughly, and I'll help you make it strong.",
    ["What's your current thinking, in whatever state it's in?"],
    [],
)


# --------------------------------------------------------------------------- #
# Topic intents
# --------------------------------------------------------------------------- #


class _Intent:
    """One topic: the idea, a rule of thumb, and one question back to the student."""

    __slots__ = ("key", "pattern", "teach", "rule", "question", "guide_ids")

    def __init__(
        self,
        key: str,
        pattern: str,
        teach: str,
        rule: str,
        question: str,
        guide_ids: list[str],
    ) -> None:
        self.key = key
        self.pattern = re.compile(pattern, re.IGNORECASE)
        self.teach = teach
        self.rule = rule
        self.question = question
        self.guide_ids = guide_ids

    def body(self, note: str | None = None) -> str:
        parts = [self.teach, f"**Rule of thumb:** {self.rule}"]
        if note:
            parts.append(note)
        parts.append(f"**Question for you:** {self.question}")
        return "\n\n".join(parts)


INTENTS: list[_Intent] = [
    _Intent(
        "safety",
        r"\bsafe(ty)?\b|\bapproval\b|\bapprove|\birb\b|\bsrc\b|\bethic|\bconsent\b|\bhazard|"
        r"\bbacteria|\bmicro.?organism|\bmicrobe|\bmou?ld\b|\bfung(i|us)\b|\bvirus|"
        r"\banimals?\b|\bvertebrate|\bhuman (subjects?|participants?)\b|"
        r"\b(experiments?|studies|study|research|testing|tests?|projects?) (with|on|involving|using) "
        r"(people|humans|kids|children|students|classmates|animals|pets)\b|\bchemicals?\b",
        "Some projects need written approval before you start, to protect the people, animals "
        "and environment involved — and you. Most fairs follow rules based on the ISEF rules, "
        "checked by a review committee (often called the SRC, or an IRB for projects with people).\n\n"
        "The categories that usually need approval are: **people** (surveys, tests and "
        "interviews count), **vertebrate animals**, **microorganisms** (bacteria, mould, fungi — "
        "including anything you grow from a swab), **human or animal tissue**, and **hazardous "
        "chemicals, activities or devices**. Your fair's own rulebook and your teacher have the "
        "final word on what applies to you.",
        "if your project touches any of those categories, assume you need signed approval "
        "before you collect a single data point. Data gathered before approval can get a "
        "project disqualified.",
        "Which of those categories does your project involve, and who at your school signs approval forms?",
        ["research-plan"],
    ),
    _Intent(
        "sample_size",
        r"\bsample size\b|\bhow many (trials|samples|participants|subjects|plants|people|"
        r"seeds|animals|tests|times|replicates|repetitions|students|measurements)|"
        r"\benough (data|trials|samples|participants|people)\b|\breplicat|"
        r"\b(trials|samples|plants|people|participants|subjects|replicates|repetitions|tests)\b"
        r"[^.?!]{0,15}\benough\b",
        "There's no single right number. You need enough repeats to see how much your "
        "measurement varies when nothing is changed, because a difference between groups only "
        "means something if it's bigger than that natural scatter.",
        "aim for at least 3 repeats per condition, and 5–10 if you can — for living things like "
        "plants or seeds, that means at least 5–10 individuals per group, because they vary a "
        "lot. Surveys need more: around 30 responses per group is a common minimum. Whatever "
        "number you pick, write down why, and report the spread, not just the average.",
        "How much do repeated measurements of the same condition differ in your setup?",
        ["sample-size", "repeated-trials", "error-bars"],
    ),
    _Intent(
        "controlled_variables",
        r"\bcontroll?ed variables?\b|\bcontrol variables?\b|\bconstants?\b|\bkeep[^.?!]{0,20}"
        r"\b(the same|constant)\b|\bhold[^.?!]{0,20}\bconstant\b",
        "Controlled variables are everything other than the thing you're testing that could "
        "change your result — light, temperature, amount of water, time of day. You hold them "
        "the same for every group so they can't explain the difference you find.",
        "list everything that could affect your measurement, then for each one either hold it "
        "constant, measure it, or randomise it. Record the actual value (\"21 °C, checked "
        "daily\"), not just \"kept the same\".",
        "What could affect your measurement besides the thing you're changing?",
        ["controlled-variables", "confounding-variables"],
    ),
    _Intent(
        "control",
        r"\bcontrols?\b(?!\s+variables?)|\bcontrol group|\bbaseline\b|\bcomparison group\b",
        "A control is the version of your experiment where the thing you're testing isn't "
        "applied. It answers one question: would this have happened anyway?\n\n"
        "Without it, any result has an obvious alternative explanation. With it, you can say "
        "what your treatment actually caused, because you have something to compare against.",
        "almost every experiment needs a control. Treat it exactly like your other groups — same "
        "setup, same number of repeats, measured the same way — except for the one thing you're "
        "testing.",
        "In your experiment, what's the version where nothing is changed?",
        ["choosing-a-control-group", "designing-a-controlled-experiment"],
    ),
    _Intent(
        "confound",
        r"\bconfound|\blurking variable|\bthird variable|\bsomething else caus",
        "A confounding variable changes alongside the thing you're testing and could explain "
        "your result on its own. Classic example: the fertiliser you expect to win happens to "
        "sit closest to the window, so light and fertiliser move together and your data can't "
        "separate them.",
        "for anything that differs between your groups besides your independent variable, "
        "either hold it constant for every group or randomly assign which group gets which "
        "condition, so it can't line up with your treatment.",
        "What else differs between your groups besides the thing you're testing?",
        ["confounding-variables", "controlled-variables", "avoiding-bias"],
    ),
    _Intent(
        "design",
        r"\bdesign(ing)? (an|my|a|the|your)? ?experiment|\bexperimental design\b|"
        r"\bset ?up (an|my|the|a) experiment|\bplan (an|my|the|a) experiment|\bfair test\b|"
        r"\bfair experiment\b|\bprocedure\b|\bmethod(s|ology)?\b",
        "A controlled experiment changes one thing on purpose, keeps everything else the same, "
        "and builds in a comparison. Its skeleton is: an independent variable with a few levels, "
        "a control condition, several repeats at each level, one fixed procedure, and one main "
        "measurement taken the same way every time.",
        "write your procedure as numbered steps with quantities, detailed enough that a "
        "classmate could repeat it without asking you anything. Mix up the order you run your "
        "conditions in, instead of doing all of one group first.",
        "What's the one thing you'll change, and what will you measure?",
        ["designing-a-controlled-experiment", "pilot-experiments", "repeated-trials"],
    ),
    _Intent(
        "testable",
        r"\btestab|\bfalsifiab|\bis my hypothesis (good|ok|okay|any good|valid|right)|\bcan i test\b",
        "A hypothesis is testable when you can say, before you start, what result would prove "
        "it wrong. \"Music affects plant growth\" isn't testable — any outcome fits it. "
        "\"Plants played 60 dB of music for 6 hours a day will grow taller than silent plants "
        "over 21 days\" is, because if they don't, you'll know.",
        "if no result could make you say \"I was wrong\", rewrite the hypothesis until one can. "
        "A number and a timeframe usually do it.",
        "What specific result would mean your hypothesis was wrong?",
        ["writing-a-hypothesis", "measurable-variables"],
    ),
    _Intent(
        "hypothesis",
        r"\bhypothes[ie]s\b|\bprediction\b",
        "A hypothesis is a prediction plus a reason. The prediction says which way your "
        "measurement will move when you change your independent variable; the reason says why "
        "you expect that, based on what you already know about how it works.",
        "use the shape \"If I [change this], then [this measurement] will [go up/down], "
        "because [reason].\" If you can't fill in the \"because\", do a bit more background "
        "reading first — that's where the reason comes from.",
        "What do you expect to happen in your experiment, and why?",
        ["writing-a-hypothesis", "independent-dependent-variables"],
    ),
    _Intent(
        "error_bars",
        r"\berror bars?\b|\bstandard error\b|\buncertainty\b",
        "Error bars show how much your data vary, so a reader can tell whether the difference "
        "between groups is bigger than the noise. There are three common kinds: standard "
        "deviation (spread of individual values), standard error (how precisely you know the "
        "mean), and confidence intervals.",
        "say in the caption which kind you used (\"bars show ± 1 SD, n = 6\"). If the bars of "
        "two groups overlap a lot, be careful about claiming a difference.",
        "Do you want to show how spread out your values are, or how precisely you know each average?",
        ["error-bars", "descriptive-statistics", "choosing-a-graph"],
    ),
    _Intent(
        "descriptive",
        r"\bstandard deviation\b|\bstd\.? ?dev|\b(the|a|calculate|find|my) mean\b|\bmean (of|and|value)\b|"
        r"\bmedian\b|\baverages?\b|\bspread\b|"
        r"\brange\b|\bmode\b|\bvariance\b",
        "The mean is the average; the median is the middle value. The standard deviation is "
        "roughly the typical distance of a value from the mean — it tells a reader whether your "
        "values cluster tightly or scatter widely.",
        "always report a centre and a spread together (\"mean 4.2 cm, SD 0.6 cm\"). Use the "
        "median instead of the mean when one extreme value is dragging the average.",
        "Do your values cluster tightly, or is there one far from the rest?",
        ["descriptive-statistics", "error-bars"],
    ),
    _Intent(
        "graph",
        r"\bgraphs?\b|\bcharts?\b|\bplot\b|\bscatter|\bhistogram|\bvisuali[sz]",
        "Pick the graph from the shape of your data, not from what looks impressive. Comparing "
        "a few groups → bar chart with error bars. Two numeric variables → scatter plot. "
        "Something measured over time → line graph. One variable's distribution → histogram.",
        "label both axes with units, say what the error bars show, and skip pie charts — "
        "they almost never earn their place on a science fair poster.",
        "Is your independent variable a set of categories, or a continuous number?",
        ["choosing-a-graph", "error-bars"],
    ),
    _Intent(
        "stat_test",
        r"\bstatistical test\b|\bt-?test\b|\banova\b|\bchi.?squar|\bwhat test\b|\bwhich test\b|"
        r"\bstatistics? (should|do) i\b",
        "The test follows from three things: how many groups you're comparing, whether your "
        "outcome is a number or a category, and whether the same subjects are measured more "
        "than once.",
        "two groups with numeric results → t-test; three or more → ANOVA; same subjects "
        "measured twice → paired t-test; counts in categories → chi-square; two numeric "
        "variables → correlation. Choose the test before you collect data.",
        "How many groups are you comparing, and is your outcome a number or a category?",
        ["choosing-a-statistical-test", "statistical-significance"],
    ),
    _Intent(
        "significance",
        r"\bsignifican|\bp.?values?\b|\bp *[<=>] *0?\.\d",
        "Statistical significance answers one narrow question: if there were really no effect, "
        "how surprising would data like yours be? p = 0.03 means data this extreme would turn "
        "up about 3% of the time by chance alone. It does **not** mean there's a 97% chance "
        "you're right, and it says nothing about whether the effect is big enough to matter.",
        "p < 0.05 is the usual cut-off, but always report the size of the difference in real "
        "units alongside the p-value.",
        "How large is your difference in real units, not just whether it passed 0.05?",
        ["statistical-significance", "p-values", "confidence-intervals"],
    ),
    _Intent(
        "novelty",
        r"\bnovel|\boriginal|\bunique\b|\bdone before\b|\binnovative|\bstand out\b|\bimpressive\b",
        "At a science fair, novelty rarely means nobody has studied your topic. It means you "
        "can say precisely what your version does that existing work doesn't — often an "
        "established method applied to a new material, population or condition.",
        "find the closest existing study, then finish this sentence: \"Unlike [that study], "
        "mine [does this differently].\" Never claim nobody has ever done it.",
        "What's the closest existing study you've found?",
        ["determining-novelty", "explaining-novelty", "research-gaps"],
    ),
    _Intent(
        "judge",
        r"\bjudg(e|es|ing)\b|\binterview\b|\bwhat will they ask|\bquestions? (i|they|will).{0,15}(get|ask)",
        "Judges are mostly checking whether you understand your own project well enough to "
        "explain why you made each choice. The hard questions are rarely about results: "
        "\"why that control?\", \"what would you do with another month?\", \"what's the "
        "biggest weakness?\", \"what surprised you?\".",
        "practise explaining every choice in one or two sentences, and name your biggest "
        "limitation before a judge does — it makes you more credible, not less.",
        "What's the weakest part of your project, and what would you say if a judge pointed it out?",
        ["judge-interview", "explaining-limitations"],
    ),
    _Intent(
        "poster",
        r"\bposters?\b|\btri.?fold\b|\bdisplay board\b|\bproject board\b|\bboard\b",
        "A poster's job is to make a judge want to talk to you. The usual order: title and "
        "question at the top, then a short method (a diagram or numbered steps), your best two "
        "or three graphs as the results, and a one-sentence conclusion that answers the question.",
        "make it readable from about two metres away — titles around 72 pt or larger, "
        "headings about 36–48 pt, body text no smaller than 24 pt. Keep text to caption length "
        "and let the figures carry the story.",
        "What's the single graph that best shows your result?",
        ["poster", "choosing-a-graph"],
    ),
    _Intent(
        "abstract",
        r"\babstract\b",
        "An abstract is a short summary of the whole project, usually around 250 words: why "
        "the question matters, what you did, what you found (with numbers), and what it means.",
        "spend one or two sentences on each of those four parts, and always include your actual "
        "results — \"results will be discussed\" is the most common mistake. Check your fair's "
        "word limit.",
        "In one sentence, what was your most important result?",
        ["abstract"],
    ),
    _Intent(
        "research_question",
        r"\bresearch questions?\b|\bgood question\b|\bnarrow (down )?my (topic|question|idea)",
        "A strong research question names what you'll change, what you'll measure, and in what. "
        "\"Does water quality matter?\" is a topic; \"Does filter mesh size change how many "
        "microfibres are caught from laundry water?\" is a question you can test.",
        "keep narrowing until you can name the measurement and its unit. If you can't picture "
        "the data table, the question is still too broad.",
        "What would your data table's column headings be?",
        ["idea-to-research-question", "measurable-variables"],
    ),
    _Intent(
        "topic",
        r"\btopics?\b|\bproject ideas?\b|\bideas? for (a|my) project\b|\bwhat should i (research|study)\b",
        "Pick a topic by what you can actually measure and get access to, not by what sounds "
        "impressive. Interest keeps you going; constraints decide whether you finish.",
        "before committing, write down what you'd measure, what equipment you'd need, how many "
        "hours a week you have, and whether it needs approval. If any of those is a big "
        "question mark, narrow the idea.",
        "What are you curious about, and what could you measure at home or school?",
        ["choosing-a-topic", "idea-to-research-question"],
    ),
    _Intent(
        "variables",
        r"\bvariables?\b|\bindependent\b|\bdependent\b|\bmeasurable\b|\bwhat (am i|i'm) (chang|measur)",
        "Every experiment has three kinds of variable. The **independent** variable is the one "
        "thing you change on purpose. The **dependent** variable is what you measure to see if "
        "it mattered. **Controlled** variables are everything else you keep the same.",
        "your dependent variable should come out as a number with a unit (cm, seconds, % "
        "germinated). If you can't name the unit, make the measurement more specific first.",
        "What's the one thing you change, and what do you record as a number?",
        ["independent-dependent-variables", "measurable-variables", "controlled-variables"],
    ),
    _Intent(
        "sources",
        r"\bsources?\b|\bgoogle scholar\b|\bpubmed\b|\bcredible\b|\breliable\b|\bbackground research\b|"
        r"\bwhere (can|do|should) i (find|look|search)|\bliterature\b|\bwikipedia\b",
        "Look for primary research — the actual study, not a news article about it. Google "
        "Scholar, PubMed and your school or public library's databases are good places to "
        "start, and review articles are great because their reference lists point you to the "
        "key papers.",
        "judge a source by whether you can see its methods — who did what, with how many "
        "samples — not by how confident it sounds. Use Wikipedia to get oriented, then cite "
        "what it cites.",
        "What's the most specific search phrase you could use for your topic?",
        ["finding-credible-sources", "reading-a-scientific-paper", "literature-review"],
    ),
    _Intent(
        "paper",
        r"\b(read|understand|reading).{0,20}(paper|study|article|journal)|"
        r"\bpaper i (found|read)\b|\bhelp me understand this (paper|study)",
        "Don't read a paper front to back on the first pass — almost nobody does. Read the "
        "abstract, then the figures and their captions (those are the actual findings), then "
        "only the parts of the methods you need.",
        "after a first pass, try to write three sentences: what they asked, what they did, "
        "what they found. If you can't yet, that's normal — read the figures again.",
        "What question were the authors trying to answer?",
        ["reading-a-scientific-paper", "finding-credible-sources", "literature-review"],
    ),
    _Intent(
        "correlation",
        r"\bcorrelat|\bcausation|\bcaus(e|es|ed) (it|the)|\bdoes .{0,20} cause\b",
        "A correlation says two things move together; causation says one makes the other "
        "happen. A correlation can come from coincidence, from the effect running the other "
        "way, or from a third factor driving both.",
        "you can only claim causation if you changed the variable yourself and randomly "
        "assigned who got what. Otherwise, say \"is associated with\".",
        "Did you change your independent variable yourself, or observe it as it already was?",
        ["correlation-vs-causation", "confounding-variables"],
    ),
    _Intent(
        "outliers",
        r"\boutliers?\b|\bweird (data|point|result)|\banomal|\bthrow (out|away) .{0,15}data|"
        r"\bdata (point )?(looks|seems) wrong",
        "Never remove a data point just because it's inconvenient. You may exclude one only "
        "when you can name a documented reason it isn't valid — the equipment misread, the "
        "sample was contaminated, your notebook shows a recording error.",
        "decide your rule for excluding data before you look at the results, write down every "
        "exclusion with its reason, and report your results both with and without it.",
        "Is there a documented reason that point is invalid, or does it just look wrong?",
        ["outliers", "data-cleaning", "cherry-picking"],
    ),
    _Intent(
        "limitations",
        r"\blimitations?\b|\bweakness|\bcritique|\bcriticis|\bcriticiz|\bsources? of error\b|\berrors?\b",
        "Every project has limitations, and judges know it. Naming yours shows you understand "
        "what your design could and couldn't find, which makes you more credible.",
        "make each limitation specific and give its consequence — not \"my sample was small\" "
        "but \"with 5 plants per group, a difference smaller than about 20% would have been "
        "invisible to me.\"",
        "Which result are you least confident in, and why?",
        ["explaining-limitations", "sample-size"],
    ),
    _Intent(
        "citations",
        r"\bcitations?\b|\bcite\b|\bbibliograph|\breference list|\bworks cited|\bplagiar|\bapa\b|\bmla\b",
        "Cite anything that isn't your own data or common knowledge — including ideas you "
        "put in your own words, not just direct quotes.",
        "pick one style (APA is the usual choice for science fairs) and use it everywhere. "
        "Save each citation the moment you read the source, not at the end.",
        "Are you saving sources as you read them, or planning to find them again later?",
        ["citations", "finding-credible-sources"],
    ),
    _Intent(
        "notebook",
        r"\bnotebook|\blog ?book|\bjournal entries|\brecord keeping|\blab notebook",
        "Your notebook is evidence that you did the work, so it has to be written as you go. "
        "Date every entry and record what you did, what went wrong, what you changed and why, "
        "and your raw numbers.",
        "write an entry on every day you work on the project, and include failed attempts — "
        "a notebook with no problems in it looks made up.",
        "When did you last write an entry, and was it on the day you did the work?",
        ["research-notebook", "data-collection"],
    ),
]


# --------------------------------------------------------------------------- #
# Context-driven answers
# --------------------------------------------------------------------------- #

_NEXT_STEP = re.compile(
    r"\bwhat (should|do) i (do|work on)\b(?!\s+(with|about|if|when|for|to|in)\b)|\bnext step\b|\bwhat.?s next\b|\bwhere (do|should) i start",
    re.IGNORECASE,
)
_EXPLAIN_BACK = re.compile(
    r"\bexplain (my|the) (methodolog|method|project|design|experiment).{0,20}back\b|"
    r"\bexplain (my|the) (methodolog|method|design)\b|\bsummari[sz]e my (project|method)",
    re.IGNORECASE,
)

_STAGE_ADVICE: dict[str, tuple[str, list[str]]] = {
    "idea": (
        "You're at the idea stage, so the next move is narrowing — one topic, one measurable "
        "outcome.",
        ["choosing-a-topic", "idea-to-research-question"],
    ),
    "question_refinement": (
        "Your question is the active piece of work. It needs a named population, a variable "
        "you change, and an outcome recorded in a unit.",
        ["idea-to-research-question", "measurable-variables"],
    ),
    "background_research": (
        "Background research is the current phase: find the closest existing studies, because "
        "they define what counts as new about yours.",
        ["finding-credible-sources", "reading-a-scientific-paper", "literature-review"],
    ),
    "experimental_design": (
        "You're designing. The pieces that have to be nailed down are your control, your "
        "trial count, and what you're holding constant.",
        ["designing-a-controlled-experiment", "choosing-a-control-group", "sample-size"],
    ),
    "approval_required": (
        "Approval forms are blocking you. Nothing downstream can legitimately start until "
        "those are signed.",
        ["research-plan"],
    ),
    "experimentation": (
        "You're collecting data. The thing that matters now is discipline: same procedure "
        "every trial, notebook written the same day.",
        ["data-collection", "repeated-trials", "research-notebook"],
    ),
    "data_analysis": (
        "You're in analysis. Describe the data before you test it — means, spread, and a plot "
        "come before any p-value.",
        ["descriptive-statistics", "choosing-a-statistical-test", "choosing-a-graph"],
    ),
    "poster": (
        "Poster stage. The figures carry the project; the text exists to explain them.",
        ["poster", "choosing-a-graph", "abstract"],
    ),
    "interview_preparation": (
        "You're preparing for judging. Practise defending choices, not reciting results.",
        ["judge-interview", "explaining-limitations", "explaining-novelty"],
    ),
    "complete": (
        "The project is complete — the remaining value is in being able to discuss its limits "
        "honestly.",
        ["explaining-limitations", "judge-interview"],
    ),
}

_GAP_GUIDES: dict[str, list[str]] = {
    "control_defined": ["choosing-a-control-group"],
    "quantitative_outcome": ["measurable-variables"],
    "mechanism_explained": ["writing-a-hypothesis"],
    "literature_grounded": ["finding-credible-sources", "literature-review"],
    "differentiator_stated": ["explaining-novelty", "determining-novelty"],
}

_GAP_TEXT: dict[str, str] = {
    "control_defined": "you haven't defined a control yet",
    "quantitative_outcome": "your outcome isn't yet stated as something recordable as a number",
    "mechanism_explained": "there's no mechanism on record — why you expect what you expect",
    "literature_grounded": "no prior work is logged, so novelty can't be assessed",
    "differentiator_stated": "you haven't said what makes your version different",
}


def _next_step_reply(context: dict | None) -> AssistantReply:
    """Section 35. Delegates to the shared recommendation so the assistant and
    the Home dashboard can never tell a student two different things."""

    from app.services import next_action

    plan = next_action.compute(context)
    primary = plan["primary"]

    lines = [f"**Do this first:** {primary['action']}.", "", primary["why"]]
    if plan["secondary"]:
        lines.append("")
        lines.append("After that:")
        lines.extend(f"- {item['action']}" for item in plan["secondary"])

    guide_ids = list(primary.get("guide_ids") or [])
    for item in plan["secondary"]:
        for gid in item.get("guide_ids") or []:
            if gid not in guide_ids:
                guide_ids.append(gid)

    return AssistantReply(
        reply="\n".join(lines),
        follow_ups=[
            "Why does that matter for my project?",
            "What would a judge ask me about this?",
        ],
        guide_ids=guide_ids[:3],
    )


def _explain_back_reply(context: dict | None) -> AssistantReply:
    if not context:
        return AssistantReply(
            reply="Open this from inside a project and I'll read your methodology back to you.",
            follow_ups=[],
            guide_ids=[],
        )

    known = context.get("known") or {}
    derived = context.get("derived") or {}
    lines = [
        "Here's your project as the app currently has it on record. If any of this is "
        "wrong, that's the most useful thing you could tell me.",
        "",
        f"**Question:** {context.get('question')}",
    ]
    for key, label in (
        ("independent_variable", "You change"),
        ("dependent_variable", "You measure"),
        ("measurement", "Measured by"),
        ("population", "In"),
        ("control", "Control"),
        ("trials", "Trials"),
        ("test_method", "Test method"),
        ("success_metric", "Success metric"),
    ):
        if known.get(key):
            lines.append(f"**{label}:** {known[key]}")

    gaps = [_GAP_TEXT[k] for k, ok in derived.items() if k in _GAP_TEXT and not ok]
    if gaps:
        lines.append("")
        lines.append("What's missing from that picture: " + "; ".join(gaps) + ".")

    return AssistantReply(
        reply="\n".join(lines),
        follow_ups=[
            "Which part of that is weakest?",
            "What would a judge push on first?",
        ],
        guide_ids=["designing-a-controlled-experiment"],
    )


def _weakness_reply(context: dict | None) -> AssistantReply | None:
    """Only fires with a project attached — otherwise the topic router handles it."""

    if not context:
        return None
    derived = context.get("derived") or {}
    evaluation = context.get("evaluation") or {}
    issues = context.get("question_issues") or []
    gaps = [_GAP_TEXT[k] for k, ok in derived.items() if k in _GAP_TEXT and not ok]

    if not gaps and not issues and not evaluation.get("weak_criteria"):
        return None

    lines = ["Reading your project as it stands, these are the things a judge would find:", ""]
    n = 0
    for issue in issues[:2]:
        n += 1
        lines.append(f"{n}. {issue}")
    for gap in gaps[:3]:
        n += 1
        lines.append(f"{n}. On the record, {gap}.")
    stale = " (from before you changed your answers)" if evaluation.get("out_of_date") else ""
    for item in (evaluation.get("weak_criteria") or [])[:2]:
        n += 1
        lines.append(
            f"{n}. {str(item.get('criterion', '')).replace('_', ' ').capitalize()} scored "
            f"{item.get('score')}/100 in the last evaluation{stale}."
        )
    lines.append("")
    lines.append(
        "None of these are fatal this far out. They're fatal on the morning of judging, "
        "which is why they're worth attacking now."
    )

    guide_ids: list[str] = []
    for key, ok in derived.items():
        if key in _GAP_GUIDES and not ok:
            guide_ids.extend(_GAP_GUIDES[key])
    return AssistantReply(
        reply="\n".join(lines),
        follow_ups=["How do I fix the first one?", "Which of these matters most?"],
        guide_ids=list(dict.fromkeys(guide_ids))[:3],
    )


_WEAKNESS = re.compile(
    r"\bweakness|\bwhat.{0,20}wrong|\bfind (the )?(flaws|problems|weaknesses)|"
    r"\bcritique my|\bchallenge my|\bpoke holes",
    re.IGNORECASE,
)


# --------------------------------------------------------------------------- #
# Entry point
# --------------------------------------------------------------------------- #


def reply(message: str, context: dict | None, history: list | None = None) -> AssistantReply:
    """The offline mentor's answer, marked as offline so the UI can say so."""

    result = _reply(message, context, history)
    result.offline = True
    return result


def _reply(message: str, context: dict | None, history: list | None = None) -> AssistantReply:
    """Route one student message to a mentor response."""

    text = (message or "").strip()
    if not text:
        return AssistantReply(
            reply="Ask me anything about your project — or tell me what you're stuck on.",
            follow_ups=[],
            guide_ids=[],
        )

    # 1. Section 14 gate, before anything else.
    if _asks_for_the_work(text):
        lowered = text.lower()
        for needle, (body, follow_ups, guides) in _REDIRECTS.items():
            if needle in lowered:
                return AssistantReply(reply=body, follow_ups=follow_ups, guide_ids=guides)
        body, follow_ups, guides = _REDIRECT_DEFAULT
        return AssistantReply(reply=body, follow_ups=follow_ups, guide_ids=guides)

    # 2. Something the student attached (a graph, a bookmark, a passage), but only when
    #    the question is about it. "How many plants do I need?" gets the normal answer.
    material = (context or {}).get("attachment")
    if material and refers_to_material(text, material):
        return _about_material(text, material, context)

    # 3. Context-driven intents.
    if _NEXT_STEP.search(text):
        return _next_step_reply(context)
    if _EXPLAIN_BACK.search(text):
        return _explain_back_reply(context)
    if _WEAKNESS.search(text):
        found = _weakness_reply(context)
        if found is not None:
            return found

    # 4. Topic router — best match wins, ties broken by declaration order.
    best: _Intent | None = None
    best_hits = 0
    for intent in INTENTS:
        hits = len(intent.pattern.findall(text))
        if hits > best_hits:
            best, best_hits = intent, hits
    if best is not None:
        note = _contextual_note(best.key, context) if context else None
        # The question is part of the answer, so there are no one-tap follow-ups.
        return AssistantReply(reply=best.body(note), follow_ups=[], guide_ids=best.guide_ids)

    # 5. Nothing matched. With something attached, the question is most likely about
    #    it; otherwise say so honestly rather than improvising.
    if material:
        return _about_material(text, material, context)
    return _fallback(text, context)


def _contextual_note(intent_key: str, context: dict) -> str | None:
    """Tie the general explanation back to this specific project."""

    derived = context.get("derived") or {}
    known = context.get("known") or {}
    if intent_key == "control" and not derived.get("control_defined"):
        return (
            "**In your project:** there's no control on record yet. That's the gap to close "
            "before you start collecting data, not after."
        )
    if intent_key == "variables" and not derived.get("quantitative_outcome"):
        return (
            "**In your project:** your dependent variable isn't yet recorded as something "
            "with a unit. That's the first thing to fix here."
        )
    if intent_key == "novelty" and not derived.get("literature_grounded"):
        return (
            "**In your project:** no prior work is logged yet, so there's nothing to compare "
            "against. Novelty can't honestly be assessed until there is."
        )
    if intent_key == "sample_size" and known.get("trials"):
        return f"**In your project:** you currently have \"{known['trials']}\" on record for trials."
    if intent_key == "stat_test" and not derived.get("stats_aware"):
        return (
            "**In your project:** no analysis plan is on record yet. Deciding the test before "
            "you collect data is what stops you fishing for a result afterwards."
        )
    return None


_STOPWORDS = frozenset(
    "about after again also because been being could does doing done each from have having "
    "help into just know like make many more most much need only other over same should "
    "some such than that their them then there these they this those very want what when "
    "where which while will with would your yours project experiment science fair".split()
)


def _closest_guides(text: str) -> list[str]:
    """Research Library guides whose title, tags or summary share words with the question."""

    words = {w for w in re.findall(r"[a-z]+", text.lower()) if len(w) >= 4 and w not in _STOPWORDS}
    if not words:
        return []
    scored: list[tuple[int, str]] = []
    for guide in guides.ALL_GUIDES:
        title = set(re.findall(r"[a-z]+", guide.title.lower()))
        tags = {part for tag in guide.tags for part in tag.lower().split("_")}
        summary = set(re.findall(r"[a-z]+", guide.summary.lower()))
        score = 0
        for word in words:
            stem = word[:5]
            if any(t.startswith(stem) for t in title):
                score += 3
            if any(t.startswith(stem) for t in tags):
                score += 2
            if any(t.startswith(stem) for t in summary):
                score += 1
        if score >= 3:
            scored.append((score, guide.id))
    scored.sort(key=lambda pair: -pair[0])
    return [gid for _score, gid in scored[:2]]


def _fallback(text: str, context: dict | None) -> AssistantReply:
    closest = _closest_guides(text)
    if closest:
        pointer = (
            "The closest match in the Research Library is linked below — it may cover what "
            "you're after."
        )
        guide_ids = closest
    else:
        stage = (context or {}).get("stage", "")
        _lead, stage_guides = _STAGE_ADVICE.get(stage, ("", []))
        guide_ids = stage_guides[:2]
        pointer = (
            "I couldn't find a Research Library guide that matches it either"
            + (", so I've linked the guides for the stage your project is at." if guide_ids else ".")
        )
    return AssistantReply(
        reply=(
            "I don't have a good answer for that one. The built-in guidance covers a fixed set "
            "of research topics, and this question isn't one of them — that's a gap in the "
            "guidance, not a problem with your question.\n\n"
            f"{pointer}\n\n"
            "I can explain sample size, controls, variables, hypotheses, statistics, graphs, "
            "outliers, sources, citations, safety approval, posters, abstracts and judging. "
            "With a project open, I can also tell you what to work on next."
        ),
        follow_ups=[],
        guide_ids=guide_ids,
    )


# --------------------------------------------------------------------------- #
# Questions about attached material (a graph, a bookmark, a pasted passage).
# Every number here is computed from the student's own material.
# --------------------------------------------------------------------------- #


_GRAPH_NOUNS = r"graph|chart|plot|figure|data|dataset|results?|numbers|readings?|values|trials|groups|bars|points|line|trend|outliers?|means|averages|spread|error bars"
_TEXT_NOUNS = (r"paper|article|study|passage|abstract|excerpt|source|bookmark|link|text|page|findings?|results?|"
               r"authors|researchers|conclusion|conclusions")
# Words a graph's own labels often use that are also everyday question words.
_COMMON_LABELS = {"score", "scores", "time", "value", "values", "data", "result", "results", "count", "number",
                  "trial", "trials", "group", "height", "mass", "length", "size", "day", "days", "week", "weeks"}


def refers_to_material(text: str, material: dict) -> bool:
    """Is this question about the attached graph, bookmark or passage?

    Yes when it points at it ("this graph", "the paper", "what did they find?",
    "is this significant?", "about this") or names something in it (a group or
    column on the graph, the source's title). A general methods question asked
    with something attached is answered normally."""
    lowered = text.lower()
    is_graph = material.get("kind") == "graph"
    nouns = _GRAPH_NOUNS if is_graph else _TEXT_NOUNS
    core = r"graph|chart|plot|figure|data|dataset|readings|groups|bars|trend|spread|outliers?" if is_graph else (
        r"paper|article|study|passage|abstract|excerpt|source|bookmark|link|authors|researchers|findings")
    mine = r"graph|chart|plot|figure|data|dataset|results|readings" if is_graph else r"bookmark|link"
    patterns = [
        rf"\b(?:this|that|these|those|attached|above)\s+(?:\w+\s+)?(?:{nouns})\b",
        rf"\bthe\s+(?:{core})\b",
        rf"\bmy\s+(?:{mine})\b",
        r"\b(?:it|this|that|they|these)\s+(?:show|shows|say|says|mean|means|find|found|tell|tells|suggest|suggests|"
        r"conclude|concluded|measure|measured|relate|relates|apply|applies|prove|proves|support|supports)\b",
        r"\b(?:explain|summari[sz]e|interpret|describe|analy[sz]e|read|cite|reference|trust|check|evaluate)\s+"
        r"(?:it|this|that|them|these|those)\b",
        r"^\s*(?:is|are|was|were|does|do|can)\s+(?:this|that|these|those)\b",
        r"\babout\s+(?:this|it|that|these|them)\b",
        # "Is the difference significant?" but not "the difference between mean and SD".
        r"\b(?:is|are)\s+(?:it|they|the difference|the gap)\s+(?:statistically\s+)?(?:significant|real|reliable)\b",
        r"\bthe (?:difference|gap)\b(?!\s+between)",
    ]
    if not is_graph:
        patterns.append(r"\b(?:they|the authors|the researchers)\s+(?:\w+\s+)?(?:find|found|measure|measured|test|"
                        r"tested|conclude|concluded|use|used|compare|compared|show|showed|do|did|change|changed)\b")
    if any(re.search(p, lowered) for p in patterns):
        return True

    names: list[str] = []
    title = (material.get("title") or "").strip()
    if len(title.split()) >= 2:
        names.append(title)
    if is_graph:
        names.append(material.get("x_label") or "")
        for series in material.get("series") or []:
            names.append(series.get("name") or "")
            names.extend(str(g.get("x") or "") for g in series.get("groups") or [] if not material.get("numeric_x"))
    for name in names:
        name = name.strip().lower()
        if len(name) < 3 or name in _COMMON_LABELS or name.replace(".", "").isdigit():
            continue
        if re.search(rf"(?<!\w){re.escape(name)}(?!\w)", lowered):
            return True
    return False


def _about_material(text: str, material: dict, context: dict | None) -> AssistantReply:
    kind = material.get("kind")
    if kind == "graph":
        return _about_graph(text, material)
    if kind == "bookmark" and not material.get("note"):
        return _about_bare_bookmark(material)
    return _about_text(text, material, context)


# Fewer readings than this in a group, and the graph reply warns plainly about small samples.
SMALL_GROUP = 5


def _about_graph(text: str, g: dict) -> AssistantReply:
    from app.services.material import fmt

    lowered = text.lower()
    x_label = g.get("x_label") or "x"
    numeric = bool(g.get("numeric_x"))
    title = g.get("title")
    usable = [s for s in g.get("series", []) if s.get("n_values")]
    if not usable:
        return AssistantReply(
            reply=f"I couldn't find any numbers to work with in “{title}”. "
            "Check that the columns you chose for the y-axis hold numbers, then ask again.",
            follow_ups=[],
            guide_ids=["data-cleaning"],
        )

    def where(x: str) -> str:
        # "at Mesh size = 50" for a number line, "for Classical" for categories.
        return f"at {x_label} = {x}" if numeric else f"for {x}"

    blocks = [f"**What “{title}” shows** (worked out from your data):"]
    bullets: list[str] = []
    guides: list[str] = []
    questions: list[str] = []

    def add_guide(gid: str) -> None:
        if gid not in guides:
            guides.append(gid)

    for s in usable[:3]:
        name, hi, lo = s["name"], s["highest"], s["lowest"]
        if s["group_count"] > 1:
            bullets.append(
                f"**{name}** is highest {where(hi['x'])} (mean {fmt(hi['mean'])}) and lowest {where(lo['x'])} "
                f"(mean {fmt(lo['mean'])}), from {s['n_values']} readings."
            )
        else:
            bullets.append(f"**{name}**: {s['n_values']} readings from {fmt(s['min'])} to {fmt(s['max'])}.")
        trend = s.get("trend")
        if trend and trend["direction"] != "none":
            verb = "rise" if trend["direction"] == "rises" else "fall"
            bullets.append(
                f"As {x_label} goes up, {name} tends to {verb} (r = {trend['r']:.2f}). "
                "That's a pattern, not proof that one causes the other."
            )
            add_guide("correlation-vs-causation")
        elif trend:
            bullets.append(f"There's no clear straight-line trend between {x_label} and {name} (r = {trend['r']:.2f}).")
    blocks.append("\n".join(f"- {b}" for b in bullets))

    first = usable[0]
    name = first["name"]
    each = f"{x_label} value" if numeric else "group"
    small = first["smallest_group_n"]
    if first["group_count"] > 1:
        if small == 1:
            blocks.append(f"Each {each} has only one reading, so there's no way to see how much results vary. "
                          "Repeated trials would let you add error bars and see whether a difference holds up.")
            add_guide("repeated-trials")
            questions.append(f"How many trials did you run for each {each}, and why that many?")
        elif small < SMALL_GROUP:
            few = f"only {small} readings in each group" if all(
                g["n"] == small for g in first.get("groups", [])) else f"as few as {small} readings in a group"
            blocks.append(f"**Small samples:** {name} has {few}. With this few, one unusual reading can move a mean "
                          "a lot, and a gap between groups this size can easily come from chance. Treat it as a "
                          "hint to test further, not a result.")
            add_guide("sample-size")
            questions.append(f"How many trials did you run for each {each}, and why that many?")

        comparison = first.get("comparison")
        if comparison:
            p = comparison["p"]
            shown = "p < 0.001" if p < 0.001 else f"p ≈ {p:.2f}" if p >= 0.01 else f"p ≈ {p:.3f}"
            label = (lambda x: f"{x_label} = {x}") if numeric else (lambda x: x)
            pair = f"{label(comparison['a'])} with {label(comparison['b'])}"
            if p >= 0.05:
                blocks.append(f"**How sure can you be?** A Welch's t-test comparing {pair} gives {shown}. That's "
                              "above the usual 0.05 cut-off, so these readings can't show the difference is real "
                              "yet: chance could explain it. More trials per group would tell you more.")
            else:
                caveat = (f" With so few readings, one unusual trial could change that, so check your method "
                          "and report how many trials you ran.") if small < SMALL_GROUP else ""
                blocks.append(f"**How sure can you be?** A Welch's t-test comparing {pair} gives {shown}. That's "
                              f"below the usual 0.05 cut-off, so chance alone is an unlikely explanation.{caveat}")
            add_guide("choosing-a-statistical-test")
        elif first["group_count"] > 2 and small >= 2:
            blocks.append("**How sure can you be?** With more than two groups, comparing just the highest with the "
                          "lowest makes the gap look more certain than it is. A test across all the groups (often "
                          "an ANOVA) is the usual next step.")
            add_guide("choosing-a-statistical-test")

    outliers = first.get("outliers") or []
    if outliers:
        o = outliers[0]
        others = o.get("others") or []
        if others:
            listed = ", ".join(fmt(v) for v in others[:-1]) + (" and " if len(others) > 1 else "") + fmt(others[-1])
            line = (f"**One reading stands apart:** {fmt(o['value'])} {where(o['x'])} is far from the other "
                    f"readings there ({listed}).")
        else:
            line = f"**One reading stands apart:** {fmt(o['value'])} {where(o['x'])}."
        if o.get("mean_without") is not None and others and len(others) < SMALL_GROUP:
            line += (f" With so few readings it moves that mean a lot: {fmt(o['mean_with'])} with it, "
                     f"{fmt(o['mean_without'])} without.")
        line += (" Keep it in your data and check your notebook for what happened in that trial. If you find a "
                 "clear cause, explain it in your write-up rather than quietly removing it.")
        blocks.append(line)
        add_guide("outliers")
        questions.append(f"What happened in the trial that gave {fmt(o['value'])}?")

    if first["skipped"]:
        blocks.append(f"{first['skipped']} cells weren't numbers and were left out.")

    if re.search(r"signific|p[- ]?value|t[- ]?test|statistic", lowered):
        blocks.append("Whether a difference is statistically significant needs a test (for two groups, often a t-test). "
                      "The guide below helps you pick one.")
        guides.insert(0, "choosing-a-statistical-test")

    if first["group_count"] > 1:
        best = f"{x_label} = {first['highest']['x']}" if numeric else first["highest"]["x"]
        questions.insert(0, f"Why do you think {best} gave the highest {first['name']}?")
    if first.get("trend") and first["trend"]["direction"] != "none" and numeric:
        questions.append("Would the pattern keep going beyond the values you tested? How could you check?")
    questions.append("What would you change if you ran this again?")

    blocks.append("**Questions a judge could ask about this graph:**")
    blocks.append("\n".join(f"- {q}" for q in questions[:3]))

    return AssistantReply(
        reply="\n\n".join(blocks),
        follow_ups=[questions[0], "What does the spread in my data mean?"][:2],
        guide_ids=(guides or ["descriptive-statistics"])[:3],
    )


def _about_bare_bookmark(b: dict) -> AssistantReply:
    from urllib.parse import urlparse

    host = urlparse(b.get("url") or "").netloc.removeprefix("www.")
    blocks = [
        f"I only have the title and link for “{b.get('title')}”, not its text. Paste the abstract or a passage "
        "(Attach → A passage) and I'll pick out what it found and how.",
        "Meanwhile, check the source itself:",
        "\n".join([
            f"- **Who published it?** It's on {host or 'an unknown site'}. A journal, university or government site "
            "is a stronger start than a blog.",
            "- **Is it peer-reviewed?** Look for a journal name, a DOI and a Methods section.",
            "- **How old is it?** Older isn't wrong, but check whether newer work agrees.",
            "- **Does it show its data?** Claims with numbers and methods beat claims without.",
        ]),
    ]
    return AssistantReply(
        reply="\n\n".join(blocks),
        follow_ups=["How do I tell if a source is credible?", "How do I cite this?"],
        guide_ids=["finding-credible-sources", "citations"],
    )


_COMPARED = re.compile(r"\b(?:compared (?:to|with)|versus|vs\.?)\s+([^.,;()]{3,40})", re.IGNORECASE)


def _about_text(text: str, m: dict, context: dict | None) -> AssistantReply:
    summary = m.get("summary") or {}
    source = "from your notes" if m.get("kind") == "bookmark" else "from the passage you pasted"
    blocks = [f"**Reading guide for “{m.get('title')}”** ({source}; I haven't seen the full paper):"]
    guides = ["reading-a-scientific-paper"]

    findings = summary.get("findings") or []
    if findings:
        blocks.append("Sentences that state findings:")
        blocks.append("\n".join(f"- “{s}”" for s in findings))
    else:
        blocks.append("I couldn't find a sentence that states a result. Findings usually sit in the Abstract, "
                      "Results or Discussion.")

    facts: list[str] = []
    sizes = summary.get("sample_sizes") or []
    if sizes:
        facts.append(f"**Sample size:** {', '.join(sizes)}. Is that enough for the claim it supports?")
    else:
        facts.append("**Sample size:** I didn't spot one here. Check the Methods for how many subjects, samples or "
                     "trials were used before you trust the result.")
        guides.append("sample-size")

    stats = summary.get("statistics") or []
    if stats:
        facts.append(f"**Statistics:** {', '.join(stats)}. A p-value says how surprising the result would be if "
                     "there were no real effect. It doesn't say how big the effect is.")
        guides.append("p-values")

    design = summary.get("design_words") or []
    compared = _COMPARED.search(m.get("text") or m.get("note") or "")
    if design:
        facts.append(f"**Design:** mentions {', '.join(design)}.")
    elif compared:
        facts.append(f"**Design:** it compares against {compared.group(1).strip()}. Check the Methods for how "
                     "subjects were assigned to each group.")
    else:
        facts.append("**Design:** I didn't see a control group or randomisation named here. Check the Methods for "
                     "what they compared against.")
    blocks.append("\n".join(f"- {f}" for f in facts))

    question = (context or {}).get("question")
    tie = f" How does it bear on your question, “{question}”" if question else " How is their setup different from yours"
    blocks.append("**Questions to answer as you read:**")
    blocks.append("\n".join([
        "- What did they change, and what did they measure?",
        f"- Does the finding support or challenge your hypothesis?{tie}?",
        "- What limitation do the authors admit, and does it affect you too?",
    ]))

    return AssistantReply(
        reply="\n\n".join(blocks),
        follow_ups=["How does this relate to my project?", "How do I cite this?"],
        guide_ids=guides[:3],
    )
