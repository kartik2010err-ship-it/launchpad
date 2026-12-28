import { CLUBS, HONESTY, JOURNEY, PROMISE, TAGLINE } from "./content";
import { SIGN_IN, SIGN_UP, Scene, useReveal } from "./shared";
import "./specimen.css";

const loadCrystal = () => import("./scenes/crystal");

/** A still life of the crystal for reduced motion and no-WebGL devices. */
function CrystalStill() {
  return (
    <svg viewBox="0 0 320 360" aria-hidden="true">
      <defs>
        <linearGradient id="spc-g" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#e8ecff" />
          <stop offset="1" stopColor="#2340ff" stopOpacity="0.55" />
        </linearGradient>
      </defs>
      <ellipse cx="160" cy="330" rx="110" ry="14" fill="#0a103c" opacity="0.12" />
      {[
        [160, 40, 300, 34],
        [118, 90, 310, 26],
        [204, 100, 310, 24],
        [90, 140, 318, 20],
        [232, 150, 318, 19],
      ].map(([x, top, bottom, w], i) => (
        <path
          key={i}
          d={`M${x} ${top} L${x + w} ${top + w * 1.4} L${x + w} ${bottom} L${x - w} ${bottom} L${x - w} ${top + w * 1.4} Z`}
          fill="url(#spc-g)"
          stroke="#2340ff"
          strokeOpacity="0.5"
        />
      ))}
    </svg>
  );
}

export default function Specimen() {
  useReveal("spc");
  return (
    <div className="spc">
      <header className="spc-top">
        <span className="spc-wordmark">Research Coach</span>
        <nav>
          <a href="#spc-collection">The method</a>
          <a href="#spc-clubs">For clubs</a>
          <a href={SIGN_IN}>Sign in</a>
        </nav>
      </header>

      <section className="spc-hero">
        <div className="spc-hero__text">
          <h1>{TAGLINE.replace("science-fair", "science\u2011fair")}</h1>
          <p className="spc-lede">{PROMISE}</p>
          <div className="spc-actions">
            <a className="spc-btn" href={SIGN_UP}>
              Start a project
            </a>
            <a className="spc-link" href="#spc-collection">
              See how it works
            </a>
          </div>
        </div>
        <figure className="spc-plate">
          <Scene
            className="spc-object"
            load={loadCrystal}
            fallback={<CrystalStill />}
            label="A cluster of glass crystals, one for each stage of a research project"
          />
          <figcaption className="spc-label">
            <dl>
              <dt>Specimen</dt>
              <dd>Your research question</dd>
              <dt>Facets</dt>
              <dd>Seven, from question to poster</dd>
              <dt>Condition</dt>
              <dd>Honestly assessed</dd>
            </dl>
          </figcaption>
        </figure>
      </section>

      <section className="spc-collection" id="spc-collection">
        <h2 data-reveal>Every project is examined the same careful way.</h2>
        <ol className="spc-catalogue">
          {JOURNEY.map((step) => (
            <li key={step.key} data-reveal>
              <h3>{step.title}</h3>
              <p>{step.body}</p>
            </li>
          ))}
        </ol>
      </section>

      <section className="spc-honest">
        <h2 data-reveal>It tells you the truth about your project.</h2>
        <div className="spc-honest__grid">
          {HONESTY.map((item) => (
            <article key={item.title} data-reveal>
              <h3>{item.title}</h3>
              <p>{item.body}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="spc-clubs" id="spc-clubs">
        <div data-reveal>
          <h2>For clubs, classes and mentors.</h2>
          <p className="spc-lede">One workspace shows every project, who needs help, and what each mentor is carrying.</p>
        </div>
        <ul data-reveal>
          {CLUBS.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
      </section>

      <section className="spc-cta">
        <h2 data-reveal>Bring the rough idea. Leave with research you can defend.</h2>
        <a className="spc-btn spc-btn--light" href={SIGN_UP}>
          Create a free account
        </a>
      </section>

      <footer className="spc-foot">
        <span>Research Coach. Not affiliated with AzSEF or ISEF.</span>
        <span>
          <a href="https://www.researchcoach.app/privacy">Privacy</a> · <a href="https://www.researchcoach.app/terms">Terms</a>
        </span>
      </footer>
    </div>
  );
}
