// The app's frame in the Poster style. Desktop keeps a sidebar, with its
// groups collapsible. Phones get the fix for the stacked 40-link sidebar: a
// top bar with a Menu button that opens a focus-trapped drawer, and a bottom
// tab bar for the four places students go most.

import { useEffect, useRef, useState, type ReactNode } from "react";
import { useTheme } from "../theme";
import { PROJECT } from "./sample";
import "./app.css";

export type Screen = "dashboard" | "progress" | "notebook";

// The real sidebar's links (components/AppRail.tsx), grouped. Only the three
// screens in this preview open; the rest are shown greyed for layout.
const GROUPS: { title: string; links: { label: string; screen?: Screen; isNew?: boolean }[]; open?: boolean }[] = [
  {
    title: "This project",
    open: true,
    links: [
      { label: "This week", screen: "dashboard" },
      { label: "Progress", screen: "progress", isNew: true },
      { label: "Notebook", screen: "notebook", isNew: true },
      { label: "Research Coach" },
      { label: "AI Research Assistant" },
      { label: "Timeline" },
      { label: "Poster Coach" },
      { label: "Judge Practice" },
    ],
  },
  {
    title: "Workspace",
    links: [{ label: "Workspace dashboard" }, { label: "Projects" }, { label: "Teams" }, { label: "Members" }, { label: "Activity" }, { label: "Settings" }],
  },
  {
    title: "Explore",
    links: [{ label: "Research Library" }, { label: "Winning Projects" }, { label: "ISEF Project Explorer" }, { label: "Research Outreach" }],
  },
];

function Brand() {
  return (
    <a className="ap-brand" href="#landing">
      <span className="ap-brand__mark" aria-hidden="true" />
      <span>Research Coach</span>
    </a>
  );
}

function SideContent({ screen, onNavigate }: { screen: Screen; onNavigate?: () => void }) {
  return (
    <>
      <div className="ap-project">
        {PROJECT.title}
        <small>{PROJECT.stage} stage · due {PROJECT.deadline}</small>
      </div>
      {GROUPS.map((group) => (
        <details key={group.title} className="ap-group" open={group.open}>
          <summary>{group.title}</summary>
          <nav className="ap-nav" aria-label={group.title}>
            {group.links.map((link) =>
              link.screen ? (
                <a key={link.label} href={`#${link.screen}`} aria-current={link.screen === screen ? "page" : undefined} onClick={onNavigate}>
                  {link.label}
                  {link.isNew && <span className="ap-new">New</span>}
                </a>
              ) : (
                <a key={link.label} aria-disabled="true" title="Not part of this preview">
                  {link.label}
                </a>
              ),
            )}
          </nav>
        </details>
      ))}
      <nav className="ap-nav ap-side__foot" aria-label="Account">
        <a aria-disabled="true" title="Not part of this preview">
          Account and privacy
        </a>
      </nav>
    </>
  );
}

const TAB_ICONS: Record<string, ReactNode> = {
  week: <path d="M4 6h16M4 12h16M4 18h10" />,
  progress: (
    <>
      <circle cx="7" cy="7" r="3" />
      <circle cx="17" cy="9" r="3" />
      <circle cx="10" cy="17" r="3" />
      <path d="M9.5 8.5l5 0M8.5 9.8l1 4.4M15.5 11.4l-3.6 3.8" />
    </>
  ),
  notebook: <path d="M6 3h11a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H6zM6 3v18M10 8h5M10 12h5" />,
  coach: <path d="M4 5h16v11H9l-5 4z" />,
};

function Tabs({ screen }: { screen: Screen }) {
  const tabs = [
    { label: "This week", screen: "dashboard" as Screen, icon: "week" },
    { label: "Progress", screen: "progress" as Screen, icon: "progress" },
    { label: "Notebook", screen: "notebook" as Screen, icon: "notebook" },
    { label: "Coach", icon: "coach" },
  ];
  return (
    <nav className="ap-tabs" aria-label="Main">
      {tabs.map((tab) => (
        <a
          key={tab.label}
          href={tab.screen ? `#${tab.screen}` : undefined}
          aria-current={tab.screen === screen ? "page" : undefined}
          aria-disabled={tab.screen ? undefined : "true"}
        >
          <span className="ap-tab__icon">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              {TAB_ICONS[tab.icon]}
            </svg>
          </span>
          {tab.label}
        </a>
      ))}
    </nav>
  );
}

export default function AppShell({ screen, children }: { screen: Screen; children: ReactNode }) {
  const theme = useTheme();
  const [drawer, setDrawer] = useState(false);
  const menuButton = useRef<HTMLButtonElement>(null);
  const drawerRef = useRef<HTMLElement>(null);

  // Drawer: focus moves in, Tab stays inside, Esc closes, focus returns.
  useEffect(() => {
    if (!drawer) return;
    const panel = drawerRef.current!;
    const focusables = () => [...panel.querySelectorAll<HTMLElement>("a[href], button, summary")].filter((el) => el.offsetParent !== null);
    focusables()[0]?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setDrawer(false);
      if (e.key !== "Tab") return;
      const items = focusables();
      const first = items[0];
      const last = items[items.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
      menuButton.current?.focus();
    };
  }, [drawer]);

  return (
    <div className={`ap${theme === "dark" ? " is-dark" : ""}${drawer ? " has-drawer" : ""}`}>
      <header className="ap-topbar">
        <Brand />
        <button ref={menuButton} type="button" className="ap-btn ap-btn--quiet ap-icon-btn" aria-expanded={drawer} aria-controls="ap-drawer" onClick={() => setDrawer(true)}>
          Menu
        </button>
      </header>
      <div className="ap-scrim" onClick={() => setDrawer(false)} aria-hidden="true" />
      <aside id="ap-drawer" ref={drawerRef} className="ap-side ap-drawer" role="dialog" aria-modal="true" aria-label="Menu" hidden={!drawer}>
        <div className="ap-drawer__head">
          <Brand />
          <button type="button" className="ap-btn ap-btn--quiet ap-icon-btn" onClick={() => setDrawer(false)}>
            Close
          </button>
        </div>
        <SideContent screen={screen} onNavigate={() => setDrawer(false)} />
      </aside>

      <div className="ap-shell">
        <aside className="ap-side ap-side--desktop">
          <Brand />
          <SideContent screen={screen} />
        </aside>
        <main className="ap-main" id="main">
          {children}
        </main>
      </div>
      <Tabs screen={screen} />
    </div>
  );
}
