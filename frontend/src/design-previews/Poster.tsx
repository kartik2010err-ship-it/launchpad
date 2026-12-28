import { CLUBS, FEATURES, HONESTY, JOURNEY, PROMISE } from "./content";
import MoleculeCanvas from "./MoleculeCanvas";
import { SIGN_IN, SIGN_UP, useReveal } from "./shared";
import "./poster.css";

export default function Poster() {
  useReveal("pst");
  return (
    <div className="pst">
      <header className="pst-top">
        <span className="pst-wordmark">Research Coach</span>
        <a className="pst-signin" href={SIGN_IN}>
          Sign in
        </a>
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
        <MoleculeCanvas
          className="pst-stage"
          variant="hero"
          label="A toy molecule of seven atoms, one for each stage of a research project"
        />
        <div className="pst-hero__side">
          <p>{PROMISE}</p>
          <a className="pst-btn" href={SIGN_UP}>
            Start a project
          </a>
          <span className="pst-tip">Drag the molecule, poke it, scroll.</span>
        </div>
      </section>

      <section className="pst-steps">
        <h2 className="pst-big" data-reveal>
          Seven atoms. One project.
        </h2>
        <div className="pst-steps__grid">
          {JOURNEY.map((step) => (
            <article key={step.key} className="pst-card" data-reveal>
              <h3>{step.title}</h3>
              <p>{step.body}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="pst-white">
        <div className="pst-cols">
          <div>
            <h2 className="pst-big" data-reveal>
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

      <section className="pst-clubs">
        <h2 className="pst-big" data-reveal>
          Running a club?
        </h2>
        <ul>
          {CLUBS.map((c) => (
            <li key={c} data-reveal>
              {c}
            </li>
          ))}
        </ul>
      </section>

      <section className="pst-end">
        <h2 className="pst-giant" data-reveal>
          Go make something real.
        </h2>
        <a className="pst-btn pst-btn--ink" href={SIGN_UP}>
          Create a free account
        </a>
      </section>

      </main>

      <footer className="pst-foot">
        <span>Research Coach. Not affiliated with AzSEF or ISEF.</span>
        <span>
          <a href="https://www.researchcoach.app/privacy">Privacy</a> · <a href="https://www.researchcoach.app/terms">Terms</a>
        </span>
      </footer>
    </div>
  );
}
