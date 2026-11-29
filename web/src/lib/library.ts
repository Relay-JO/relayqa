/**
 * The library's address and its tree (docs/design-system.md § 9.1).
 *
 * The page keeps what is chosen in its address (`library?place=&check=&lens=&type=`), so the way back from a check returns
 * to the same place and a link names a place. The tree is the server's list of nodes in tree order; what folds is kept
 * per project in the browser.
 */
import { pathOf } from './pages'
import { readSaved, save } from './storage'
import type { CheckDetail, LibraryNode } from './types'

/** Return the rounds an act's checks joined, as its toast says them, whoever holds them; empty when none did. */
export function joinedWords(joined: CheckDetail['joined'], t: (key: 'checks.joinedRound', params: { n: number; round: number }) => string): string {
  return joined.map(({ round, checks }) => t('checks.joinedRound', { n: checks, round })).join(' · ')
}

/**
 * What the address chooses: a place (null: the project's root), a check of it, the coverage lens, a check type to light, and
 * whether the check is edited (`edit=1`) or a new one is written (`new=1`, its type the `type`) in the card. The card holds
 * the place's prerequisites instead (`pre=1`), with the add fields open (`pre=new`), the place's name and description
 * edited (`edit=place`).
 */
export interface LibraryView {
  place: number | null
  check: string | null
  coverage: boolean
  type: string | null
  edit: boolean
  isNew: boolean
  pre: boolean
  addPre: boolean
  editPlace: boolean
}

/** Return what an address chooses. A place that is not a number is the root. */
export function viewOf(params: URLSearchParams): LibraryView {
  const place = Number(params.get('place'))
  return {
    place: Number.isInteger(place) && place > 0 ? place : null,
    check: params.get('check') || null,
    coverage: params.get('lens') === 'coverage',
    type: params.get('type') || null,
    edit: params.get('edit') === '1',
    isNew: params.get('new') === '1',
    pre: params.get('pre') === '1' || params.get('pre') === 'new',
    addPre: params.get('pre') === 'new',
    editPlace: params.get('pre') !== null && params.get('edit') === 'place',
  }
}

/** Return the address of the library with these choices; a choice left out is not in the address. */
export function libraryPath(slug: string, view: Partial<LibraryView>): string {
  return pathOf('library', { slug }, {
    place: view.place ?? undefined,
    check: view.check ?? undefined,
    lens: view.coverage ? 'coverage' : undefined,
    type: view.type ?? undefined,
    edit: view.pre && view.editPlace ? 'place' : view.edit ? 1 : undefined,
    new: view.isNew ? 1 : undefined,
    pre: view.pre ? (view.addPre ? 'new' : 1) : undefined,
  })
}

/** A node of the tree with what the tree draws of it: its children, and the checks of its whole subtree. */
export interface TreeLine {
  node: LibraryNode
  kids: TreeLine[]
  total: number
}

/** Return the tree as lines: the sections, each with its children under it, each carrying the checks of its subtree. */
export function treeOf(nodes: LibraryNode[]): TreeLine[] {
  const lines = new Map<number, TreeLine>(nodes.map((node) => [node.id, { node, kids: [], total: node.checks }]))
  const sections: TreeLine[] = []
  for (const line of lines.values()) {
    const parent = line.node.parent_id === null ? undefined : lines.get(line.node.parent_id)
    if (parent) parent.kids.push(line)
    else sections.push(line)
  }
  // the server lists a parent before its children, so the subtree totals are summed from the last line back
  for (const node of [...nodes].reverse()) {
    const parent = node.parent_id === null ? undefined : lines.get(node.parent_id)
    if (parent) parent.total += lines.get(node.id)!.total
  }
  return sections
}

/** Return the section a node belongs to: the node itself when it is one. */
export function sectionOf(nodes: LibraryNode[], id: number): LibraryNode | undefined {
  const byId = new Map(nodes.map((n) => [n.id, n]))
  let node = byId.get(id)
  while (node && node.parent_id !== null) node = byId.get(node.parent_id)
  return node
}

/** Return the branch of depth 1 a node stands under or is: a sub-branch's branch, a branch itself, a section has none. */
export function topBranchOf(nodes: LibraryNode[], id: number): LibraryNode | undefined {
  const byId = new Map(nodes.map((n) => [n.id, n]))
  let node = byId.get(id)
  while (node && node.depth > 1) node = byId.get(node.parent_id!)
  return node && node.depth === 1 ? node : undefined
}

/** Whether a line is open when the person never opened or folded it: the chosen place's section and all under it. */
export function openByDefault(nodes: LibraryNode[], place: number | null, id: number): boolean {
  if (place === null) return false
  const section = sectionOf(nodes, id)
  return section !== undefined && section.id === sectionOf(nodes, place)?.id
}

/** The folds the person made, by node id: true is open, false is folded. */
export type Folds = Record<number, boolean>

/** Return the key where a project's folds are kept in the browser. */
const foldsKey = (slug: string) => `libraryFolds.${slug}`

/** Return the folds the browser kept for a project: none when it kept nothing or something it cannot read. */
export function readFolds(slug: string): Folds {
  try {
    const kept: unknown = JSON.parse(readSaved(foldsKey(slug)) ?? '{}')
    return kept && typeof kept === 'object' && !Array.isArray(kept) ? (kept as Folds) : {}
  } catch {
    return {}
  }
}

/** Keep a project's folds in the browser. */
export function saveFolds(slug: string, folds: Folds) {
  save(foldsKey(slug), JSON.stringify(folds))
}
