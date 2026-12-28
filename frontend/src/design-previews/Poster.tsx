import { CLUBS, FEATURES, HONESTY, JOURNEY, PROMISE } from "./content";
import { SIGN_IN, SIGN_UP, Scene, useReveal } from "./shared";
import "./poster.css";

const loadMolecule = () => import("./scenes/molecule");

/** A flat molecule for reduced motion and no-WebGL devices. */
function MoleculeStill() {
  const atoms: [number, number, number, string][] = [
    [200, 200, 70, "#1e5bff"], [330, 130, 48, "#ffffff"], [80, 120, 52, "#121212"],
    [230, 330, 45, "#ffffff"], [120, 300, 38, "#1e5bff"], [345, 290, 42, "#121212"],
  ];
  const bonds = [[0, 1], [0, 2], [0, 3], [3, 4], [1, 5], [3, 5]];
  return (
    <svg viewBox="0 0 420 420" aria-hidden="true">
      {bonds.map(([a, b], i) => (
        <line key={i} x1={atoms[a][0]} y1={atoms[a][1]} x2={atoms[b][0]} y2={atoms[b][1]} stroke="#121212" strokeWidth="14" />
      ))}
      {atoms.map(([x, y, r, c], i) => (
        <circle key={i} cx={x} cy={y} r={r} fill={c} stroke="#121212" strokeWidth="4" />
      ))}
    </svg>
  );
}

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

      <section className="pst-hero">
        <h1 className="pst-giant">
          Build
          <br />
          your idea
          <br />
          into science.
        </h1>
        <Scene
          className="pst-stage"
          load={loadMolecule}
          fallback={<MoleculeStill />}
          label="A toy molecule whose atoms are the stages of a research project"
        />
        <div className="pst-hero__side">
          <p>{PROMISE}</p>
          <a className="pst-btn" href={SIGN_UP}>
            Start a project
          </a>
          <span className="pst-tip">Drag the molecule. Click it.</span>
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

      <footer className="pst-foot">
        <span>Research Coach. Not affiliated with AzSEF or ISEF.</span>
        <span>
          <a href="https://www.researchcoach.app/privacy">Privacy</a> · <a href="https://www.researchcoach.app/terms">Terms</a>
        </span>
      </footer>
    </div>
  );
}
