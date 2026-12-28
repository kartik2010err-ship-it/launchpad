// Preview harness for the three landing-page directions. Not part of the
// app: it has its own HTML entry and build (vite.previews.config.ts).

import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import Observatory from "./Observatory";
import Poster from "./Poster";
import Specimen from "./Specimen";
import "./switcher.css";

const DIRECTIONS = [
  { id: "specimen", name: "Specimen", View: Specimen },
  { id: "observatory", name: "Observatory", View: Observatory },
  { id: "poster", name: "Poster", View: Poster },
];

const current = () => DIRECTIONS.find((d) => `#${d.id}` === window.location.hash) ?? DIRECTIONS[0];

function Previews() {
  const [direction, setDirection] = useState(current);
  useEffect(() => {
    const onHash = () => {
      setDirection(current());
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);
  useEffect(() => {
    document.title = `${direction.name} · Research Coach design directions`;
  }, [direction]);
  const { View } = direction;
  return (
    <>
      <View key={direction.id} />
      <nav className="switcher" aria-label="Design directions">
        {DIRECTIONS.map((d) => (
          <a key={d.id} href={`#${d.id}`} aria-current={d.id === direction.id ? "page" : undefined}>
            {d.name}
          </a>
        ))}
      </nav>
    </>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <Previews />
  </StrictMode>,
);
