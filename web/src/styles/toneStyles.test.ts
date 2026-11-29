// @vitest-environment node
// toneStyles.test.ts: every colour the server sends in any catalog (results,
// severities, priorities, kinds, statuses, close reasons) turns into an interface colour in tone.ts, and that colour
// has its class in base.css, and the chosen choice button draws it (forms.css). A server colour with no mapping would draw grey badges and buttons without anyone noticing
// (the blue "unclear" button once looked unpressed for exactly this reason).
import base from './base.css?raw'
import cards from './cards.css?raw'
import forms from './forms.css?raw'

import { SERVER_TONES } from '../lib/tone'
import { boot } from '../test/fixtures'
import type { ServerTone } from '../lib/types'

// the server's colours, from every catalog of the test frame
const serverTones = (lookups: typeof boot.lookups) =>
  [...new Set(Object.values(lookups).flatMap((values) => values.map((v: { tone?: ServerTone | null }) => v.tone)).filter((t): t is ServerTone => typeof t === 'string'))]

describe('every server colour has an interface colour', () => {
  const tones = serverTones(boot.lookups)

  it('reads the catalogs (an empty read would pass for the wrong reason)', () => {
    expect(tones).toEqual(expect.arrayContaining(['green', 'red', 'amber', 'blue', 'olive', 'grey']))
  })

  it.each(tones)('%s is mapped in tone.ts and drawn by a .t-* class', (tone) => {
    const ui = SERVER_TONES[tone]
    expect(ui).toBeDefined()
    expect(base).toContain(`.t-${ui} { --tone:`)
  })

  it('a chosen button is drawn in its --tone, whatever the colour', () => {
    expect(forms).toMatch(/\.seg \.btn\.on[^{]*\{[^}]*var\(--tone\)/)
  })
})

// design-system.md § 5.1, the badge: a colour at full strength caught the eye before the row's name,
// so a badge, a coloured outline button and a red counter draw their colour mixed 70/30 with the secondary text.
describe('colour is softened by 30% where it labels, not where it calls', () => {
  /** The declarations of the first rule whose selector is exactly `selector`. */
  const rule = (css: string, selector: string) => {
    const start = css.indexOf(`\n${selector} {`)
    expect(start).toBeGreaterThan(-1) // the rule exists: a missing one would pass every "not" below for the wrong reason
    return css.slice(start, css.indexOf('}', start))
  }

  it('a badge: text at 70% of its tone, a 10% fill', () => {
    const badge = rule(cards, '.badge')
    expect(badge).toContain('color: color-mix(in srgb, var(--tone, var(--text-muted)) 70%, var(--text-secondary))')
    expect(badge).toContain('background: color-mix(in srgb, var(--tone, var(--text-muted)) 10%, transparent)')
  })

  it('a danger button: text at 70%, a border at 35%', () => {
    const danger = rule(forms, '.btn.danger')
    expect(danger).toContain('color: color-mix(in srgb, var(--danger) 70%, var(--text-secondary))')
    expect(danger).toContain('border-color: color-mix(in srgb, var(--danger) 35%, var(--border))')
  })

  it('the primary button keeps its solid colour: it is the one call of a page', () => {
    expect(rule(forms, '.btn.primary')).toContain('background: var(--accent-solid)')
  })
})
