import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import Molecule from "../poster/Molecule";
import { prefersReducedMotion } from "../poster/motion";

/**
 * The signed-out home page: the Poster design at full volume. Every line
 * below describes something the app does today; nothing here is a mock-up
 * of data or a feature that isn't built.
 */

const PROMISE =
  "Research Coach interviews you about your idea, tells you honestly how ready it is, and walks you from a rough question to a poster and a judge interview. It never flatters, and it never pretends to know what it doesn't.";

const JOURNEY = [
  { title: "Sharpen the question", body: "An interview that pushes back on vague answers, and a scored rewrite with its full revision history." },
  { title: "Know what's known", body: "A novelty check against the projects that turn up at every fair, so you find out before a judge does." },
  { title: "Commit to a prediction", body: "It asks why you expect what you expect, and won't accept a guess without a reason behind it." },
  { title: "Design a fair test", body: "Variables, controls, units and trials, turned into a written research plan." },
  { title: "Run it on schedule", body: "A timeline planned backwards from your fair date, with this week's tasks up front." },
  { title: "Check it against the rubric", body: "An AzSEF-style rubric scored line by line, with each score marked as evidence or estimate." },
  { title: "Show and defend it", body: "Section-by-section poster coaching, then practice with a mock judge who asks follow-ups." },
];

const FEATURES = [
  "Research question coaching, with a full revision history",
  "Novelty analysis against common fair archetypes",
  "AzSEF-style rubric feedback, scored line by line",
  "Competition-aware timeline planning",
  "Poster layout and section-by-section support",
  "Judge interview practice with a mock interviewer",
  "A progress molecule that builds as you reach each milestone",
];

const CLUBS = [
  "Create a workspace for a school, class or club, and invite people by link or join code",
  "See every project's stage and progress in one table",
  "An attention queue for who is behind, blocked or quiet",
  "Leave feedback on a project without signing in as the student",
  "Assign mentors and see their workload",
];

const HONESTY = [
  { title: "Scores are capped by evidence", body: "A project that has answered four questions cannot score 80. Unassessed parts show as unscored, never as a guess." },
  { title: "No invented sources", body: "No literature search is faked. When it can't know something, it says so in plain words." },
  { title: "Safety is never delegated", body: "Whether a project might need approval comes from explicit rules, not a model's best guess." },
];

const START = "/sign-in?mode=up&intent=project";

/** Sections spring in as they scroll into view. Without IntersectionObserver
 *  or with reduced motion, everything is simply there. */
function useReveal() {
  useEffect(() => {
    const items = Array.from(document.querySelectorAll<HTMLElement>(".pst [data-reveal]"));
    if (typeof IntersectionObserver === "undefined" || prefersReducedMotion()) {
      items.forEach((el) => el.classList.add("is-in"));
      return;
    }
    const io = new IntersectionObserver(
      (entries) =>
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-in");
            io.unobserve(entry.target);
          }
        }),
      { rootMargin: "0px 0px -8% 0px" },
    );
    items.forEach((el) => io.observe(el));
    return () => io.disconnect();
  }, []);
}

export default function Landing() {
  const [params] = useSearchParams();
  const justDeleted = params.get("deleted") === "1";
  // The hint only makes sense once the 3D is live, not over the still picture.
  const [live, setLive] = useState(false);
  useReveal();

  return (
    <div className="pst">
      {justDeleted && (
        <div className="pst-notice" role="status">
          Your account and its data have been deleted.
        </div>
      )}
      <header className="pst-top">
        <Link to="/" className="pst-wordmark">
          <span className="brand__mark" aria-hidden="true" />
          Research Coach
        </Link>
        <Link className="pst-signin" to="/sign-in">
          Sign in
        </Link>
      </header>

      <main>
        <section className="pst-hero">
          <h1 className="pst-giant">
            Build
            <br />
            your idea
            <br />
            into science.
          </h1>
          <Molecule
            className="pst-stage"
            variant="hero"
            onReady={() => setLive(true)}
            label="A toy molecule of seven atoms, one for each stage of a research project"
          />
          <div className="pst-hero__side">
            <p>{PROMISE}</p>
            <div className="pst-hero__actions">
              <Link className="pst-btn" to={START}>
                Start a project
              </Link>
              {live && <span className="pst-tip">Drag the molecule. Poke it.</span>}
            </div>
          </div>
        </section>

        <section className="pst-steps" aria-labelledby="steps-title">
          <h2 id="steps-title" className="pst-big" data-reveal>
            Seven atoms. One project.
          </h2>
          <p className="pst-lede" data-reveal>
            Each milestone you reach adds an atom to your project's molecule.
          </p>
          <div className="pst-steps__grid">
            {JOURNEY.map((step, i) => (
              <article key={step.title} className="pst-card" data-reveal>
                <span className="pst-card__n" aria-hidden="true">
                  {i + 1}
                </span>
                <h3>{step.title}</h3>
                <p>{step.body}</p>
              </article>
            ))}
          </div>
        </section>

        <section className="pst-white" aria-labelledby="kit-title">
          <div className="pst-cols">
            <div>
              <h2 id="kit-title" className="pst-big" data-reveal>
                What's in the kit
              </h2>
              <ul className="pst-list">
                {FEATURES.map((f) => (
                  <li key={f} data-reveal>
                    {f}
                  </li>
                ))}
              </ul>
            </div>
            <div className="pst-honest">
              {HONESTY.map((h) => (
                <article key={h.title} className="pst-sticker" data-reveal>
                  <h3>{h.title}</h3>
                  <p>{h.body}</p>
                </article>
              ))}
            </div>
          </div>
        </section>

        <section className="pst-clubs" aria-labelledby="clubs-title">
          <h2 id="clubs-title" className="pst-big" data-reveal>
            Running a club?
          </h2>
          <ul>
            {CLUBS.map((c) => (
              <li key={c} data-reveal>
                {c}
              </li>
            ))}
          </ul>
          <Link className="pst-btn pst-btn--outline" to="/sign-in?mode=up&intent=workspace">
            Set up a workspace
          </Link>
        </section>

        <section className="pst-end">
          <h2 className="pst-giant" data-reveal>
            Go make something real.
          </h2>
          <Link className="pst-btn pst-btn--ink" to={START}>
            Create a free account
          </Link>
        </section>
      </main>

      <footer className="pst-foot">
        <span>Research Coach. Not affiliated with AzSEF or ISEF.</span>
        <span>
          <Link to="/privacy">Privacy</Link> · <Link to="/terms">Terms</Link>
        </span>
      </footer>
    </div>
  );
}
