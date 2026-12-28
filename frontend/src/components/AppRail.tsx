import { NavLink, useLocation, useNavigate } from "react-router-dom";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { useAuth } from "../state/auth";
import { isOversight, useWorkspace } from "../state/workspace";
import WorkspaceSwitcher from "./WorkspaceSwitcher";

/**
 * The one navigation rail, used by every authenticated shell.
 *
 * Context sensitivity is the whole job here. Workspace links resolve against
 * the currently selected workspace, and the Prepare group resolves against the
 * project you are currently inside — when there is no project open those links
 * would go nowhere, so they render as disabled hints rather than dead ends.
 *
 * The rail is a convenience, not a security boundary: every link it hides is
 * also refused by the backend.
 *
 * On a phone the same rail is a drawer behind a Menu button in a top bar,
 * so the page starts with its own content rather than forty links. While
 * the drawer is open, focus stays inside it; Escape or the Close button
 * shuts it and puts focus back on Menu.
 */

const FOCUSABLE = 'a[href], button:not([disabled]), select, input, [tabindex]:not([tabindex="-1"])';

interface Props {
  /** Set when the shell is rendered inside a project, so Prepare can resolve. */
  projectId?: number;
  /** Sub-line under the wordmark. */
  subtitle?: string;
  /** Extra group rendered first, e.g. the per-project section list. */
  children?: ReactNode;
}

function Group({ heading, children }: { heading: string; children: ReactNode }) {
  return (
    <div className="rail__group">
      <div className="rail__heading">{heading}</div>
      {children}
    </div>
  );
}

function Link({ to, label, end }: { to: string; label: string; end?: boolean }) {
  return (
    <NavLink
      to={to}
      end={end}
      className={({ isActive }) => `rail__link${isActive ? " is-active" : ""}`}
    >
      {label}
    </NavLink>
  );
}

/** A Prepare link with no project to point at. Explains itself on hover. */
function Unavailable({ label }: { label: string }) {
  return (
    <span className="rail__link is-disabled" title="Open a project to use this">
      {label}
    </span>
  );
}

export default function AppRail({ projectId, subtitle, children }: Props) {
  const { user, signOut } = useAuth();
  const { current } = useWorkspace();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const oversight = isOversight(current?.my_role);
  const ws = current?.id;
  const context = subtitle ?? (oversight ? "Workspace overview" : "Your research");

  const [open, setOpen] = useState(false);
  const menuRef = useRef<HTMLButtonElement>(null);
  const navRef = useRef<HTMLElement>(null);
  const close = () => {
    setOpen(false);
    menuRef.current?.focus();
  };

  // A link was followed: the drawer has done its job.
  useEffect(() => setOpen(false), [pathname]);

  useEffect(() => {
    if (!open) return;
    const nav = navRef.current;
    const items = () => Array.from(nav?.querySelectorAll<HTMLElement>(FOCUSABLE) ?? []);
    items()[0]?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        close();
      } else if (e.key === "Tab") {
        const list = items();
        if (!list.length) return;
        const first = list[0];
        const last = list[list.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };
    // Grown to desktop width with the drawer open: it is just the sidebar now.
    const wide = window.matchMedia("(min-width: 900px)");
    const onWide = () => wide.matches && setOpen(false);
    document.addEventListener("keydown", onKey);
    wide.addListener(onWide);
    document.body.classList.add("has-drawer");
    return () => {
      document.removeEventListener("keydown", onKey);
      wide.removeListener(onWide);
      document.body.classList.remove("has-drawer");
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  return (
    <>
    <header className="topbar">
      <button
        ref={menuRef}
        type="button"
        className="btn btn--quiet topbar__menu"
        aria-expanded={open}
        aria-controls="app-nav"
        onClick={() => setOpen(true)}
      >
        <svg viewBox="0 0 20 20" aria-hidden="true" focusable="false">
          <path d="M3 5h14M3 10h14M3 15h14" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" />
        </svg>
        Menu
      </button>
      <NavLink to="/home" className="brand plain-link">
        <span className="brand__mark" aria-hidden="true" />
        <span className="brand__text">
          Research Coach
          <span className="brand__sub">{context}</span>
        </span>
      </NavLink>
    </header>
    {open && <div className="scrim" onClick={close} aria-hidden="true" />}
    <nav id="app-nav" ref={navRef} className={`rail${open ? " is-open" : ""}`} aria-label="Main">
      <div className="rail__top">
        <NavLink to="/home" className="brand plain-link">
          <span className="brand__mark" aria-hidden="true" />
          <span className="brand__text">
            Research Coach
            <span className="brand__sub">{context}</span>
          </span>
        </NavLink>
        {open && (
          <button type="button" className="btn btn--quiet btn--small rail__close" onClick={close}>
            Close
          </button>
        )}
      </div>

      <WorkspaceSwitcher />

      {children}

      <Group heading="Your work">
        <Link to="/home" label="Home" end />
        <Link to="/projects" label="My projects" end />
        {projectId ? (
          <Link to={`/projects/${projectId}/analysis`} label="Research Coach" />
        ) : (
          <Unavailable label="Research Coach" />
        )}
        <Link
          to={projectId ? `/projects/${projectId}/assistant` : "/assistant"}
          label="AI Research Assistant"
        />
      </Group>

      {ws && !current?.is_personal && (
        <Group heading="Workspace">
          <Link to={`/workspaces/${ws}`} label="Workspace dashboard" end />
          <Link to={`/workspaces/${ws}/projects`} label="Projects" />
          <Link to={`/workspaces/${ws}/teams`} label="Teams" />
          <Link to={`/workspaces/${ws}/members`} label="Members" />
          <Link to={`/workspaces/${ws}/activity`} label="Activity" />
          {current?.my_role === "owner" && (
            <Link to={`/workspaces/${ws}/settings`} label="Settings" />
          )}
        </Group>
      )}

      <Group heading="Learn">
        <Link to="/library" label="Research Library" />
        <Link to="/winning-projects" label="Winning Projects" />
        <Link to="/isef" label="ISEF Project Explorer" />
      </Group>

      {!children && (
      <Group heading="Prepare">
        {projectId ? (
          <>
            <Link to={`/projects/${projectId}/timeline`} label="Timeline" />
            <Link to={`/projects/${projectId}/poster`} label="Poster Coach" />
            <Link to={`/projects/${projectId}/judging`} label="Judge Practice" />
          </>
        ) : (
          <>
            <Unavailable label="Timeline" />
            <Unavailable label="Poster Coach" />
            <Unavailable label="Judge Practice" />
          </>
        )}
      </Group>
      )}

      <Group heading="Connect">
        <Link to="/outreach" label="Research Outreach" />
      </Group>

      <div className="rail__foot">
        <div>{user?.name}</div>
        <NavLink to="/account" className="rail__link rail__link--foot">
          Account and privacy
        </NavLink>
        <button
          className="btn btn--quiet btn--small mt-2"
          onClick={() => {
            signOut();
            navigate("/");
          }}
        >
          Sign out
        </button>
      </div>
    </nav>
    </>
  );
}
