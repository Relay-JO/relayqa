/**
 * The round map's acts (docs/design-system.md § 9.2): the menu of a place and of a check, opened by a
 * right click, the context-menu key or Shift+F10, and the "⋯" of a place; the forms it opens, drawn in place on the map.
 *
 * A place's acts follow the sections page's rule (`partActs`) over the page's one read; a check's are the server's, read
 * with the tile's card when its menu opens. One form is open on the map at a time.
 */
import { createContext, useContext, useMemo, useRef, useState, type ReactNode } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

import { useLanguage } from '../i18n/language'
import { libraryPath } from '../lib/library'
import { notify } from '../lib/notify'
import { partActs } from '../lib/partActs'
import { useAllowed, useProject } from '../lib/ProjectContext'
import { useSession } from '../lib/SessionContext'
import type { CheckAt, PartIn, Round } from '../lib/types'
import { useCommand } from '../lib/useCommand'
import { openFrom, type OpenState, type Origin } from '../lib/wayBack'
import { ActionMenu } from './ActionMenu'
import { PopupMenu, useContextMenu, type LineHandlers, type MenuAct } from './PopupMenu'
import { AssignForm, GiveBackForm, TakeForm } from './PartForms'

/** Where a form the map's menu opened stands: under a section's head, under a branch's line, or under a row's tiles. */
export type FormAt = { at: 'section' | 'line' | 'tiles'; id: number }

/** The form open on the map: what it does, where it stands, the place's words, and what it acts on. */
interface MapForm { kind: 'assign' | 'take' | 'give-back'; where: FormAt; place: string; target: Pick<PartIn, 'node_id' | 'check_codes'>; checks: CheckAt[] }

/** A section or a branch as its menu needs it. */
export interface MapPlace { id: number; title: string; section: boolean; pool: number; mine: number }

/** A check's row as its menu needs it: the node its check lives in (a section's own checks: the section) and its name. */
export interface TileRow { node: number; formAt: number; branch: string }

/** Where the menu of a check opens, and what it offers. */
interface CheckMenuAt { x: number; y: number; heading: string; acts: MenuAct[]; opener: HTMLElement }

/**
 * What the map's parts ask of its acts. The same object for the map's life: a menu or a form that opens draws no row and
 * no tile again, as the hover card does not.
 */
interface MapActs {
  /** A place's menu, built from the page's read. */
  placeMenu: (place: MapPlace) => MenuAct[]
  /** The right click's and the keyboard's handlers of a place (`useContextMenu`). */
  bindPlace: (place: MapPlace) => LineHandlers
  /** Read a check's card, then open its menu at the point given. */
  openCheckMenu: (tile: HTMLElement, row: TileRow, x: number, y: number) => void
}

/** The form open on the map, which its `MapFormView`s alone read, and the round it acts in. */
interface MapFormState { form: MapForm | null; closeForm: () => void; round: Round | null }

const Ctx = createContext<MapActs | null>(null)
const FormCtx = createContext<MapFormState | null>(null)

/** Return the map's acts; only inside `MapActsProvider`. */
export function useMapActs(): MapActs {
  const acts = useContext(Ctx)
  if (!acts) throw new Error('useMapActs outside a round map')
  return acts
}

/**
 * Hold the map's acts, its open form and its menus, for the map drawn inside.
 *
 * @param round - the round in view; a place offers its acts in a running round alone.
 * @param startedById - the round's starter, who is offered no give back.
 * @param origin - the getter `useHere` returns for the page: the library's way back to the round.
 */
export function MapActsProvider({ round, startedById, origin, children }: {
  round: Round | null; startedById: number | null; origin: () => Origin; children: ReactNode
}) {
  const { api, slug } = useProject()
  const allowed = useAllowed()
  const { me } = useSession()
  const { t } = useLanguage()
  const navigate = useNavigate()
  const location = useLocation()
  const { execute } = useCommand()
  const { menu, bind } = useContextMenu()
  const [form, setForm] = useState<MapForm | null>(null)
  const [at, setAt] = useState<CheckMenuAt | null>(null)
  const edit: Pick<Exclude<MenuAct, 'rule'>, 'icon' | 'label'> = { icon: 'ti-edit', label: t('round.map.editInLibrary') }

  const placeMenu = (place: MapPlace): MenuAct[] => {
    const editAct: MenuAct = { ...edit, onSelect: () => navigate(libraryPath(slug, { place: place.id, pre: true, editPlace: true })) }
    if (round?.status !== 'running') return [editAct]
    const running = round
    const can = partActs({ assignable: running.allowed_actions.includes('assign_part'), mayTake: allowed('take_part'), starter: startedById === me?.id, pool: place.pool, mine: place.mine })
    const named = t(place.section ? 'parts.inSection' : 'parts.inBranch', { title: place.title })
    const where: FormAt = { at: place.section ? 'section' : 'line', id: place.id }
    const readThen = (kind: 'take' | 'give-back', held: 'pool' | 'mine') => {
      void api.sectionChecks(running.id, place.id, held)
        .then((checks) => setForm({ kind, where, place: named, target: { node_id: place.id }, checks }), (refused: Error) => notify.error(refused.message))
    }
    const acts: MenuAct[] = [
      ...(can.take ? [{ icon: 'ti-hand-grab', label: t('parts.takeThem'), onSelect: () => readThen('take', 'pool') }] : []),
      ...(can.giveBack ? [{ icon: 'ti-arrow-back-up', label: t('parts.giveBack'), onSelect: () => readThen('give-back', 'mine') }] : []),
      ...(can.assign ? [{ icon: 'ti-user-share', label: t('parts.assign'), onSelect: () => setForm({ kind: 'assign', where, place: named, target: { node_id: place.id }, checks: [] }) }] : []),
    ]
    return [...acts, ...(acts.length ? ['rule' as const] : []), editAct]
  }

  const openCheckMenu = (tile: HTMLElement, row: TileRow, x: number, y: number) => {
    const code = tile.dataset.code!
    // a refusal or a broken server is the client's own toast, as the card's read
    api.tileCard(code).then((facts) => {
      const where: FormAt = { at: 'tiles', id: row.formAt }
      const offers = (action: (typeof facts.allowed_actions)[number]) => facts.allowed_actions.includes(action)
      const acts: MenuAct[] = [
        ...(offers('take_part') && round ? [{
          icon: 'ti-hand-grab', label: t('check.takeIt'),
          // the map has no line for a refusal: it is the tool's toast
          onSelect: () => void execute(() => api.takePart(round.id, { check_code: code })).then((refused) => { if (refused) notify.error(refused.message) }),
        }] : []),
        ...(offers('give_back_part') ? [{ icon: 'ti-arrow-back-up', label: t('parts.giveBack'), onSelect: () => setForm({ kind: 'give-back', where, place: code, target: { check_codes: [code] }, checks: [{ code, branch: row.branch }] }) }] : []),
        ...(offers('assign_part') ? [{ icon: 'ti-user-share', label: t('parts.assign'), onSelect: () => setForm({ kind: 'assign', where, place: code, target: { check_codes: [code] }, checks: [] }) }] : []),
      ]
      setAt({
        x, y, heading: code, opener: tile,
        acts: [
          { icon: 'ti-arrow-up-right', label: t('round.map.openCheck'), onSelect: () => tile.click() }, 'rule',
          ...acts, ...(acts.length ? ['rule' as const] : []),
          { ...edit, onSelect: () => navigate(libraryPath(slug, { place: row.node, check: code, edit: true }), { state: openFrom(origin(), location.state as Partial<OpenState> | null, false) }) },
        ],
      })
    }, () => undefined)
  }

  // the acts read this render's round, person and handlers through `latest`, so the object the rows hold stays the same
  const latest = useRef({ placeMenu, openCheckMenu, bind })
  latest.current = { placeMenu, openCheckMenu, bind }
  const acts = useMemo<MapActs>(() => ({
    placeMenu: (place) => latest.current.placeMenu(place),
    bindPlace: (place) => latest.current.bind(() => ({ heading: place.title, acts: latest.current.placeMenu(place) })),
    openCheckMenu: (tile, row, x, y) => latest.current.openCheckMenu(tile, row, x, y),
  }), [])
  const formState = useMemo<MapFormState>(() => ({ form, closeForm: () => setForm(null), round }), [form, round])
  return (
    <Ctx.Provider value={acts}>
      <FormCtx.Provider value={formState}>
        {children}
        {menu}
        {at && <PopupMenu {...at} onClose={() => setAt(null)} />}
      </FormCtx.Provider>
    </Ctx.Provider>
  )
}

/** Draw the open form when it stands here; nothing otherwise. */
export function MapFormView({ where }: { where: FormAt }) {
  const state = useContext(FormCtx)
  if (!state) throw new Error('MapFormView outside a round map')
  const { form, closeForm, round } = state
  if (!form || !round || form.where.at !== where.at || form.where.id !== where.id) return null
  if (form.kind === 'assign') return <AssignForm place={form.place} round={round} target={form.target} onClose={closeForm} />
  if (form.kind === 'take') return <TakeForm place={form.place} round={round} checks={form.checks} onClose={closeForm} />
  return <GiveBackForm place={form.place} round={round} starter={round.started_by} checks={form.checks} onClose={closeForm} />
}

/** The "⋯" at the end of a section's head and a branch's row: the same menu as the right click's. */
export function MapMore({ place }: { place: MapPlace }) {
  const { t } = useLanguage()
  const { placeMenu } = useMapActs()
  return <ActionMenu className="map-more" icon="ti-dots" label={t('round.map.acts', { name: place.title })} acts={placeMenu(place)} />
}
