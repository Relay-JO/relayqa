/** What the strips over an open check and an open ticket decide over the page's one answer: their places in order, the search, the moves. */
import type { TreeScope } from '../components/Layout'
import { matches } from './home'
import type { Lane, LaneTicket, MapBranch, MapSection } from './types'

/** A branch of the strip over an open check: its row, its section, and the branch above it (a sub-branch's alone). */
export interface StripPlace { section: MapSection; row: MapBranch; parent: MapBranch | null }

/**
 * A move of the open check: the code it leads to, a read that finds it on the click (the first or last check of the
 * branch next to the line's), or none.
 */
export type Move = string | (() => Promise<string | null>) | null

/** A move of a strip's pair (design-system.md § 9.3): where it leads, and what it says on hover, read from the page's answer. */
export interface StripMove<T extends Move = Move> { to: T; hint: string }

/** A ticket of the strip over an open ticket: its chip, with the status of the lane it stands in. */
export type StripTicket = LaneTicket & { status: Lane['status'] }

/**
 * What the strip over the open ticket shows and where the moves lead (design-system.md § 9.3): the board's tickets in its order, those
 * "Mine" and the search keep, the codes before and after the open ticket among those kept, across statuses, and the open
 * ticket's place among its status's chips (none while the strip leaves it out).
 */
export interface TicketStripView {
  all: StripTicket[]
  shown: StripTicket[]
  scope: TreeScope
  setScope: (scope: TreeScope) => void
  typed: string
  setTyped: (typed: string) => void
  moves: { prev: StripMove<string | null>; next: StripMove<string | null> }
  place: { n: number; total: number } | null
}

/** Return the round's branches in tree order, each with its place; a section's own checks are a branch of it. */
export function placesOf(sections: MapSection[]): StripPlace[] {
  return sections.flatMap((section) => {
    let parent: MapBranch | null = null
    return section.rows.map((row) => {
      if (row.depth === 1) parent = row.own ? null : row
      return { section, row, parent: row.depth === 2 ? parent : null }
    })
  })
}

/** Return how many of a branch's checks the scope keeps: those the round holds, the person's, or the pool's. */
export function heldBy(row: MapBranch, scope: TreeScope): number {
  return scope === 'all' ? row.in_round : scope === 'mine' ? row.mine : row.pool
}

/** Return the branches the strip steps through in the scope: those with a check the scope keeps, in order. */
export function stripPlaces(sections: MapSection[], scope: TreeScope): StripPlace[] {
  return placesOf(sections).filter(({ row }) => heldBy(row, scope) > 0)
}

/** Return the branches before and after a branch among those the scope keeps: none at an end, or for a branch not found. */
export function placesAround(sections: MapSection[], scope: TreeScope, nodeId: number): { prev: StripPlace | null; next: StripPlace | null } {
  const all = placesOf(sections)
  const at = all.findIndex(({ row }) => row.id === nodeId)
  if (at < 0) return { prev: null, next: null }
  const kept = stripPlaces(sections, scope)
  const index = new Map(all.map(({ row }, i) => [row.id, i]))
  return {
    prev: kept.filter(({ row }) => index.get(row.id)! < at).at(-1) ?? null,
    next: kept.find(({ row }) => index.get(row.id)! > at) ?? null,
  }
}

/** Return whether a ticket of the strip holds what was typed, in its code or its title. */
export function ticketMatches(ticket: StripTicket, typed: string): boolean {
  return matches(`${ticket.code} ${ticket.title}`, typed)
}

/** Return the codes before and after the open item among those shown, by the whole list's order. */
export function around<T extends { code: string }>(all: T[], shown: T[], code: string): { prev: string | null; next: string | null } {
  const at = all.findIndex((x) => x.code === code)
  if (at < 0) return { prev: null, next: null }
  const index = new Map(all.map((x, i) => [x.code, i]))
  const before = shown.filter((x) => (index.get(x.code) ?? -1) < at)
  return {
    prev: before.at(-1)?.code ?? null,
    next: shown.find((x) => (index.get(x.code) ?? -1) > at)?.code ?? null,
  }
}
