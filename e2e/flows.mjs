// Writes data: creates one account and one project per run. Run against
// local or preview deployments, not production.
import { BASE, apiGet, apiLogin, check as step, finish, launch } from "./lib.mjs";
const browser = await launch();
const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
const page = await ctx.newPage();
const errors = [];
page.on("pageerror", (e) => errors.push(e.message));
page.on("response", (r) => { if (r.url().includes("/api/") && r.status() >= 500) errors.push(`HTTP ${r.status()} ${r.url()}`); });
const email = `flow.${Date.now()}@Example.edu`;

// 1. Deep link while signed out returns there after sign-up
await page.goto(`${BASE}/projects/new`);
await page.waitForURL(/sign-in/, { timeout: 5000 }).catch(() => {});
step("signed-out deep link goes to sign-in with next", page.url().includes("/sign-in?next=%2Fprojects%2Fnew"), page.url());
await page.getByRole("tab", { name: "Create an account" }).click();
await page.getByLabel("Your name").fill("Flow Tester");
await page.getByLabel("Email").fill(email);
await page.getByLabel("Password").fill("flowpass123");
await page.getByLabel("Birth month").selectOption("3");
await page.getByLabel("Birth year").fill("2008");
await page.getByLabel("Birth year").press("Enter");
await page.waitForURL(/\/projects\/new/, { timeout: 10000 }).catch(() => {});
step("sign-up via Enter lands on the deep-linked page", page.url().endsWith("/projects/new"), page.url());
// The title is set by an effect just after navigation; wait for it, then read it once.
const titleAfter = async (expected) => {
  await page.waitForFunction((t) => document.title === t, expected, { timeout: 5000 }).catch(() => {});
  return page.title();
};
let title = await titleAfter("New project · Research Coach");
step("tab title follows the page after sign-up", title === "New project · Research Coach", title);

// 2. Create a project and run the interview
await page.getByLabel("Project title or rough topic").fill("Salt and plant growth");
await page.getByLabel(/research question/i).fill("Does salt concentration in water affect how tall bean plants grow over three weeks?");
await page.getByRole("button", { name: "Start the interview" }).click();
await page.waitForURL(/\/projects\/\d+/, { timeout: 10000 });
const projectUrl = page.url();
step("project created", /\/projects\/\d+/.test(projectUrl), projectUrl);
const pid = projectUrl.match(/projects\/(\d+)/)[1];
await page.goto(`${BASE}/projects/${pid}/interview`);
await page.waitForLoadState("networkidle");
const boxes = page.locator("textarea");
const n = await boxes.count();
for (let i = 0; i < n; i++) await boxes.nth(i).fill("I will measure plant height in centimetres every two days, with five plants per salt level (0, 1, 2, 4 g/L), and a no-salt control group kept in the same light.");
await page.getByRole("button", { name: "Submit answers" }).click();
await page.waitForLoadState("networkidle");
step("interview answers submitted", n > 0 && errors.length === 0, `${n} answers`);
const evalBtn = page.getByRole("button", { name: /Evaluate/ }).first();
await evalBtn.click();
await page.waitForLoadState("networkidle");
await page.goto(`${BASE}/projects/${pid}/analysis`);
await page.waitForLoadState("networkidle");
const hasScore = /\b\d{1,3}\b/.test(await page.locator("main, .main, #root").first().innerText());
step("evaluation renders on analysis page", hasScore && errors.length === 0);

// Going back to change an interview answer, on a phone.
{
  await page.goto(`${BASE}/projects/${pid}/interview`);
  await page.getByRole("button", { name: /Change an answer/ }).click();
  const answer = page.locator("#your-answers .answer").first();
  const before = await answer.locator(".answer__text").innerText();
  await answer.getByRole("button", { name: /^Edit your answer/ }).click();
  await answer.locator("textarea").fill("Five bean plants per salt level (0, 1, 2 and 4 g/L), heights measured in cm every two days for three weeks.");
  await answer.getByRole("button", { name: "Save answer" }).click();
  await answer.getByText("Answer saved.").waitFor({ timeout: 8000 }).catch(() => {});
  step("an answer can be edited after the interview", (await answer.locator(".answer__text").innerText()).startsWith("Five bean plants"));
  step("the earlier answer is kept", (await answer.locator(".answer__versions summary").innerText()).includes("Earlier versions (1)"));
  const stale = page.locator(".callout", { hasText: "Out of date" });
  step("the evaluation is marked out of date, not silently redone", (await stale.count()) === 1 && (await stale.innerText()).includes("Changed your answer"));
  await stale.getByRole("button", { name: "Update evaluation" }).click();
  await stale.waitFor({ state: "detached", timeout: 8000 }).catch(() => {});
  step("one button brings it up to date", (await page.locator(".callout", { hasText: "Out of date" }).count()) === 0);
  await answer.locator(".answer__versions summary").click();
  await answer.getByRole("button", { name: "Restore this version" }).first().click();
  await answer.getByText("Earlier version restored.").waitFor({ timeout: 8000 }).catch(() => {});
  step("an earlier version can be restored", (await answer.locator(".answer__text").innerText()) === before && errors.length === 0);
}

// Client-side navigation (no reload) updates the tab title too.
// On a phone the navigation sits behind the Menu button, as a user finds it.
const menu = page.getByRole("button", { name: "Menu" });
if (await menu.isVisible()) {
  await menu.click();
  step("the phone menu opens", await page.locator("#app-nav.is-open").isVisible());
}
await page.locator("#app-nav").getByRole("link", { name: "Research Assistant" }).first().click();
await page.waitForURL(/assistant/, { timeout: 10000 }).catch(() => {});
step("the phone menu closes after following a link", !(await page.locator("#app-nav.is-open").count()));
title = await titleAfter("Research Assistant · Research Coach");
step("tab title is right after clicking through to the assistant", title === "Research Assistant · Research Coach", title);

// 3. Survives reload
await page.reload();
await page.waitForLoadState("networkidle");
step("still signed in after reload", page.url().includes(`/projects/${pid}`), page.url());

// 3b. Weekly objectives on This Week
await page.goto(`${BASE}/projects/${pid}`);
const objective = page.locator(".objectives__add input");
await objective.waitFor({ timeout: 10000 }).catch(() => {});
await objective.fill("Label the pots");
await objective.press("Enter");
await page.getByText("Label the pots").waitFor({ timeout: 5000 }).catch(() => {});
await page.locator(".objectives__list input[type=checkbox]").first().click();
await page.getByText("1 of 1 done").waitFor({ timeout: 5000 }).catch(() => {});
step("a weekly objective can be added and ticked", (await page.getByText("1 of 1 done").count()) > 0);
await page.reload();
await page.getByText("1 of 1 done").waitFor({ timeout: 10000 }).catch(() => {});
step("the ticked objective is still there after reload", (await page.getByText("1 of 1 done").count()) > 0);

// 3c. Notebook bookmarks
await page.goto(`${BASE}/projects/${pid}/notebook`);
await page.getByRole("button", { name: "Bookmarks" }).click();
await page.getByRole("button", { name: "Add bookmark" }).click();
await page.getByLabel("Link").fill("example.org/paper");
await page.getByLabel("Title").fill("Germination study");
await page.getByLabel("Tags").fill("background, methods");
await page.getByRole("button", { name: "Save bookmark" }).click();
await page.getByRole("link", { name: "Germination study", exact: true }).waitFor({ timeout: 5000 }).catch(() => {});
step("a bookmark saves with its tags", (await page.getByRole("button", { name: /^methods/ }).count()) > 0);
await page.getByPlaceholder("Search titles, notes, links and tags").fill("germination");
step("bookmark search finds it", (await page.getByRole("link", { name: "Germination study", exact: true }).count()) === 1);

// 3d. Graph from pasted data, added to the poster
await page.goto(`${BASE}/projects/${pid}/graphs`);
await page.getByLabel("Or paste your data").fill("Mesh size,Fibres caught\n50,120\n50,131\n100,88\n100,93\n");
await page.getByRole("button", { name: "Use pasted data" }).click();
await page.getByLabel("Title").fill("Fibres by mesh size");
await page.getByRole("button", { name: "Save graph" }).click();
await page.getByRole("heading", { name: "Fibres by mesh size" }).waitFor({ timeout: 5000 }).catch(() => {});
step("a graph saves from pasted data", (await page.locator(".chart__bar").count()) === 2);
await page.getByRole("button", { name: "Add to poster" }).click();
await page.getByText("On the poster").waitFor({ timeout: 5000 }).catch(() => {});
await page.goto(`${BASE}/projects/${pid}/poster`);
await page.getByText("Suggested figures").waitFor({ timeout: 8000 }).catch(() => {});
step("the graph shows on the poster", (await page.locator(".card .chart__bar").count()) === 2);

// 3e. Poster board: move a section, and it stays moved
await page.getByRole("button", { name: "Move Hypothesis up" }).click();
await page.getByText("Board saved").waitFor({ timeout: 5000 }).catch(() => {});
await page.reload();
await page.locator(".board__panel--left .board__item-name").first().waitFor({ timeout: 8000 }).catch(() => {});
const left = await page.locator(".board__panel--left .board__item-name").allInnerTexts();
step("a moved poster section stays moved after reload", left.indexOf("Hypothesis") >= 0 && left.indexOf("Hypothesis") < left.indexOf("Background"));
step("the graph is on the poster board", (await page.locator(".board__item--graph").count()) === 1);
step("the graph's card shows a picture of the graph", (await page.locator(".board__item--graph svg.chart-thumb rect").count()) === 2);
const hypothesisCard = page.locator(".board__item", { has: page.locator(".board__item-name", { hasText: /^Hypothesis$/ }) });
step("an empty section looks lighter on the board", /board__item--empty/.test((await hypothesisCard.getAttribute("class")) ?? ""));
await page.locator(".card", { has: page.getByRole("heading", { name: "Hypothesis", exact: true }) }).locator("textarea").first()
  .fill("If the mesh is finer, it will catch more fibres.\n\nI expect the 50 µm mesh to catch the most.");
await page.waitForTimeout(300);
const drafted = await hypothesisCard.locator(".board__item-text").innerText().catch(() => "");
step("a drafted section shows its full text on the board",
  drafted.includes("If the mesh is finer") && drafted.includes("I expect the 50 µm mesh to catch the most.") &&
  !/board__item--empty/.test((await hypothesisCard.getAttribute("class")) ?? ""), drafted.slice(0, 80));

// 3f. Ask the assistant about the graph: the offline answer is worked out from its numbers
await page.goto(`${BASE}/projects/${pid}/graphs`);
await page.getByRole("link", { name: "Ask about this graph" }).click();
await page.locator(".assistant__pinned").waitFor({ timeout: 8000 }).catch(() => {});
step("the graph is attached to the question", (await page.locator(".assistant__pinned").innerText().catch(() => "")).includes("Fibres by mesh size"));
{
  await page.waitForTimeout(900);
  const dock = await page.locator(".assistant__dock").boundingBox();
  const hidden = [];
  for (const b of await page.locator(".assistant__starters button").all()) {
    const r = await b.boundingBox();
    if (r && dock && r.y + r.height > dock.y + 1 && r.y < dock.y + dock.height - 1) hidden.push(await b.innerText());
  }
  step("phone: suggestions with a graph attached aren't covered", hidden.length === 0, hidden.join(" | "));
}
const repliesBefore = await page.locator(".assistant__body").count();
await page.getByRole("button", { name: "What does this graph show?" }).click();
await page.waitForFunction((n) => document.querySelectorAll(".assistant__body").length >= n + 2, repliesBefore, { timeout: 15000 }).catch(() => {});
const answer = await page.locator(".assistant__body").last().innerText().catch(() => "");
step("the answer uses the graph's numbers", answer.includes("highest at Mesh size = 50 (mean 126)"), answer.slice(0, 120));
step("the answer warns about small samples", answer.includes("Small samples") && !answer.includes("good sign"), answer.slice(0, 200));

// Suggestion buttons must never sit under the sticky message box ("Asking about …" + composer).
const coveredButtons = async (p) => {
  await p.waitForTimeout(900); // let the smooth scroll settle
  return p.evaluate(() => {
    const dock = document.querySelector(".assistant__dock")?.getBoundingClientRect();
    if (!dock) return ["(no message box)"];
    return [...document.querySelectorAll(".assistant__starters button, .assistant__followups button")]
      .filter((b) => { const r = b.getBoundingClientRect(); return r.height > 0 && r.bottom > dock.top + 1 && r.top < dock.bottom - 1; })
      .map((b) => b.textContent.trim());
  });
};
let covered = await coveredButtons(page);
step("phone: suggestions after a reply aren't covered by the message box", covered.length === 0, covered.join(" | "));

// A general question with the graph still attached gets the normal answer, not the graph summary.
const before3g = await page.locator(".assistant__body").count();
await page.getByPlaceholder("Ask about your project…").fill("How many plants do I need for a fair experiment?");
await page.getByRole("button", { name: "Send", exact: true }).click();
await page.waitForFunction((n) => document.querySelectorAll(".assistant__body").length >= n + 2, before3g, { timeout: 15000 }).catch(() => {});
const general = await page.locator(".assistant__body").last().innerText().catch(() => "");
step("a general question with a graph attached gets the normal answer", general.includes("Rule of thumb") && !general.includes("Fibres by mesh size"), general.slice(0, 120));

// Same checks at laptop size, starting from a fresh attach (the box is tallest then).
const desk = await browser.newContext({ viewport: { width: 1280, height: 800 }, storageState: await ctx.storageState() });
const dp = await desk.newPage();
dp.on("pageerror", (e) => errors.push(e.message));
await dp.goto(`${BASE}/projects/${pid}/graphs`);
await dp.getByRole("link", { name: "Ask about this graph" }).click();
await dp.locator(".assistant__pinned").waitFor({ timeout: 8000 }).catch(() => {});
covered = await coveredButtons(dp);
step("laptop: suggestions with a graph attached aren't covered", covered.length === 0, covered.join(" | "));
const dBefore = await dp.locator(".assistant__body").count();
await dp.locator(".assistant__starters").getByRole("button", { name: "What does this graph show?" }).click();
await dp.waitForFunction((n) => document.querySelectorAll(".assistant__body").length >= n + 2, dBefore, { timeout: 15000 }).catch(() => {});
covered = await coveredButtons(dp);
step("laptop: suggestions after a reply aren't covered", covered.length === 0, covered.join(" | "));

// Poster board on a laptop: arrows appear on hover or keyboard focus, with a drag handle.
await dp.goto(`${BASE}/projects/${pid}/poster`);
const card = dp.locator(".board__panel--left .board__item").nth(1);
await card.waitFor({ timeout: 8000 }).catch(() => {});
const arrows = () => card.locator(".board__moves").evaluate((e) => getComputedStyle(e).opacity);
step("laptop: board cards have a drag handle", await card.locator(".board__handle").isVisible());
await dp.mouse.move(5, 5);
await dp.waitForTimeout(250);
step("laptop: move arrows are hidden until needed", (await arrows()) === "0");
await card.hover();
await dp.waitForTimeout(250);
step("laptop: move arrows appear on hover", (await arrows()) === "1");
await dp.mouse.move(5, 5);
await card.getByRole("button", { name: /^Move .* down$/ }).focus();
await dp.waitForTimeout(250);
step("laptop: move arrows appear on keyboard focus", (await arrows()) === "1");

// On a touch screen the arrows stay visible and there's no drag handle (touch can't drag).
const touch = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, storageState: await ctx.storageState() });
const tp = await touch.newPage();
tp.on("pageerror", (e) => errors.push(e.message));
await tp.goto(`${BASE}/projects/${pid}/poster`);
const tcard = tp.locator(".board__panel--left .board__item").first();
await tcard.waitFor({ timeout: 8000 }).catch(() => {});
step("phone: move arrows are always visible, no drag handle",
  (await tcard.locator(".board__moves").evaluate((e) => getComputedStyle(e).opacity)) === "1" && !(await tcard.locator(".board__handle").isVisible()));
await tcard.getByRole("button", { name: /^Move .* down$/ }).tap();
await tp.getByText("Board saved").waitFor({ timeout: 5000 }).catch(() => {});
step("phone: tapping an arrow moves the section", (await tp.getByText("Board saved").count()) === 1);
await touch.close();

// Moving the project from the personal workspace into a club joined later.
{
  const api = (path, token, body) =>
    fetch(`${BASE}/api${path}`, {
      method: "POST",
      headers: { "content-type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      body: JSON.stringify(body),
    }).then((r) => r.json());
  const ownerEmail = `club.owner.${Date.now()}@example.edu`;
  const owner = await api("/auth/register", null, { name: "Clara Owner", email: ownerEmail, password: "clubpass123", birth_month: 1, birth_year: 1990 });
  const clubName = `Flow Club ${Date.now() % 10000}`;
  const club = await api("/workspaces", owner.access_token, { name: clubName });
  const studentToken = await apiLogin(email, "flowpass123");
  await api("/workspaces/join", studentToken, { join_code: club.join_code });
  const graphsBefore = ((await apiGet(`/projects/${pid}/graphs`, studentToken)) ?? []).length;

  const mp = await browser.newPage({ viewport: { width: 1280, height: 900 }, storageState: await ctx.storageState() });
  mp.on("pageerror", (e) => errors.push(e.message));
  await mp.goto(`${BASE}/projects/${pid}`);
  const card = mp.locator(".card", { has: mp.getByRole("heading", { name: "Move to a club" }) });
  await card.waitFor({ timeout: 8000 }).catch(() => {});
  step("the owner is offered a move into the club", (await card.count()) === 1 && (await card.innerText()).includes(clubName));
  await card.getByRole("button", { name: "Move to a club…" }).click();
  const warning = await card.innerText();
  step("before moving, it names who will be able to see it", warning.includes("Who will be able to see it") && warning.includes("Clara Owner (owner)"), warning.slice(0, 160));
  step("nothing moves until the student confirms", (await apiGet(`/projects/${pid}`, studentToken)).workspace_id !== club.id);
  await card.getByRole("button", { name: `Move to ${clubName}` }).click();
  await mp.getByText(`Moved to ${clubName}`).waitFor({ timeout: 8000 }).catch(() => {});
  const after = await apiGet(`/projects/${pid}`, studentToken);
  step("confirming moves the project into the club", after?.workspace_id === club.id && (await mp.getByText(`Moved to ${clubName}`).count()) === 1);
  step("its graphs came with it", ((await apiGet(`/projects/${pid}/graphs`, studentToken)) ?? []).length === graphsBefore && graphsBefore > 0);
  step("the club owner can now open it", (await apiGet(`/projects/${pid}`, owner.access_token))?.id === Number(pid));
  await mp.close();
}
await desk.close();

// 4. Expired session mid-use redirects to sign-in and back
await page.evaluate(() => localStorage.setItem("research-coach-token", "forged.token"));
await page.goto(`${BASE}/projects/${pid}/rubric`);
await page.waitForURL(/sign-in/, { timeout: 10000 }).catch(() => {});
step("invalid token -> sign-in with next", page.url().includes(`next=%2Fprojects%2F${pid}%2Frubric`), page.url());
await page.getByLabel("Email").fill(email.toLowerCase());
await page.getByLabel("Password").fill("flowpass123");
await page.getByRole("button", { name: "Sign in" }).last().click();
await page.waitForURL(new RegExp(`/projects/${pid}/rubric`), { timeout: 10000 }).catch(() => {});
step("sign back in (lowercased email) returns to the page", page.url().endsWith(`/projects/${pid}/rubric`), page.url());

// 5. Wrong password shows a readable error
const ctx2 = await browser.newContext();
const p2 = await ctx2.newPage();
await p2.goto(`${BASE}/sign-in`);
await p2.getByLabel("Email").fill("ava@example.edu");
await p2.getByLabel("Password").fill("nope-nope");
await p2.getByLabel("Password").press("Enter");
const alert = await p2.getByRole("alert").innerText({ timeout: 5000 }).catch(() => "");
step("wrong password shows an alert", /incorrect/i.test(alert), JSON.stringify(alert));

// 6. API down while holding a valid session: no silent sign-out
await page.route(/localhost:5173\/api\//, (route) => route.abort("connectionrefused"));
await page.reload();
await page.getByRole("button", { name: "Try again" }).waitFor({ timeout: 15000 }).catch(() => {});
const downText = await page.locator("#root").innerText();
step("server unreachable shows retry screen", /Can't reach Research Coach/.test(downText), JSON.stringify(downText.slice(0, 80)));
const tokenKept = await page.evaluate(() => !!localStorage.getItem("research-coach-token"));
step("token kept during outage", tokenKept);
await page.unroute(/localhost:5173\/api\//);
await page.getByRole("button", { name: "Try again" }).click();
await page.waitForLoadState("networkidle");
step("recovers after outage", page.url().endsWith(`/projects/${pid}/rubric`) && !(await page.locator(".app-state[role=alert]").count()), page.url());

step("no page errors / 5xx during flows", errors.length === 0, errors.join(" | "));
await browser.close();
finish();
