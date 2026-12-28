// Sample content for the in-app mockups. The milestone names, descriptions
// and completion rules are the real ones from backend/app/services/milestones.py;
// the project, tasks, comments and notebook entries are invented examples and
// are labelled as such on every screen.

export interface SampleMilestone {
  key: string;
  label: string;
  what: string;
  rule: string;
  action: string;
  done: boolean;
  source?: "auto" | "manual";
  when?: string;
}

export const MILESTONES: SampleMilestone[] = [
  {
    key: "question",
    label: "Research question",
    what: "A focused, testable question you can defend.",
    rule: "Completes when the latest evaluation scores your question 68 or higher.",
    action: "Refine your question",
    done: true,
    source: "auto",
    when: "Nov 18",
  },
  {
    key: "background_research",
    label: "Background research",
    what: "You know what is already known, and from which sources.",
    rule: "Completes when the interview accepts your answer about prior work: name specific sources and what they found.",
    action: "Answer the prior-work question",
    done: true,
    source: "auto",
    when: "Nov 29",
  },
  {
    key: "hypothesis",
    label: "Hypothesis",
    what: "What you expect to happen, and why.",
    rule: "Completes when the interview accepts your prediction and the mechanism behind it.",
    action: "Answer the hypothesis questions",
    done: true,
    source: "auto",
    when: "Dec 6",
  },
  {
    key: "method",
    label: "Method",
    what: "How you will run a fair test.",
    rule: "Completes when the interview accepts your variables, measurement method and control.",
    action: "Answer the method questions",
    done: false,
  },
  {
    key: "data",
    label: "Data collected",
    what: "Your experiment or tests are done and recorded.",
    rule: "Completes when every experimentation task on your timeline is marked complete.",
    action: "Log results in your notebook",
    done: false,
  },
  {
    key: "analysis",
    label: "Analysis",
    what: "You have worked out what your data shows.",
    rule: "Completes when every analysis task on your timeline is marked complete.",
    action: "Open your timeline",
    done: false,
  },
  {
    key: "poster",
    label: "Poster",
    what: "Every poster section has a real draft.",
    rule: "Completes when every section in your poster plan has at least 20 words.",
    action: "Draft your poster",
    done: false,
  },
];

export const PROJECT = {
  title: "Leaf size and water loss",
  question:
    "How does leaf surface area affect the rate of transpiration in basil plants kept under the same light and temperature?",
  stage: "Design",
  category: "Environmental science",
  type: "Experiment",
  version: 4,
  deadline: "Feb 20, 2027",
  daysLeft: 54,
  tasksDone: 31,
};

export const RISK = "Your method still has no control group. Judges look for one first, and it changes how many plants you need to buy this week.";

export const BLOCKED = [{ title: "Order a digital scale (0.01 g)", note: "waiting on your teacher to approve the purchase" }];

export const TASKS = [
  {
    title: "Write down your control setup",
    detail: "Same pot, soil, light and water; leaves left untrimmed.",
    priority: "Critical",
    tone: "flag" as const,
    source: "Verified requirement",
    sourceTone: "ok" as const,
    due: "Jan 2",
    hours: 1,
  },
  {
    title: "Decide how you'll measure leaf area",
    detail: "Grid paper tracing or a phone photo with a ruler in frame.",
    priority: "High",
    tone: "warn" as const,
    source: "Club milestone",
    sourceTone: "neutral" as const,
    due: "Jan 3",
    hours: 1.5,
  },
  {
    title: "Run a two-day trial with three plants",
    detail: "Check the scale reads the same pot twice before trusting it.",
    priority: "Medium",
    tone: "neutral" as const,
    source: "Unverified — confirm officially",
    sourceTone: "warn" as const,
    due: "Jan 6",
    hours: 2,
  },
];

export const MENTOR = {
  name: "Ms. Alvarez",
  role: "Mentor",
  when: "Yesterday",
  text: "Good revision on the question. Before you buy plants, sketch the control group and send it to me; I'll check it before Friday.",
};

export const NOTEBOOK = [
  { id: "n7", date: "Dec 27", title: "Trial run: weighing pots", minutes: 52, bookmarked: true, kind: "Experiment" },
  { id: "n6", date: "Dec 22", title: "Leaf area: grid paper vs photo", minutes: 38, bookmarked: false, kind: "Method" },
  { id: "n5", date: "Dec 19", title: "Notes from Ms. Alvarez", minutes: 15, bookmarked: true, kind: "Meeting" },
  { id: "n4", date: "Dec 14", title: "Why plants close their stomata", minutes: 64, bookmarked: false, kind: "Research" },
  { id: "n3", date: "Dec 9", title: "Shopping list and costs", minutes: 20, bookmarked: false, kind: "Planning" },
];

export const READINGS = [
  { time: "8:00", pot: "A1 (trimmed to 50%)", before: "412.36", after: "398.10" },
  { time: "8:00", pot: "A2 (untrimmed)", before: "418.92", after: "397.55" },
  { time: "8:00", pot: "A3 (control)", before: "415.04", after: "394.71" },
];

export const HISTORY = [
  { when: "Today, 4:12 PM", what: "Added second reading for A3", by: "You", current: true },
  { when: "Today, 3:40 PM", what: "Wrote setup and first readings", by: "You" },
  { when: "Dec 27, 9:05 PM", what: "Created from template “Experiment session”", by: "You" },
];
