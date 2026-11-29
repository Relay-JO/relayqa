// `npm run screenshots`: sign in to a running tool, take every screenshot the READMEs and the site show in a light and a
// dark version, in English and in Arabic, cut the wordmark from the top bar in both themes, cut each language's three
// diagrams from `docs/diagrams/`, and draw the social card, into `docs/public/` (the Arabic images into
// `docs/public/ar/`). The one thing it saves in the tool is each person's UI language, which it puts back when it ends,
// also when it fails or is stopped. A form is opened, filled and left, and every write a page sends is answered here.
//
// The tool's address and each person's sign-in come from the environment, never from a file. The shot list below is
// the one list: the README and the site read the files by name. It drives the installed Chrome (`channel: "chrome"`),
// so nothing downloads a browser.
import { mkdir, readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { chromium, request as api } from "playwright-core";
import { createServer } from "vite";

import product from "../../web/src/lib/product.json" with { type: "json" };

const OUT = new URL("../public/", import.meta.url);
/** Return the path of a file under `docs/public/`. */
const file = (name) => fileURLToPath(new URL(name, OUT));
const SIZE = { width: 1280, height: 800 };
const THEMES = ["light", "dark"];
// the shots at twice the pixels, sharp on a high-density screen and each still under 500 KB
const SCALE = 2;
const WORDMARK_SCALE = 4;
// each language's one source of the diagrams, and the folder under `docs/public/` its images go to; the figures by id
const LANGUAGES = {
  en: { diagrams: new URL("../diagrams/workflow.html", import.meta.url).href, folder: "" },
  ar: { diagrams: new URL("../diagrams/workflow.ar.html", import.meta.url).href, folder: "ar/" },
};
// the UI's own words are read from its catalogs, so a renamed button needs no change here
const CATALOGS = fileURLToPath(new URL("../../web/src", import.meta.url));
const FIGURES = ["from-check-to-release", "from-ticket-to-close", "ticket-statuses"];
// every key the UI keeps in the browser starts with it (web/src/lib/storage.ts)
const STORAGE_PREFIX = "relayqa.";

// who signs in for a shot: the environment variables that hold their email and password
const PEOPLE = {
  tester: ["RELAYQA_SHOTS_TESTER_EMAIL", "RELAYQA_SHOTS_TESTER_PASSWORD"],
  owner: ["RELAYQA_SHOTS_OWNER_EMAIL", "RELAYQA_SHOTS_OWNER_PASSWORD"],
};

/** Press the button of this name, exactly. */
const press = (page, name) => page.getByRole("button", { name, exact: true }).click();

/** Bring the timeline's line of this name to the middle of the window. */
const timeline = (page, name) =>
  page.getByText(name, { exact: true }).last().evaluate((line) => line.scrollIntoView({ block: "center" }));

/** Fill the field whose placeholder is this text, exactly. */
const fill = (page, placeholder, text) => page.getByPlaceholder(placeholder, { exact: true }).fill(text);

// the shots: a file name, who is signed in, and the page's address on the tool. `act` opens and fills what the shot
// shows: `t` gives the UI's words for a key in the shot's language, and what is typed is the same in both.
// `englishOnly` marks a shot that only an English page shows
const SHOTS = [
  // the pages the README, the home page and the guides share
  { name: "my-tasks", as: "tester", path: "/tasks" },
  { name: "my-projects", as: "tester", path: "/projects" },
  { name: "library", as: "owner", path: "/p/relayqa/library?place=218&check=RND-001" },
  { name: "round", as: "owner", path: "/p/relayqa/" },
  { name: "ticket", as: "owner", path: "/p/pos-cloud/tickets/BUG-015", englishOnly: true },
  { name: "reports", as: "owner", path: "/p/pos-cloud/rounds/3/report", englishOnly: true },
  // taken before a token is made: the lines show the token's last 4 characters alone
  { name: "connect-agent", as: "owner", path: "/account/agents" },

  // the quickstart
  {
    name: "quickstart-new-project", as: "owner", path: "/projects",
    act: async (page, t) => {
      await press(page, t("projects.new"));
      await page.getByRole("dialog").locator("input").nth(0).fill("Corner shop");
      await page.getByRole("dialog").locator("input").nth(1).fill("corner-shop");
    },
  },

  // the tutorial, in the order of its sections: the "RelayQA" project and the story of its BUG-002
  { name: "tutorial-settings", as: "owner", path: "/p/relayqa/settings" },
  {
    name: "tutorial-release", as: "owner", path: "/p/relayqa/releases",
    act: (page) => page.getByText("1.0.0", { exact: true }).first().click(),
  },
  {
    name: "tutorial-new-section", as: "tester", path: "/p/relayqa/library",
    act: async (page, t) => {
      await press(page, t("library.addMenu"));
      await page.getByRole("menuitem", { name: t("library.addSection") }).click();
      await fill(page, t("node.namePlaceholder"), "The look of the pages");
      await fill(page, t("node.prefixPlaceholder"), "LOK");
      await fill(page, t("node.descriptionPlaceholder"),
        "What a person sees on a page: nothing overlapped, nothing cut.");
    },
  },
  { name: "tutorial-new-check", as: "tester", path: "/p/relayqa/library?place=222&check=LOK-001" },
  {
    name: "tutorial-start-rounds", as: "owner", path: "/p/relayqa/releases",
    act: async (page, t) => {
      await press(page, t("rounds.start"));
      await fill(page, "563605aa", "c9f1a7a2");
      await page.getByRole("checkbox", { name: "Development" }).check();
    },
  },
  { name: "tutorial-take", as: "tester", path: "/p/relayqa/checks/RPT-001" },
  { name: "tutorial-result", as: "tester", path: "/p/relayqa/checks/TSK-009" },
  {
    name: "tutorial-fail", as: "tester", path: "/p/relayqa/checks/LOK-001",
    act: (page) => page.locator("[data-anchor=result]").evaluate((card) => card.scrollIntoView({ block: "center" })),
  },
  {
    name: "tutorial-pool", as: "tester", path: "/p/relayqa/tickets",
    act: (page, t) => page.getByRole("radio", { name: new RegExp(`^${t("scope.pool")}`) }).click(),
  },
  {
    name: "tutorial-question", as: "tester", path: "/p/relayqa/tickets/BUG-002",
    act: (page, t) => timeline(page, t("event.badge.requestInfo")),
  },
  {
    name: "tutorial-ready", as: "tester", path: "/p/relayqa/tickets/BUG-002",
    act: (page, t) => timeline(page, t("event.badge.readyForRetest")),
  },
  {
    name: "tutorial-verdicts", as: "tester", path: "/tasks",
    act: (page, t) => page.getByText(new RegExp(`^${t("tasks.tab.next")}`)).first().click(),
  },
  { name: "tutorial-closed", as: "tester", path: "/p/relayqa/tickets/BUG-002" },
  { name: "tutorial-report", as: "owner", path: "/p/relayqa/rounds/6/report" },
];

/** Return each variable's value, or stop naming the first one missing, before anything is written. */
function environment() {
  const names = ["RELAYQA_SHOTS_URL", ...Object.values(PEOPLE).flat()];
  const missing = names.find((name) => !process.env[name]);
  if (missing) {
    console.error(`Set ${missing}: the screenshots need the tool's address and each person's sign-in.`);
    process.exit(1);
  }
  return Object.fromEntries(names.map((name) => [name, process.env[name]]));
}

/** Return the UI's catalogs by language, loaded from the UI's own files. */
async function catalogs() {
  const server = await createServer({
    configFile: false, root: CATALOGS, logLevel: "error", server: { middlewareMode: true, hmr: false },
    optimizeDeps: { noDiscovery: true },
  });
  try {
    const load = async (lang) => (await server.ssrLoadModule(`/i18n/${lang}.ts`))[lang];
    return { en: await load("en"), ar: await load("ar") };
  } finally {
    await server.close();
  }
}

/** Return the tool's address with no slash at its end. */
const address = (env) => env.RELAYQA_SHOTS_URL.replace(/\/$/, "");

/** Sign a person in through the tool's own sign-in; the context keeps the session's cookie. */
async function signIn(request, env, who) {
  const [email, password] = PEOPLE[who].map((name) => env[name]);
  const answer = await request.post("/api/sign-in", { data: { email, password }, headers: { Origin: address(env) } });
  if (!answer.ok()) throw new Error(`The sign-in of ${PEOPLE[who][0]} was refused: ${answer.status()}`);
}

/** Return the account a session is signed in as. */
async function account(session) {
  const answer = await session.get("/api/me");
  if (!answer.ok()) throw new Error(`The account was not read: ${answer.status()}`);
  return answer.json();
}

/**
 * Sign each person in outside the browser, and return how to set everyone's UI language and how to put each one back as
 * it was found. The UI takes its language from the account, so the browser's storage alone cannot set it.
 */
async function languages(env) {
  const people = [];
  for (const who of Object.keys(PEOPLE)) {
    const session = await api.newContext({ baseURL: address(env) });
    await signIn(session, env, who);
    people.push({ who, session, found: (await account(session)).lang });
  }
  /** Save one person's language; the rest of their profile is sent back as it stands. */
  async function save({ who, session }, lang) {
    const me = await account(session);
    if (me.lang === lang) return;
    const answer = await session.put("/api/me/profile", {
      data: { name: me.name, lang, stall_days: me.stall_days, time_zone: me.time_zone_picked ? me.time_zone : null },
      headers: { Origin: address(env) },
    });
    if (!answer.ok()) throw new Error(`The language of ${PEOPLE[who][0]} was not saved: ${answer.status()}`);
  }
  return {
    set: async (lang) => { for (const person of people) await save(person, lang); },
    restore: async () => { for (const person of people) await save(person, person.found); },
  };
}

/** Open a browser context for one person in one theme and language, signed in through the tool's own sign-in. */
async function signedIn(browser, env, who, theme, lang, scale = SCALE) {
  const base = address(env);
  // the browser's notifications allowed, so My tasks does not ask for them on every shot
  const context = await browser.newContext({
    viewport: SIZE, deviceScaleFactor: scale, baseURL: base, colorScheme: theme, permissions: ["notifications"],
  });
  // the theme and the language the way the UI keeps them, before its first paint
  await context.addInitScript(([prefix, chosen, spoken]) => {
    localStorage.setItem(`${prefix}theme`, chosen);
    localStorage.setItem(`${prefix}lang`, spoken);
  }, [STORAGE_PREFIX, theme, lang]);
  await signIn(context.request, env, who);
  // a read goes to the tool; a write a page sends (the last project opened, a line read) is answered here, never sent
  await context.route("**/api/**", (route) =>
    route.request().method() === "GET" ? route.continue() : route.fulfill({ status: 204 }));
  return context;
}

/** Open the page and wait until it has drawn its read. */
async function open(page, path) {
  await page.goto(path);
  await page.waitForLoadState("networkidle");
  await page.evaluate(() => document.fonts.ready);
}

/** Take one shot of the list: open its page, do what it shows, and write the window into its language's folder. */
async function take(page, shot, theme, lang, t) {
  await open(page, shot.path);
  if (shot.act) {
    await shot.act(page, t);
    await page.waitForLoadState("networkidle");
    // a dialog's entrance settles
    await page.waitForTimeout(400);
  }
  const path = file(`${LANGUAGES[lang].folder}screenshots/${shot.name}-${theme}.png`);
  await page.screenshot({ path, animations: "disabled" });
}

/** Cut each diagram of one language from its one source in one theme: the page follows `data-theme`. */
async function diagrams(browser, theme, lang) {
  const page = await browser.newPage({ viewport: { width: 1096, height: 800 }, deviceScaleFactor: SCALE });
  await page.goto(LANGUAGES[lang].diagrams);
  await page.evaluate((chosen) => { document.documentElement.dataset.theme = chosen; }, theme);
  await page.waitForLoadState("networkidle");
  await page.evaluate(() => document.fonts.ready);
  for (const id of FIGURES) {
    await page.locator(`#${id}`).screenshot({ path: file(`${LANGUAGES[lang].folder}diagrams/${id}-${theme}.png`) });
  }
  await page.close();
}

/** Draw the social card: the wordmark, the product's one line and a crop of the hero, 1280×640. */
async function socialCard(browser) {
  const image = async (name) => `data:image/png;base64,${(await readFile(file(name))).toString("base64")}`;
  const page = await browser.newPage({ viewport: { width: 1280, height: 640 } });
  await page.setContent(`<!doctype html><html><body style="margin:0;width:1280px;height:640px;overflow:hidden;
    background:#101114;color:#e8e8ea;font-family:Inter,Segoe UI,Helvetica,Arial,sans-serif">
    <div style="padding:64px 72px 0"><img src="${await image("wordmark-dark.png")}" style="height:72px">
    <p style="font-size:34px;line-height:1.3;margin:24px 0 0;max-width:1000px">${product.description}</p></div>
    <div style="position:absolute;left:72px;top:300px;width:1136px;height:340px;overflow:hidden;
    border-radius:12px 12px 0 0;box-shadow:0 0 0 1px #2a2c33">
    <img src="${await image("screenshots/my-projects-dark.png")}" style="display:block;width:1136px;margin-top:-150px"></div></body></html>`);
  await page.screenshot({ path: file("social-preview.png") });
  await page.close();
}

const env = environment();
for (const { folder } of Object.values(LANGUAGES)) {
  await mkdir(file(`${folder}screenshots/`), { recursive: true });
  await mkdir(file(`${folder}diagrams/`), { recursive: true });
}
const words = await catalogs();
const accounts = await languages(env);
// Ctrl+C is ours: the browser must not end the process before each person's language is back
const browser = await chromium.launch({ channel: "chrome", handleSIGINT: false, handleSIGTERM: false });
let stopped = false;
for (const signal of ["SIGINT", "SIGTERM"]) {
  process.once(signal, () => {
    stopped = true;
    // the pass under way fails at once, so `finally` puts each language back after its last save
    browser.close().catch(() => {});
  });
}
try {
  for (const lang of Object.keys(LANGUAGES)) {
    await accounts.set(lang);
    const shots = SHOTS.filter((shot) => lang === "en" || !shot.englishOnly);
    const t = (key) => words[lang][key];
    for (const theme of THEMES) {
      for (const who of Object.keys(PEOPLE)) {
        const context = await signedIn(browser, env, who, theme, lang);
        const page = await context.newPage();
        for (const shot of shots.filter((one) => one.as === who)) await take(page, shot, theme, lang, t);
        await context.close();
      }
      await diagrams(browser, theme, lang);
    }
  }
  await accounts.set("en");
  for (const theme of THEMES) {
    // the wordmark, sharp and on no background, so it sits on any page of its theme
    const context = await signedIn(browser, env, "tester", theme, "en", WORDMARK_SCALE);
    const page = await context.newPage();
    await open(page, "/tasks");
    await page.addStyleTag({ content: "* { background: transparent !important; }" });
    await page.locator(".shell-logo").first().screenshot({ path: file(`wordmark-${theme}.png`), omitBackground: true });
    await context.close();
  }
  await socialCard(browser);
} catch (error) {
  if (!stopped) throw error;
  process.exitCode = 130;
} finally {
  await accounts.restore();
  await browser.close();
}
