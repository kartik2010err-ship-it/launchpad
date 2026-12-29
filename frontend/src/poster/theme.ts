// Light or dark follows the device setting. The 3D scene needs to know which,
// because its materials are lit differently on each ground.
import { useEffect, useState } from "react";
import { onMediaChange } from "./motion";

export type Theme = "light" | "dark";

const DARK = "(prefers-color-scheme: dark)";

export function currentTheme(): Theme {
  return window.matchMedia(DARK).matches ? "dark" : "light";
}

export function useTheme(): Theme {
  const [theme, setTheme] = useState<Theme>(currentTheme);
  useEffect(() => onMediaChange(window.matchMedia(DARK), () => setTheme(currentTheme())), []);
  return theme;
}
