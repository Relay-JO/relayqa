// @vitest-environment node
import { existsSync, readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'

/**
 * A round's actions and a check's: a page draws them from the `allowed_actions` of the thing they act on, never from
 * the frame.
 */
// `take_part` is not in it: the two places that draw "Take" (a section's row on the page "Round N's parts" and a pooled row of the
// branch table) are neither a round nor a check with actions of its own, and they ask the frame
const ACTIONS = ['assign_part', 'add_round_language', 'set_round_release', 'update_round', 'close_round', 'record_result', 'give_back_part']

describe("a round's and a check's buttons", () => {
  it('are drawn from the thing they act on, not from the frame', () => {
    const dirs = ['components', ...readdirSync(join(__dirname, '..', 'modules')).flatMap((m) => [`modules/${m}/pages`, `modules/${m}/components`])]
      .map((d) => join(__dirname, '..', d)).filter((d) => existsSync(d))
    const files = dirs.flatMap((d) => readdirSync(d).filter((f) => f.endsWith('.tsx')).map((f) => join(d, f)))
    expect(files.some((f) => f.endsWith('RoundCard.tsx'))).toBe(true)
    // both spellings: `allowed('close_round')` and `useAllowed()('record_result')`
    const pattern = new RegExp(`[Aa]llowed\\((?:\\)\\()?\\s*'(${ACTIONS.join('|')})'`)
    const found = files.filter((f) => pattern.test(readFileSync(f, 'utf-8')))
    expect(found).toEqual([])
  })
})
