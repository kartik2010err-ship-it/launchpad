// One tab title per page. RouteTitle (below) sets it on every navigation, so
// a title can never be left over from the previous page. Pages whose title
// depends on their own state (sign-in vs create-account) still set it
// themselves; their effect runs after this one.

import { useEffect } from "react";
import { matchPath, useLocation } from "react-router-dom";

export const SITE = "Research Coach";
export const HOME_TITLE = "Research Coach — turn a science-fair idea into research you can defend";

// More specific paths first: the first match wins.
const TITLES: [pattern: string, title: string][] = [
  ["/sign-in", "Sign in"],
  ["/forgot-password", "Reset your password"],
  ["/reset-password", "Choose a new password"],
  ["/privacy", "Privacy policy"],
  ["/terms", "Terms of use"],
  ["/home", "Home"],
  ["/account", "Account"],
  ["/projects", "My projects"],
  ["/projects/new", "New project"],
  ["/workspaces/new", "New workspace"],
  ["/workspaces/join", "Join a workspace"],
  ["/workspaces/:workspaceId", "Workspace dashboard"],
  ["/workspaces/:workspaceId/projects", "Workspace projects"],
  ["/workspaces/:workspaceId/projects/:projectId", "Project review"],
  ["/workspaces/:workspaceId/teams", "Teams"],
  ["/workspaces/:workspaceId/teams/:teamId", "Team"],
  ["/workspaces/:workspaceId/members", "Members"],
  ["/workspaces/:workspaceId/activity", "Activity"],
  ["/workspaces/:workspaceId/settings", "Workspace settings"],
  ["/library", "Research Library"],
  ["/library/:guideId", "Research guide"],
  ["/winning-projects", "Winning Projects"],
  ["/winning-projects/:winnerId", "Winning project"],
  ["/outreach", "Research Outreach"],
  ["/assistant", "AI Research Assistant"],
  ["/isef", "ISEF Project Explorer"],
  ["/isef/import", "Import ISEF projects"],
  ["/isef/:historicalId", "ISEF project"],
  ["/projects/:projectId", "This week"],
  ["/projects/:projectId/interview", "Interview"],
  ["/projects/:projectId/analysis", "Analysis"],
  ["/projects/:projectId/rubric", "Rubric"],
  ["/projects/:projectId/novelty", "Novelty"],
  ["/projects/:projectId/refine", "Refine your question"],
  ["/projects/:projectId/plan", "Research plan"],
  ["/projects/:projectId/timeline", "Timeline"],
  ["/projects/:projectId/poster", "Poster Coach"],
  ["/projects/:projectId/judging", "Judge Practice"],
  ["/projects/:projectId/notebook", "Notebook"],
  ["/projects/:projectId/graphs", "Graphs"],
  ["/projects/:projectId/assistant", "AI Research Assistant"],
];

export function titleFor(pathname: string): string {
  if (pathname === "/") return HOME_TITLE;
  // matchPath with end: true matches the whole path, so "/projects/new" is
  // not mistaken for "/projects/:projectId".
  const exact = TITLES.find(([pattern]) => matchPath({ path: pattern, end: true }, pathname));
  return exact ? `${exact[1]} · ${SITE}` : SITE;
}

export function RouteTitle() {
  const { pathname } = useLocation();
  useEffect(() => {
    document.title = titleFor(pathname);
  }, [pathname]);
  return null;
}
