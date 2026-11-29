// @vitest-environment node
// paging.test.ts: which lines a page shows and which page numbers the pager draws (design-system.md § 5.2).
import { describe, expect, it } from 'vitest'

import { pageNumbers, pageOf } from './paging'

describe('a page of a list', () => {
  it('shows its lines, and clamps a page past the end to the last', () => {
    expect(pageOf(12, { page: 1, per: 10 })).toEqual({ at: 1, pages: 2, from: 10, to: 12 })
    expect(pageOf(12, { page: 5, per: 10 })).toEqual({ at: 1, pages: 2, from: 10, to: 12 })
    expect(pageOf(0, { page: 0, per: 10 })).toEqual({ at: 0, pages: 1, from: 0, to: 0 })
  })
})

describe("the pager's numbers", () => {
  it('draws the first, the last and those beside the page shown, a gap between far ones', () => {
    expect(pageNumbers(21, 0)).toEqual([0, 1, 'gap', 20])
    expect(pageNumbers(7, 3)).toEqual([0, 'gap', 2, 3, 4, 'gap', 6])
    expect(pageNumbers(3, 1)).toEqual([0, 1, 2])
  })
})
