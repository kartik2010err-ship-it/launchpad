// Preview harness for the Poster direction: the landing page and three
// in-app screens, with a light/dark toggle. Not part of the app: it has its
// own HTML entry and build (vite.previews.config.ts).

import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import Dashboard from "./app/Dashboard";
import Notebook from "./app/Notebook";
import ProgressView from "./app/ProgressView";
import Poster from "./Poster";
import "./switcher.css";

const SCREENS = [
  { id: "landing", name: "Landing", View: Poster },
  { id: "dashboard", name: "Dashboard", View: Dashboard },
  { id: "progress", name: "Progress", View: ProgressView },
  { id: "notebook", name: "Notebook", View: Notebook },
];
// #celebrate opens the progress screen and plays the celebration.
const current = () => {
  const hash = window.location.hash.slice(1);
  return SCREENS.find((s) => s.id === (hash === "celebrate" ? "progress" : hash)) ?? SCREENS[0];
};

type Mode = "auto" | "light" | "dark";
function readMode(): Mode {
  try {
    const saved = localStorage.getItem("rc-preview-theme");
    return saved === "light" || saved === "dark" ? saved : "auto";
  } catch {
    return "auto";
  }
}

function Previews() {
  const [screen, setScreen] = useState(current);
  const [mode, setMode] = useState<Mode>(readMode);
  useEffect(() => {
    const onHash = () => {
      const nextScreen = current();
      setScreen((was) => {
        if (was.id !== nextScreen.id) window.scrollTo(0, 0);
        return nextScreen;
      });
    };
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);
  useEffect(() => {
    document.title = `${screen.name} · Research Coach, Poster direction`;
  }, [screen]);
  useEffect(() => {
    if (mode === "auto") delete document.documentElement.dataset.theme;
    else document.documentElement.dataset.theme = mode;
    try {
      localStorage.setItem("rc-preview-theme", mode);
    } catch {
      /* private mode: the toggle still works for this visit */
    }
  }, [mode]);
  const { View } = screen;
  return (
    <>
      <View key={screen.id} />
      <div className={`switcher${screen.id === "landing" ? "" : " switcher--app"}`}>
        <nav aria-label="Preview screens">
          {SCREENS.map((s) => (
            <a key={s.id} href={`#${s.id}`} aria-current={s.id === screen.id ? "page" : undefined}>
              {s.name}
            </a>
          ))}
        </nav>
        <div role="group" aria-label="Colour mode">
          {(["auto", "light", "dark"] as Mode[]).map((m) => (
            <button key={m} type="button" aria-pressed={mode === m} onClick={() => setMode(m)}>
              {m === "auto" ? "Auto" : m === "light" ? "Light" : "Dark"}
            </button>
          ))}
        </div>
      </div>
    </>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <Previews />
  </StrictMode>,
);
