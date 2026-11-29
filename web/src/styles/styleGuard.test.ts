// @vitest-environment node
// styleGuard.test.ts: every colour and size comes from a token
// (docs/design-system.md §§ 1, 7). It fails, naming the file and line, on:
//   · a colour written in code (a hex, rgb(), hsl() and the other colour functions, or a colour name) in web/src outside
//     the tests,
//   · a colour written in a style file other than tokens.css (a hex, rgb(), hsl() and the other colour functions, or a
//     colour name),
//   · a hover that draws its background with a page colour (--bg-primary … --bg-inset): it takes --bg-hover,
//   · a font size in pixels in a style file other than tokens.css (every size derives from --fs),
//   · an inline style={…} with a key other than width, height or a CSS variable — those are the values known only at
//     run time (a progress bar's widths); anything else is a class,
//   · a browser tooltip (title=) — it looks out of place; the tool's own is Hint.tsx,
//   · a class whose rules are spread over two style files — a rule starts with its first class, and that class belongs
//     to one file (a page's .hint once took the tooltip's look this way),
//   · a style file that index.css does not import,
//   · a phone rule that is not a container query on the app at the width of --phone-max, or an @media on the screen's
//     width.

const code = import.meta.glob(['/src/**/*.{ts,tsx}', '!/src/**/*.test.{ts,tsx}', '!/src/test/**'], { query: '?raw', import: 'default', eager: true }) as Record<string, string>
const styles = import.meta.glob('/src/styles/*.css', { query: '?raw', import: 'default', eager: true }) as Record<string, string>
const outsideTokens = Object.fromEntries(Object.entries(styles).filter(([path]) => !path.endsWith('/tokens.css')))

/** The CSS colour names: a colour written by name is as much a hard-coded colour as a hex. */
const COLOUR_NAMES = [
  'aliceblue', 'antiquewhite', 'aqua', 'aquamarine', 'azure', 'beige', 'bisque', 'black', 'blanchedalmond', 'blue',
  'blueviolet', 'brown', 'burlywood', 'cadetblue', 'chartreuse', 'chocolate', 'coral', 'cornflowerblue', 'cornsilk',
  'crimson', 'cyan', 'darkblue', 'darkcyan', 'darkgoldenrod', 'darkgray', 'darkgreen', 'darkgrey', 'darkkhaki',
  'darkmagenta', 'darkolivegreen', 'darkorange', 'darkorchid', 'darkred', 'darksalmon', 'darkseagreen',
  'darkslateblue', 'darkslategray', 'darkslategrey', 'darkturquoise', 'darkviolet', 'deeppink', 'deepskyblue',
  'dimgray', 'dimgrey', 'dodgerblue', 'firebrick', 'floralwhite', 'forestgreen', 'fuchsia', 'gainsboro', 'ghostwhite',
  'gold', 'goldenrod', 'gray', 'green', 'greenyellow', 'grey', 'honeydew', 'hotpink', 'indianred', 'indigo', 'ivory',
  'khaki', 'lavender', 'lavenderblush', 'lawngreen', 'lemonchiffon', 'lightblue', 'lightcoral', 'lightcyan',
  'lightgoldenrodyellow', 'lightgray', 'lightgreen', 'lightgrey', 'lightpink', 'lightsalmon', 'lightseagreen',
  'lightskyblue', 'lightslategray', 'lightslategrey', 'lightsteelblue', 'lightyellow', 'lime', 'limegreen', 'linen',
  'magenta', 'maroon', 'mediumaquamarine', 'mediumblue', 'mediumorchid', 'mediumpurple', 'mediumseagreen',
  'mediumslateblue', 'mediumspringgreen', 'mediumturquoise', 'mediumvioletred', 'midnightblue', 'mintcream',
  'mistyrose', 'moccasin', 'navajowhite', 'navy', 'oldlace', 'olive', 'olivedrab', 'orange', 'orangered', 'orchid',
  'palegoldenrod', 'palegreen', 'paleturquoise', 'palevioletred', 'papayawhip', 'peachpuff', 'peru', 'pink', 'plum',
  'powderblue', 'purple', 'rebeccapurple', 'red', 'rosybrown', 'royalblue', 'saddlebrown', 'salmon', 'sandybrown',
  'seagreen', 'seashell', 'sienna', 'silver', 'skyblue', 'slateblue', 'slategray', 'slategrey', 'snow', 'springgreen',
  'steelblue', 'tan', 'teal', 'thistle', 'tomato', 'turquoise', 'violet', 'wheat', 'white', 'whitesmoke', 'yellow',
  'yellowgreen',
]
const COLOUR = new RegExp(
  String.raw`#[0-9a-fA-F]{3,8}\b|\b(rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\(` +
  String.raw`|\b(color|background(-color)?|border(-[a-z]+)*|outline(-color)?|fill|stroke|caret-color|accent-color|text-decoration-color)\s*:` +
  String.raw`[^;{}]*(?<![\w-])(${COLOUR_NAMES.join('|')})(?![\w-])`,
  'i',
)
const PX_FONT = /font-size\s*:\s*[\d.]+px/
const ALLOWED_STYLE_KEY = /^(width|height|--[\w-]+)$/
const SCREEN_WIDTH = /@media[^{]*\bwidth\b/

/** Return every line of the files that the test finds wrong, as "path:line  text". */
function hits(files: Record<string, string>, wrong: (line: string) => boolean): string[] {
  return Object.entries(files).flatMap(([path, text]) =>
    text.split('\n').flatMap((line, i) => (wrong(line) ? [`${path}:${i + 1}  ${line.trim()}`] : [])))
}

/** Return the keys of the inline style objects on a line. */
function styleKeys(line: string): string[] {
  return [...line.matchAll(/style=\{([^]*?)\}\s*(?=\/?>|\s\w+=|$)/g)].flatMap((m) =>
    [...m[1].matchAll(/[{,]\s*['"]?([\w-]+)['"]?\s*:/g)].map((k) => k[1]))
}

/** Return the first class of every selector of every rule in a style file: the class the rule is about. */
function leadingClasses(text: string): string[] {
  const rules = text.replace(/\/\*[^]*?\*\//g, '').replace(/\{[^{}]*\}/g, '{}').split('{}')
  return rules.flatMap((selectors) => selectors.split(',').flatMap((s) => {
    const m = s.match(/\.(-?[_a-zA-Z][\w-]*)/)
    return m && !s.trim().startsWith('@') ? [m[1]] : []
  }))
}

describe('style guard', () => {
  it('reads the files (an empty read would pass for the wrong reason)', () => {
    expect(Object.keys(code)).toContain('/src/modules/checks/pages/CheckPage.tsx')
    expect(Object.keys(outsideTokens)).toContain('/src/styles/base.css')
    expect(Object.keys(styles)).toContain('/src/styles/tokens.css')
  })

  it('no colour written in code', () => {
    expect(hits(code, (line) => COLOUR.test(line))).toEqual([])
  })

  it('no colour written in a style file other than tokens.css', () => {
    expect(hits(outsideTokens, (line) => COLOUR.test(line.replace(/\/\*.*?\*\//g, '')))).toEqual([])
  })

  it('no font size in pixels outside tokens.css', () => {
    expect(hits(outsideTokens, (line) => PX_FONT.test(line))).toEqual([])
  })

  it('an inline style holds only width, height or a CSS variable', () => {
    expect(hits(code, (line) => styleKeys(line).some((key) => !ALLOWED_STYLE_KEY.test(key)))).toEqual([])
  })

  it("no browser tooltip (title=): the tool's own is Hint", () => {
    expect(hits(code, (line) => /\stitle=[{"]/.test(line))).toEqual([])
  })

  it('a class belongs to one style file', () => {
    const owners = new Map<string, Set<string>>()
    for (const [path, text] of Object.entries(outsideTokens)) {
      for (const cls of leadingClasses(text)) owners.set(cls, (owners.get(cls) ?? new Set()).add(path.split('/').pop()!))
    }
    expect([...owners].filter(([, files]) => files.size > 1).map(([cls, files]) => `.${cls}: ${[...files].join(', ')}`)).toEqual([])
  })

  it('index.css imports every style file', () => {
    const index = styles['/src/styles/index.css']
    const missing = Object.keys(styles).map((path) => path.split('/').pop()!).filter((name) => name !== 'index.css' && !index.includes(`"./${name}"`))
    expect(missing).toEqual([])
  })

  // docs/design-system.md § 4.4: the phone width is the app's own, one width for every rule
  it('every phone rule is a container query on the app, at the one width of the token', () => {
    const width = styles['/src/styles/tokens.css'].match(/--phone-max:\s*(\d+px)/)?.[1]
    expect(width).toBeTruthy()
    const queries = Object.entries(outsideTokens).flatMap(([path, text]) =>
      [...text.replace(/\/\*[^]*?\*\//g, '').matchAll(/@container[^{]*/g)].map((m) => `${path.split('/').pop()}  ${m[0].trim()}`))
    const files = ['bar.css', 'base.css', 'board.css', 'cards.css', 'forms.css', 'home.css', 'identity.css', 'report.css', 'reports.css', 'settings.css', 'shell.css', 'table.css']
    expect(queries.filter((q) => q.includes('@container app'))).toEqual(files.map((name) => `${name}  @container app (max-width: ${width})`))
    // the queries that are not the phone's: the library's prerequisites panel takes two columns once its own card is wider
    // than 760px, whatever the window (docs/design-system.md § 9.1); a closed list
    expect(queries.filter((q) => !q.includes('@container app'))).toEqual(['library.css  @container (min-width: 760px)'])
    expect(styles['/src/styles/base.css']).toMatch(/#root \{[^}]*container: app \/ inline-size;/)
  })

  it("no @media on the screen's width: a narrow app is asked through its container", () => {
    expect(hits(styles, (line) => SCREEN_WIDTH.test(line))).toEqual([])
    expect(SCREEN_WIDTH.test('@media (max-width: 760px) {')).toBe(true)
    expect(SCREEN_WIDTH.test('@media screen and (width <= 760px) {')).toBe(true)
    expect(SCREEN_WIDTH.test('@media (prefers-reduced-motion: reduce) {')).toBe(false)
  })

  it('the colour pattern catches a colour by name and by function, and leaves a token alone', () => {
    for (const bad of ['color: white;', 'background: var(--x) red;', 'border: 1px solid Tan', 'fill: navy', 'color: oklch(0.5 0.1 20)', 'color: #fff;']) {
      expect(COLOUR.test(bad)).toBe(true)
    }
    for (const good of ['color: var(--text-primary);', 'background: var(--purple);', 'border: 1px solid transparent;', 'fill: currentColor;',
      'background: color-mix(in srgb, var(--a) 5%, transparent);', 'border-radius: 4px;']) {
      expect(COLOUR.test(good)).toBe(false)
    }
  })

  // a page colour under the pointer draws nothing in one theme or goes the wrong way in another
  it('a hover draws its background with --bg-hover, never a page colour', () => {
    const PAGE_COLOUR_HOVER = /:hover[^{]*\{[^}]*background:\s*var\(--bg-(primary|secondary|surface|elevated|inset)\)/
    expect(hits(styles, (line) => PAGE_COLOUR_HOVER.test(line))).toEqual([])
    const rule = (file: string, selector: string) =>
      styles[`/src/styles/${file}`].split('\n').find((line) => line.startsWith(selector)) ?? ''
    expect(rule('board.css', '.ticket-card:hover')).toContain('var(--bg-hover)')
    expect(rule('tiles.css', '.round-att:hover')).toContain('var(--bg-hover)')
    expect(rule('tiles.css', '.tile.none:hover')).toContain('var(--bg-hover)')
    // on a head's colour --bg-hover would not show in light and cream
    for (const [file, selector] of [['home.css', '.hn-card:hover'], ['bar.css', '.shell-where:hover'], ['home.css', '.wn-day:hover'],
      ['tasks.css', '.task-group:hover'], ['board.css', '.board-monitor-head:hover']]) {
      expect(rule(file, selector), selector).toContain('var(--bg-hover-head)')
    }
  })

  // a thin shadow that made a tab bolder blurred its text, and a bolder tab moved the next; a
  // tab is bold and muted, and under the pointer takes the text's colour alone
  it('a tab is bold, and under the pointer changes its colour alone', () => {
    expect(hits(styles, (line) => line.includes('text-shadow') && line.includes(':hover'))).toEqual([])
    const block = (file: string, selector: string) =>
      styles[`/src/styles/${file}`].replace(/\/\*[^]*?\*\//g, '').split('}').find((r) => r.trim().startsWith(selector)) ?? ''
    for (const [file, tab] of [['bar.css', '.shell-tabs a'], ['tasks.css', ".task-tabs [role='tab']"], ['forms.css', '.kind-tab']]) {
      expect(block(file, `${tab} {`), tab).toContain('font-weight: 600')
      expect(block(file, `${tab}:hover`), tab).not.toMatch(/font-weight|text-shadow|background/)
    }
  })

  // the project's row slides in, and not under "reduce motion"
  // from one project to another the project's values fade, with the duration said once (Bar.tsx's FADE_MS)
  it("the project's row slides down on entering, its values fade from one project to another, and nothing moves under reduce motion", () => {
    const bar = styles['/src/styles/bar.css']
    expect(bar).toContain('.shell-bar2 { animation: shell-row-in 150ms ease-out; }')
    expect(bar).toMatch(/prefers-reduced-motion: reduce\) \{ \.shell-bar2 \{ animation: none; \} \}/)
    expect(bar).not.toMatch(/shell-parts-in|\.switched/)
    expect(bar).toMatch(/\.shell-bar2\.faded :is\([^)]*\.shell-where \.one[^)]*\.rt-l[^)]*\.shell-tabs \.n\) \{ opacity: 0; \}/)
    expect(bar).toMatch(/transition: opacity var\(--fade\)/)
    expect(bar).not.toMatch(/opacity \d+ms|width \d+ms/)
    expect(bar).toMatch(/prefers-reduced-motion: reduce\) \{ \.shell-bar2 :is\([^{]*\.sliding \{ transition: none; \} \}/)
  })

  // the theme's, the language's, the person's and "My projects" menus opened under the open page's
  // strip, the person's row being at 2 and the strip at 5. A layer of the page is any z-index under a dialog's 50
  // outside bar.css; the row's menus open over every one of them
  it("the person's row stands above every layer of the page, and under a dialog", () => {
    const row = Number(styles['/src/styles/bar.css'].match(/\.shell-bar \{ position: relative; z-index: (\d+); \}/)?.[1])
    expect(row).toBeLessThan(50)
    const above = hits(
      Object.fromEntries(Object.entries(outsideTokens).filter(([path]) => !path.endsWith('/bar.css'))),
      (line) => [...line.matchAll(/z-index:\s*(-?\d+)/g)].some((m) => Number(m[1]) < 50 && Number(m[1]) >= row),
    )
    expect(above).toEqual([])
  })

  // the board's "shown n of N" and "Clear" come in from the line's end, and not under reduce
  // motion; "Clear" is a soft neutral button, not a bare word
  it("the board's count comes in, stands still under reduce motion, and its Clear is a soft button", () => {
    const board = styles['/src/styles/board.css']
    expect(board).toContain('.board-shown { --from: 6px; animation: board-shown-in 200ms ease-out; }')
    expect(board).toContain("[dir='rtl'] .board-shown { --from: -6px; }")
    expect(board).toMatch(/prefers-reduced-motion: reduce\) \{ \.board-shown \{ animation: none; \} \}/)
    expect(board).toContain('.board-shown > .btn { color: var(--text-primary); background: color-mix(in srgb, var(--text-primary) 6%, transparent); border-color: var(--border-light); }')
    expect(code['/src/modules/tickets/components/BoardFilters.tsx']).not.toMatch(/btn sm ghost/)
  })

  // a long word in a check's text (a 310-digit string in PUR-002) once widened the whole page: the grid's one column took
  // the word's width, and the words did not break
  it("a check's text cannot widen the page", () => {
    const rule = (file: string, selector: string) =>
      styles[`/src/styles/${file}`].replace(/\/\*[^]*?\*\//g, '').split('}').find((r) => r.trim().startsWith(selector)) ?? ''
    expect(rule('check.css', '.check-body {')).toContain('grid-template-columns: minmax(0, 1fr)')
    expect(rule('cards.css', '.note-box {')).toContain('overflow-wrap: anywhere')
    expect(rule('check.css', '.check-head h2 {')).toContain('overflow-wrap: anywhere')
  })

  // a long note in a check's cell on a section's page stood outside the cell: the note's tooltip wrapper is the grid item, and
  // its width was the whole note's (relayqa ENH-001)
  it("a check's cell keeps a long note and a long title inside it", () => {
    const rule = (selector: string) =>
      styles['/src/styles/place.css'].replace(/\/\*[^]*?\*\//g, '').split('}').find((r) => r.trim().startsWith(selector)) ?? ''
    expect(rule('.place-cell > .hint-anchor {')).toMatch(/display: block;.*min-width: 0/s)
    expect(rule('.place-cell .t {')).toContain('overflow-wrap: anywhere')
  })

  // in Arabic the robot stood after a Latin agent name: its glyph joined the name's left-to-right run
  it("an agent's mark keeps its place before a Latin name in Arabic", () => {
    const rule = styles['/src/styles/identity.css'].replace(/\/\*[^]*?\*\//g, '').split('}').find((r) => r.trim().startsWith('.agent-mark {')) ?? ''
    expect(rule).toContain('unicode-bidi: isolate')
  })

  // in English the child mark (a sub-branch's ↵) pointed left, away from its name
  it('mirrors the child mark left to right', () => {
    expect(styles['/src/styles/base.css']).toMatch(/\[dir='ltr'\] \.ti-corner-down-left/)
  })

  // a dialog stood on the page's surface colour, not the top bar's
  it("draws a dialog on the top bar's colour", () => {
    expect(styles['/src/styles/forms.css']).toMatch(/\.modal \{[^}]*background: var\(--bg-secondary\)/)
  })

  it('reads the first class of each rule', () => {
    expect(leadingClasses('.a.b .c, h1 .d > .e { x: 1 }\n[dir=rtl] .f::before { y: 2 }\n/* .g { } */')).toEqual(['a', 'd', 'f'])
  })

  it('reads inline style keys, conditional ones too', () => {
    expect(styleKeys('<span className="ok" style={{ width: w(counts.passed) }} />')).toEqual(['width'])
    expect(styleKeys("<tr style={open ? undefined : { opacity: 0.55 }} onClick={go}>")).toEqual(['opacity'])
    expect(styleKeys("<i style={{ '--tone': x, color: 'red' }} />")).toEqual(['--tone', 'color'])
  })
})
