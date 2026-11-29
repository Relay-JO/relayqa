/** The pages of a long list (docs/design-system.md § 5.2): which lines a page shows, and which page numbers the pager draws. */

/** A list's place: its page (from 0) and how many lines a page holds. */
export interface Paging { page: number; per: number }

/** The lines' choices of a root list and of a branch list. */
export const ROOT_SIZES = [10, 25, 50] as const
export const BRANCH_SIZES = [5, 10, 25] as const
/** The cards' choices of a grid four cards wide (the tickets' board, design-system.md § 5.2). */
export const CARD_SIZES = [12, 24, 48] as const

/** Return the page shown (clamped), the number of pages, and the first and the end line of the page. */
export function pageOf(total: number, { page, per }: Paging): { at: number; pages: number; from: number; to: number } {
  const pages = Math.max(1, Math.ceil(total / per))
  const at = Math.min(Math.max(0, page), pages - 1)
  return { at, pages, from: at * per, to: Math.min(total, at * per + per) }
}

/** Return the page numbers to draw: the first, the last and those beside the page shown, "gap" between far ones. */
export function pageNumbers(pages: number, at: number): (number | 'gap')[] {
  const out: (number | 'gap')[] = []
  for (let i = 0; i < pages; i++) {
    if (i === 0 || i === pages - 1 || Math.abs(i - at) <= 1) out.push(i)
    else if (out[out.length - 1] !== 'gap') out.push('gap')
  }
  return out
}
