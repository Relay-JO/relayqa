/**
 * What a person may do with a part of a running round, a section or a branch, from what they hold in it: the round's
 * sections page and its map offer the same.
 */

/** The acts a part offers the person now. */
export interface PartActs { assign: boolean; take: boolean; giveBack: boolean }

/**
 * Return a part's acts.
 *
 * @param assignable - the round allows the person `assign_part` (the owner, or the round's starter).
 * @param mayTake - the frame allows the person `take_part` (a tester).
 * @param starter - the person started the round: what they give back would come back to them, so none is offered.
 * @param pool - how many of the part's checks wait in the pool.
 * @param mine - how many the person holds.
 */
export function partActs({ assignable, mayTake, starter, pool, mine }: {
  assignable: boolean; mayTake: boolean; starter: boolean; pool: number; mine: number
}): PartActs {
  return { assign: assignable, take: mayTake && pool > 0, giveBack: !starter && mine > 0 }
}
