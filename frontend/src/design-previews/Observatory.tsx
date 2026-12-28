import { CLUBS, FEATURES, HONESTY, JOURNEY, PROMISE } from "./content";
import { SIGN_IN, SIGN_UP, Scene, useReveal } from "./shared";
import "./observatory.css";

const loadStars = () => import("./scenes/stars");

/** A still sky for reduced motion and no-WebGL devices. */
function SkyStill() {
  const dots = Array.from({ length: 140 }, (_, i) => ({
    x: (i * 73) % 1000,
    y: (i * 151) % 620,
    r: ((i * 37) % 10) / 10 + 0.4,
  }));
  const path = [[110, 190], [220, 130], [330, 210], [450, 150], [560, 260], [500, 380], [640, 460]];
  return (
    <svg viewBox="0 0 1000 620" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      {dots.map((d, i) => (
        <circle key={i} cx={d.x} cy={d.y} r={d.r} fill="#f4efe6" opacity={0.25 + d.r / 2} />
      ))}
      <polyline points={path.map((p) => p.join(",")).join(" ")} fill="none" stroke="#ff6b5b" strokeWidth="1.5" />
      {path.map(([x, y], i) => (
        <circle key={i} cx={x} cy={y} r="5" fill="#ff6b5b" />
      ))}
    </svg>
  );
}

export default function Observatory() {
  useReveal("obs");
  return (
    <div className="obs">
      <Scene
        className="obs-sky"
        load={loadStars}
        fallback={<SkyStill />}
        label="A night sky of known research, with your project drawn as a constellation"
      />

      <header className="obs-top">
        <span className="obs-wordmark">Research Coach</span>
        <a href={SIGN_IN}>Sign in</a>
      </header>

      <section className="obs-hero">
        <h1>
          Everything worth discovering starts as a dot nobody has connected yet.
        </h1>
        <p className="obs-lede">{PROMISE}</p>
        <div className="obs-actions">
          <a className="obs-btn" href={SIGN_UP}>
            Start your project
          </a>
          <span className="obs-hint">Scroll to draw your constellation</span>
        </div>
      </section>

      <section className="obs-chapters" aria-label="How a project comes together">
        {JOURNEY.map((step) => (
          <article key={step.key} className="obs-chapter" data-reveal>
            <h2>{step.title}</h2>
            <p>{step.body}</p>
          </article>
        ))}
      </section>

      <section className="obs-band">
        <div className="obs-band__inner">
          <h2 data-reveal>Honest about what it can see.</h2>
          <div className="obs-honest">
            {HONESTY.map((item) => (
              <article key={item.title} data-reveal>
                <h3>{item.title}</h3>
                <p>{item.body}</p>
              </article>
            ))}
          </div>
          <div className="obs-split">
            <div data-reveal>
              <h3>What you get</h3>
              <ul>
                {FEATURES.map((f) => (
                  <li key={f}>{f}</li>
                ))}
              </ul>
            </div>
            <div data-reveal>
              <h3>For clubs and mentors</h3>
              <ul>
                {CLUBS.map((f) => (
                  <li key={f}>{f}</li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      </section>

      <section className="obs-final">
        <h2 data-reveal>Your project is out there. Go find it.</h2>
        <a className="obs-btn" href={SIGN_UP}>
          Create a free account
        </a>
      </section>

      <footer className="obs-foot">
        <span>Research Coach. Not affiliated with AzSEF or ISEF.</span>
        <span>
          <a href="https://www.researchcoach.app/privacy">Privacy</a> · <a href="https://www.researchcoach.app/terms">Terms</a>
        </span>
      </footer>
    </div>
  );
}
