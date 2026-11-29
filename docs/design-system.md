# Design system: RelayQA

How the interface is designed, in general. The values live in `web/src/styles/tokens.css` and the components in
`web/src/components/`; this document says what they are for and the rules a new screen follows. Where a rule was applied
on a screen, the screen is named, so a contributor can look at it. A change to how a page looks is checked in a browser in
both languages, both directions, every theme, at a narrow and a wide window (`.claude/rules/ui.md`).

## 1. Principles

1. **Colour is for meaning.** The interface is mostly neutral. Colour marks a status, a result or an action. A tag the
   person acts on or ranks by keeps its colour; a tag that only details a row is neutral.
2. **Calm for long sessions.** No loud colour, no sharp contrast between a card and what is inside it, a comfortable size.
3. **One fixed frame.** The bar does not move and the page itself never scrolls; the content scrolls on its own.
4. **Every value from a token.** No colour and no font size in pixels outside `tokens.css` (§ 7).
5. **Nothing shows in two places, and a number is said once.** Where you work, who you are and what waits for you each
   have one place; a figure stands beside what it counts.
6. **A page loads with one request,** and the server answers with everything the page shows
   (`.claude/rules/architecture.md` § Performance).

## 2. Colours and themes

### 2.1 The three themes

The tool has **dark**, **light** and **cream** (the light theme on warm beige, for a person who finds white harsh). With no
saved choice the device picks dark or light; cream is only ever a person's choice. Every colour is a token in
`web/src/styles/tokens.css`, defined once per theme (`data-theme` on `<html>`, held by `tokens.test.ts`), so a screen written
with tokens is right in all three. The theme's buttons are in the bar (§ 8).

### 2.2 The neutrals: layers, from the page up

The interface is mostly grey, and the greys are layers, so a person sees what contains what without a loud line:

| Layer | Tokens | Where |
|---|---|---|
| the page | `--bg-primary` | the background, and a menu's panel |
| the frame | `--bg-secondary` | the bar, a head or group line, a dialog |
| a card | `--bg-surface`, `--bg-elevated` | a card or table; what floats (a toast) or is raised (a switch's chosen option) |
| inside a card | `--bg-inset` | notes, steps, fields, table heads: close to the card's colour, so the contrast is soft |
| under the pointer | `--bg-hover`, `--bg-hover-head` | an item the pointer is on (the second one on a head's colour) |

Text has four steps, `--text-primary`, `--text-secondary`, `--text-muted` and `--text-faint` (main, secondary, labels and
metadata, group headings and placeholders); borders have two, `--border` and `--border-light` (a hover's, a menu's). A hover drawn with a page colour fails
`web/src/styles/styleGuard.test.ts`. Shadows, the dialog's backdrop and the scrollbar are tokens too (`--shadow`,
`--shadow-pop`, `--backdrop`, `--backdrop-strong`, `--scroll`).

### 2.3 The main colour: a calm emerald

`--accent` marks what can be acted on or is selected: links, codes, the chosen tab or line. `--accent-solid` (hover: `--accent-solid-hover`; text:
`--on-accent`) is the primary button, the one call of a page. It is emerald and not a plain green because green already
means "pass", and the primary button must not read as a result.

### 2.4 The meaning colours, and why only these

Colour is for meaning, so there are five, and each keeps one job everywhere: `--success` (pass, fixed), `--warning` (a note, in
progress, major, something to look at), `--danger` (fail, a bug, work that stops, urgent), `--info` (unclear, needs
information, a change), `--purple` (blocked, awaiting retest, a feature). A screen that needs a sixth meaning reuses the
nearest; it does not add a hue. The server names a colour for each catalog value (`green`, `red`, `amber`, `blue`, `olive`,
`grey`); `web/src/lib/tone.ts` is the one place that turns them into these tokens. A tag's colour is its `t-<tone>` class
(`--tone`). A dashed border marks what is not a settled state: an agent's draft, a block that was lifted.

### 2.5 Check types: four hues that are no status

A check has one of 12 types, grouped in four families: screen (display, required, input, boundary, language), logic
(calculation, behaviour, effect), guard (protection, permission), journey (scenario, exploratory). Each family has a hue
(`--ty-screen`, `--ty-logic`, `--ty-guard`, `--ty-journey`) chosen to be none of the five meaning colours, so a type is never
read as a result. Each type has an icon and its name stands beside it, so colour never carries the meaning alone
(`web/src/modules/checks/lib/checkTypes.ts`).

## 3. Fonts and sizes

Inter for Latin letters and numerals (`--font-sans`), IBM Plex Sans Arabic for Arabic, JetBrains Mono for codes, commits and code
(`--font-mono`). Inter has no Arabic letters, so the browser takes them from the second font. The fonts are bundled with the tool, so it works on a
closed network.

The base size is `--fs` and every other size derives from it (`--fs-title`, `--fs-lg`, `--fs-card`, `--fs-ui`,
`--fs-sm`, `--fs-xs`, `--fs-group`, `--fs-stat`, `--icon`), so one number resizes the tool. Line height is `--lh`, and
`--lh-long` for long Arabic text. A font size in pixels outside `tokens.css` fails `styleGuard.test.ts`. Radii are `--radius-sm`, `--radius`,
`--radius-lg`, `--radius-xl` and `--radius-pill`; heights are `--btn-h`, `--btn-h-sm` and `--field-h`.

## 4. Layout and widths

### 4.1 The frame

Every page signed in is drawn in one frame (`Layout.tsx`): the bar across the top (§ 8), then the content, which scrolls on
its own with room at the bottom so the last card clears the window's edge. The frame is drawn once: moving between pages
never redraws the person's row, and between projects the project's own values fade out and in. Pages outside the frame
(sign-in, the first run, sign-up, a password reset, an invitation link) are one card in the middle of the page with the
wordmark and the theme and language buttons (`AuthShell.tsx`).

### 4.2 A page's width

`--page-max` in the middle unless the page names another. A page of wide tables, maps and cards takes a wide column (Home,
My tasks, the round's page, the library, the board, the reports); a page of reading and forms takes a narrow one (the
project's settings, Members and agents, My account, the tool's settings). An open check or ticket takes the whole content with a column of its
own. The width is set once per page in `web/src/styles/shell.css`.

### 4.3 Scrolling

The page never moves: each area that needs it scrolls on its own, its place reserved (`scrollbar-gutter: stable`) so
nothing shifts when the bar appears, thin and in `--scroll`.

### 4.4 The phone width

Under `--phone-max` of the app's own width ( a container query on the app, never the screen) the bar folds into a drawer,
a table becomes a list of rows with each cell under its column's name, and a dialog fits the width and scrolls inside. A
phone rule that is not a container query at `--phone-max` fails `styleGuard.test.ts`. The phone is not a design target:
nothing beyond this is drawn for it.

## 5. Components and patterns

### 5.1 Components

- **Button:** `--btn-h` high, weight 600. Primary on `--accent-solid`; normal on the card's colour with a border; ghost with no
  border, for a dialog's "Cancel"; danger for what takes something away. An action in a table row is a bordered button,
  never ghost. Buttons in a row share one height, and a field beside them takes it. A label is one word, two at most; a
  longer sentence is the button's hint and the dialog's title.
- **Badge and tag:** rounded, with a dot of its colour (none for a neutral classification), softened (its text mixed with `--text-secondary`, a light fill) so it never reads before
  the row's name (`toneStyles.test.ts`). A tag is always drawn as the badge, never as a bare coloured word, which reads as a link.
- **Card, table, field:** a card is `--bg-surface` with a border and `--radius-lg`; a table has a head on `--bg-inset` and a
  hairline under each row, and every table is `DataTable` (`components/tableGuard.test.ts`); a field is `--field-h` high
  with an accent border and ring on focus, and its error stands under it, never in a box at the page's head. A save that
  waits on empty fields stays clickable: its click marks each empty field with a danger border and a line under it, and
  moves the focus to the first.
- **Tabs, chips and the segmented switch:** every tab row is the tool's `Tabs.tsx`; the arrows, Home and End move it, one tab
  is in the Tab order, and the content under it is the chosen tab's panel. The chosen tab has an accent line under it and its
  weight never changes, so nothing moves; a chosen chip has an accent border; a segmented switch is one bar for a choice among
  two to four, the chosen option raised on `--bg-elevated` (`SegmentedSwitch.tsx`).
- **Icon:** every icon is the tool's `Icon.tsx`, hidden from a screen reader; an icon that alone says something gives its
  words, and a control that holds only an icon has a name of its own.
- **Dropdown:** every dropdown is the tool's `Select.tsx`, a field-like button and a floating list; arrows, Enter and Esc work it,
  and an option's first letters reach it, even among every time zone. No native list is drawn.
- **Dialog:** one decision over a dimmed page, on `--bg-secondary`: a title, a close button, the body, then the actions at the
  end. A dialog that offers two actions names them as two choices and asks no question about a person.
- **Password field:** an eye shows the password while it is held; CAPS and AR tags warn of Caps Lock and of an Arabic letter;
  a created password has a confirmation (`PasswordField.tsx`).
- **A person:** a human is a circle with the first letter; an agent is a rounded square with the robot, named with its owner's
  name (`Who.tsx`). A person's roles are one small circle each (`Roles.tsx`).

### 5.2 Lists

One list style: lines of one height, columns aligned down the list, hairlines between lines, no card for a row. The one
exception is a feed of events (the bell, What's New): its lines arrive, are read and pass, so they stand in one box with
`--radius-lg`. A long list is paged (`web/src/lib/paging.ts` holds the sizes: a root list, a branch list under a group line,
a grid of cards): "11–20 of 63" on the start side and the pages on the end side; no pager when the list fits its smallest
choice; a tab or a filter returns a list to its first page. A link's act is a guide, not a button: only an act done
in place is a button, and a link that is only text is underlined. Applied in: My tasks, the library, My projects. The board is the one grid of cards, a tab for each status.

### 5.3 Patterns

- **The scope:** All, Mine and Pool as three buttons, the chosen one tinted; under All, what is the viewer's carries a star
  (`ScopeButtons.tsx`; the map, the board and the open page's strip share one scope).
- **The hover card:** a tile floats a card with its facts and its tickets on hover or Tab; the browser's own tooltip is never
  used (`title=` fails `styleGuard.test.ts`; the tool's is `Hint.tsx`).
- **The way back** returns where the person came from, at the scroll it was left at, never to a fixed page (`lib/wayBack.ts`).
- **Editing in place:** a form opens where its words stood, and the words do not move; Esc leaves it. A dialog is for a
  decision that stands apart from the page (going away, a new project), not for a form.
- **The keyboard runs the checking loop:** `1` to `5` record the open step and Enter saves and goes on.
- **Notifications:** what another person did is a line of the bell; the person's own act is a toast, never a box drawn for the
  page (`AppToaster.tsx`: at the bottom on the end side). A failed request is a danger toast; an error inside a form shows beside its field.
- **Text direction:** an email, a code or a date is isolated inside its line (`unicode-bidi: isolate`); a whole block is
  never turned left to right; a name typed in the other language sits in a `<bdi>`.
- **Charts** say what they mean with no hover: labels in full words, the meaning colours of § 2.4, one height for the labels.

## 6. Words

The glossary (`CONTEXT.md`) is the one source of names: a concept carries its term in the copy in both languages
(`web/src/i18n/glossaryCopy.test.ts`). Where the UI's word differs from the one a reader might expect: **My tasks** (work that
waits, not work done), **Available** and **Away** (a project's state), **Library**, **Releases** (rounds and releases on one
page), **Section** (the tree's top level; "door" is the agent's entry alone), **Assign**, **Take**, **Give back**, **Build**
(a round's checked version). A number stands beside what it counts. Arabic text uses Western digits. A chosen choice button (a result, a severity) takes
its meaning's colour (`toneStyles.test.ts`).

## 7. Rules for applying it

- Structure classes start with `shell-`, so a page's class never clashes with the frame's.
- No `style={{…}}` in a page except a width, a height or a CSS variable known only at run time. A colour or a pixel font size
  outside `tokens.css`, another inline style, a class whose rules sit in two style files and a style file `index.css` does
  not import all fail `styleGuard.test.ts`.
- All text comes from the language catalogs (`en.ts` and `ar.ts`, assembled from each module's `i18n/`). The tool is in two languages and two directions, so every rule
  holds in both: use logical properties (`inline-start`, `inline-end`).
- A page imports no other page, and a module no other module (`.claude/rules/architecture.md`).

## 8. The bar and its menus

Two rows (`Bar.tsx`, the tabs in `BAR_TABS` of `web/src/lib/pages.ts`). The **person's row** (`--topbar-h`) holds the wordmark
(not a link), Home, My tasks and My projects, then the theme and language buttons, the bell, the admin's shield (the admin
alone) and the person's circle. The **project's row** (`--projectbar-h`), only inside a project, holds the project button (mark,
name, roles; a warning border while the person is away), the round tab, the tickets, library, releases and reports tabs, and
the search (`Ctrl K`). Both rows stand on `--bg-secondary`. A tab lights on its pages and the pages under them. The project's
row gives room back in steps as it narrows, measured on the row itself (`useRoomSteps`), never at fixed widths.

Every menu is the same frame: `--bg-primary`, a `--border-light` border, `--radius-lg`, `--shadow-pop`, with a head and group
names on group lines (`--bg-secondary`); the line in view has an accent edge and a light accent fill. A menu closes on a
choice, a click outside and Esc. The person's state in a project (available or away) is a switch in the project's menu, never
on the avatar. Applied in: `WhereMenu.tsx`, `PersonMenu.tsx`, `AdminShield.tsx`, `Bell.tsx`.

## 9. Page patterns

A new page follows the pattern nearest to it, and names its width in § 4.2.

### 9.1 A list page

A head with the title and its count, filters on the start side, tabs with counts, then one list (§ 5.2). Each line says what it
is, what is expected of the person and when; the code is the link, underlined. A filter's count says what a click on it shows.
An empty tab says why it is empty. Applied in: My tasks, the tickets' board, the library, the releases' page, My projects,
Members and agents. **Home** sums up the person's other pages: a greeting and the day's line, an invitation that waits, what
is stuck (a card each, in the warning tone), the projects last opened, then What's New, a feed of events (§ 5.2).

### 9.2 A map page

The round is drawn as a map: sections and branches as rows, each check a tile in its result's colour, with a ring on the
viewer's next check and a dot when it has an open ticket. A row opens by its arrow; its tiles are read when it opens, never
all at once (§ 1, principle 6). A right click on a place or a tile opens the menu of what the person may do there. Applied
in: the round's page, a section's page, the round's parts.

### 9.3 An open page

What a tile or a line opens stands in the middle, under a strip that keeps the place in view (the scope, the moves, the tiles
or lanes around it, a search), with the way back at its start and the save foot at the window's bottom. Its cards are frames
with no fill under group lines; its text boxes are a light tint with no frame. Saving moves to the next item. Applied in: the
open check (`CheckPage.tsx`) and the open ticket.

### 9.4 A tabbed report page

A head, tiles with the numbers, then tabs that part the lists, one list at a time; the tab stands in the address so the way
back returns to it. Applied in: the round's report, the comparison, the reports.

### 9.5 A form or settings page

Cards of one subject each, a card's head on a group line, edited in place (§ 5.3). A setting is one card: its name with a state
badge, one line saying what the state means, and a switch. Applied in: the project's settings, My account, Tool settings. A
message the tool sends by email is plain HTML in tables with inline styles, narrow, with a green head.

### 9.6 A page for what is not there

A page for an address that names nothing says so in one line, with the way to a page that exists (`NotThere.tsx`).
