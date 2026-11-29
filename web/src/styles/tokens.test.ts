// @vitest-environment node
// tokens.test.ts: every colour token is defined in every theme (a token missing
// from one theme draws nothing there, silently), the cream theme's text and accent read at 4.5 or more, and every var(--name) the styles and pages read is a token or a name
// the styles define themselves (an old name such as --red-text left behind would draw nothing).
import tokens from './tokens.css?raw'

// the style files and the source files, as raw text keyed by path
const styles = import.meta.glob('/src/styles/*.css', { query: '?raw', import: 'default', eager: true }) as Record<string, string>
const sources = import.meta.glob(['/src/**/*.{ts,tsx}', '!/src/**/*.test.{ts,tsx}'], { query: '?raw', import: 'default', eager: true }) as Record<string, string>

/** Return each top-level rule of a CSS text as [selector, body]. */
function blocks(css: string): [string, string][] {
  const clean = css.replace(/\/\*[\s\S]*?\*\//g, '')
  return [...clean.matchAll(/([^{}]+)\{([^{}]*)\}/g)].map((m) => [m[1].trim(), m[2]])
}

/** Return the custom properties a rule body declares. */
const declared = (body: string) => [...body.matchAll(/(--[\w-]+)\s*:/g)].map((m) => m[1])

/** A theme block of tokens.css. */
type ThemeName = 'dark' | 'cream' | 'light'

/** Return the body of the rule whose selector names this theme. */
const themeBody = (theme: ThemeName) => blocks(tokens).find(([selector]) => selector.includes(`data-theme='${theme}'`))?.[1] ?? ''

/** Return the sorted tokens of the rule whose selector names this theme. */
const themeTokens = (theme: ThemeName) => declared(themeBody(theme)).sort()

/** Return a token's hex value in one theme. */
function themeValue(theme: ThemeName, name: string): string {
  const value = themeBody(theme).match(new RegExp(String.raw`${name}:\s*(#[0-9A-Fa-f]{6})`))?.[1]
  if (!value) throw new Error(`${name} has no hex value in ${theme}`)
  return value
}

/** Return the WCAG contrast of two hex colours. */
function contrast(a: string, b: string): number {
  const luminance = (hex: string) => {
    const [r, g, b] = [1, 3, 5].map((i) => {
      const c = parseInt(hex.slice(i, i + 2), 16) / 255
      return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
    })
    return 0.2126 * r + 0.7152 * g + 0.0722 * b
  }
  const [l1, l2] = [luminance(a), luminance(b)].sort((x, y) => y - x)
  return (l1 + 0.05) / (l2 + 0.05)
}

describe('tokens', () => {
  it('reads the three theme blocks (an empty read would pass for the wrong reason)', () => {
    expect(themeTokens('dark')).toContain('--accent')
    expect(themeTokens('cream')).toContain('--accent')
    expect(themeTokens('light')).toContain('--accent')
  })

  it('defines every token in every theme', () => {
    const dark = themeTokens('dark')
    const cream = themeTokens('cream')
    const light = themeTokens('light')
    const missing = (theme: string[]) => ({ inTheme: dark.filter((n) => !theme.includes(n)), inDark: theme.filter((n) => !dark.includes(n)) })
    expect({ cream: missing(cream), light: missing(light) })
      .toEqual({ cream: { inTheme: [], inDark: [] }, light: { inTheme: [], inDark: [] } })
  })

  // mutation: set the cream --accent to #1E7F5C (light's); this goes red naming --accent on the page, the bars and the cards
  it('the cream theme reads text and the accent at 4.5 or more on its page, its bars and its cards', () => {
    const low = ['--text-primary', '--accent'].flatMap((text) => ['--bg-primary', '--bg-secondary', '--bg-surface'].flatMap((bg) => {
      const ratio = contrast(themeValue('cream', text), themeValue('cream', bg))
      return ratio >= 4.5 ? [] : [`${text} on ${bg}: ${ratio.toFixed(2)}`]
    }))
    expect(low).toEqual([])
  })

  it('every var(--name) in the styles and the pages is defined', () => {
    // defined: the styles' own names, the names a page sets inline (style={{ '--depth': n }}), and React Aria's
    // --trigger-width (the width of the button a dropdown opens from)
    const inline = Object.values(sources).flatMap((text) => [...text.matchAll(/'(--[\w-]+)'\s*:/g)].map((m) => m[1]))
    const defined = new Set([...Object.values(styles).flatMap((css) => blocks(css).flatMap(([, body]) => declared(body))), ...inline, '--trigger-width'])
    const files = { ...styles, ...sources }
    const unknown = Object.entries(files).flatMap(([path, text]) =>
      text.split('\n').flatMap((line, i) =>
        [...line.matchAll(/var\((--[\w-]+)/g)].filter((m) => !defined.has(m[1])).map((m) => `${path}:${i + 1}  ${m[1]}`)))
    expect(unknown).toEqual([])
  })
})
