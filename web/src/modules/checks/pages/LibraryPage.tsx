/**
 * The library (docs/design-system.md § 9.1): where checks are written, outside any round.
 *
 * One read answers the tree, the checks of the place chosen, the types' coverage, the chosen check's text and the code a
 * new check would take. What is chosen lives in the address (`?place=&check=&lens=&type=&edit=&new=&pre=`), so a link names a
 * place, the way back from a check returns to it, and a reload keeps a check in edit or a place's prerequisites open; each
 * place chosen is an address of its own and so a read of its own. The type lit and the lens change the drawing alone. The
 * check's card reads, edits, or writes a new check where it stands (`CheckCard`), or holds the place's prerequisites
 * (`PrerequisitesPanel`, `pre=1`), whose read adds the place's panel.
 */
import { useState } from 'react'
import { useLocation, useNavigate, useSearchParams } from 'react-router-dom'

import { CheckCard } from '../components/CheckCard'
import { CoverageLens } from '../components/CoverageLens'
import { Icon } from '../../../components/Icon'
import type { LineMenu, MenuAct } from '../../../components/PopupMenu'
import { useContextMenu } from '../../../components/PopupMenu'
import { useLayout } from '../../../components/Layout'
import { LibrarySearch } from '../components/LibrarySearch'
import { LibraryTree } from '../components/LibraryTree'
import { PlaceChecks } from '../components/PlaceChecks'
import { PrerequisitesPanel } from '../components/PrerequisitesPanel'
import { useLanguage } from '../../../i18n/language'
import { joinedWords, libraryPath, readFolds, saveFolds, viewOf, type Folds, type LibraryView } from '../../../lib/library'
import { notify } from '../../../lib/notify'
import { pathOf } from '../../../lib/pages'
import { useProject } from '../../../lib/ProjectContext'
import type { CheckDetail, Crumb, LibraryNode } from '../../../lib/types'
import { useCommand } from '../../../lib/useCommand'
import { useLoad } from '../../../lib/useLoad'
import { useWayBack, type OpenState } from '../../../lib/wayBack'

/** The library page. */
export function LibraryPage() {
  const { api, slug, boot } = useProject()
  const { t, tn } = useLanguage()
  const { openNodeModal } = useLayout()
  const navigate = useNavigate()
  const location = useLocation()
  const [params] = useSearchParams()
  const view = viewOf(params)
  const { data, error } = useLoad('GET /api/p/{slug}/library',
    { path: { slug }, query: { place: view.place ?? undefined, check: view.check ?? undefined, pre: view.pre || undefined } })
  const [folds, setFolds] = useState<Folds>(() => readFolds(slug))
  const { menu, bind } = useContextMenu()
  const { execute } = useCommand()

  /** Move to another choice, in the address; the lit type and the lens replace the entry, a place or a check adds one. */
  const go = (patch: Partial<LibraryView>, replace = false) =>
    navigate(libraryPath(slug, { ...view, edit: false, isNew: false, addPre: false, editPlace: false, ...patch }), { replace, state: replace ? location.state : undefined })
  // choosing the root opens its prerequisites, the one thing it holds; any other place opens its checks
  const choose = (id: number | null) => go({ place: id, check: null, type: null, pre: id === null })
  /** Open a place's prerequisites (null: the project's), with the add fields open or the place's words as fields when asked. */
  const openPre = (id: number | null, ask: Partial<LibraryView> = {}) => go({ place: id, check: null, type: null, pre: true, ...ask })
  const fold = (id: number, open: boolean) => {
    const next = { ...folds, [id]: open }
    setFolds(next)
    saveFolds(slug, next)
  }

  const nodes = data?.nodes ?? []
  const byId = new Map(nodes.map((n) => [n.id, n]))
  const place = view.place === null ? null : byId.get(view.place) ?? null
  const parent = place?.parent_id == null ? null : byId.get(place.parent_id) ?? null
  const loading = data !== null && data.place !== view.place
  const hasBranches = place !== null && nodes.some((n) => n.parent_id === place.id)
  const sections = nodes.filter((n) => n.depth === 0).length
  const total = nodes.reduce((n, node) => n + node.checks, 0)

  const newCheckIn = (nodeId: number) => navigate(libraryPath(slug, { place: nodeId, isNew: true }))
  const sayJoined = ({ joined }: Pick<CheckDetail, 'joined'>) => { if (joined.length > 0) notify.success(joinedWords(joined, t)) }
  const toggleNode = (node: LibraryNode) => void execute(() => api.setNodeActive(node.id, !node.is_active), sayJoined)
  const toggleCheck = (code: string, active: boolean) => void execute(() => api.setCheckActive(code, !active), sayJoined)
  const copyCode = (code: string) => {
    void navigator.clipboard?.writeText(code)
    notify.success(t('library.copied', { code }))
  }

  /** What a node offers where it stands: the same acts as the tree's "+" and the place's "⋯" (the root: a new section). */
  const nodeActs = (node: LibraryNode): MenuAct[] => [
    { icon: 'ti-edit', label: t('common.edit'), onSelect: () => openPre(node.id, { editPlace: true }) },
    { icon: node.is_active ? 'ti-archive' : 'ti-archive-off', label: t(node.is_active ? 'common.disable' : 'common.enable'), onSelect: () => toggleNode(node) },
  ]
  /** The two acts for a place's prerequisites, which every place has, the root too. */
  const preActs = (id: number | null): MenuAct[] => [
    { icon: 'ti-list-check', label: t('library.ctx.newPrerequisite'), onSelect: () => openPre(id, { addPre: true }) },
    { icon: 'ti-list-check', label: t('library.ctx.itsPrerequisites'), onSelect: () => openPre(id) },
  ]
  const nodeMenu = (node: LibraryNode | null): LineMenu => {
    if (node === null) {
      return {
        heading: boot.project.name,
        acts: [...preActs(null), 'rule', { icon: 'ti-folder-plus', label: t('library.addSection'), onSelect: () => openNodeModal({ kind: 'create', parentId: null }) }],
      }
    }
    // a sub-branch is the last level: nothing goes under it but checks
    const under: MenuAct[] = node.depth === 2 ? [] : [{
      icon: 'ti-git-branch', label: node.depth === 0 ? t('library.addBranch', { section: node.title }) : t('library.addSubBranch', { branch: node.title }),
      onSelect: () => openNodeModal({ kind: 'create', parentId: node.id }),
    }]
    return {
      heading: node.title,
      acts: [{ icon: 'ti-plus', label: t('library.ctx.newCheck'), onSelect: () => newCheckIn(node.id) }, ...under, 'rule', ...preActs(node.id), 'rule', ...nodeActs(node)],
    }
  }
  const checkMenu = (code: string): LineMenu => {
    const line = data?.checks.find((c) => c.code === code)
    return {
      heading: code,
      acts: [
        { icon: 'ti-edit', label: t('common.edit'), onSelect: () => navigate(libraryPath(slug, { place: place?.id ?? null, check: code, edit: true })) },
        { icon: 'ti-copy', label: t('library.ctx.copyCode'), onSelect: () => copyCode(code) },
        ...(place ? [{ icon: 'ti-plus', label: t('library.ctx.newCheck'), onSelect: () => newCheckIn(place.id) }] : []),
        'rule',
        { icon: 'ti-history', label: t('library.ctx.versions'), onSelect: () => navigate(pathOf('check', { slug, code })) },
        { icon: line?.is_active === false ? 'ti-archive-off' : 'ti-archive', label: t(line?.is_active === false ? 'common.enable' : 'common.disable'),
          onSelect: () => toggleCheck(code, line?.is_active !== false) },
      ],
    }
  }

  const empty = data !== null && nodes.length === 0
  // the card holds the place's prerequisites once their read has come back for this place
  const panel = data && !loading && data.panel && (data.panel.node?.id ?? null) === view.place ? data.panel : null
  const open = data && !loading && !view.pre ? data.check : null
  const openLine = open ? data!.checks.find((c) => c.code === open.code) : undefined
  // the card writes a new check where a place is chosen, with the type of the address when the catalog has it
  const writing = view.isNew && place !== null && !loading
  const editing = writing || (view.edit && open !== null)
  const newType = boot.lookups.check_types.some((c) => c.code === view.type) ? view.type : null

  // a check of a round sent the person here to edit it: saving, cancelling or Esc return to it, whose own way back stays
  const stack = (location.state as Partial<OpenState> | null)?.from ?? []
  const way = useWayBack({ to: libraryPath(slug, view), label: view.check ?? '', icon: 'ti-books', scroll: 0 }, view.check ?? '')
  const cameFrom = view.edit && stack.length > 0 ? way.back : null

  /** The person is done with the card: back to the check they came from, or to the check (new, or as it was) in the library. */
  const done = (saved: CheckDetail | null) => {
    if (cameFrom) way.goBack()
    else if (saved && view.isNew) navigate(libraryPath(slug, { place: place!.id, check: saved.code }), { replace: true })
    else go({ check: saved?.code ?? view.check }, true)
  }
  const crumbs: Crumb[] = []
  for (let n: LibraryNode | null = place; n; n = n.parent_id === null ? null : byId.get(n.parent_id) ?? null) crumbs.unshift({ id: n.id, title: n.title })

  return (
    <div className="library-page">
      <div className="page-head">
        <div className="grow">
          <h1>{t('nav.library')}</h1>
          {data && <p className="sub">{t('library.line', { project: `⁨${boot.project.name}⁩`, sections: tn('count.sections', sections), checks: tn('count.checks', total) })}</p>}
        </div>
        {data && !empty && (
          <>
            <LibrarySearch />
            <button type="button" className={`btn library-lens ${view.coverage ? 'on' : ''}`} aria-pressed={view.coverage}
              onClick={() => go({ coverage: !view.coverage }, true)}>
              <Icon name="ti-table" />{t('library.coverage')}
            </button>
          </>
        )}
      </div>
      {error && <div className="error-box">{error}</div>}
      {!data && !error && <div className="loading">{t('common.loading')}</div>}
      {empty && (
        <div className="card project-none">
          <Icon name="ti-books" /><b>{t('nodes.empty')}</b>
          <span>{t('nodes.emptyHint')}</span>
          <button type="button" className="btn primary mt-sm" onClick={() => openNodeModal({ kind: 'create', parentId: null })}>
            <Icon name="ti-folder-plus" />{t('tree.newSection')}
          </button>
        </div>
      )}
      {data && !empty && view.coverage && <CoverageLens data={data} />}
      {data && !empty && !view.coverage && cameFrom && (
        <div className="lb-back">
          <Icon name="ti-arrow-right" />
          <span className="grow">{t('library.cameFrom', { code: cameFrom.label })}</span>
        </div>
      )}
      {data && !empty && !view.coverage && (
        <div className="library-grid">
          <section className="library-card library-cols" aria-label={t('library.treeLabel')}>
            <div className="library-pane">
              <LibraryTree nodes={nodes} place={view.place} folds={folds} onChoose={choose} onFold={fold} bind={bind} menuOf={nodeMenu}
                onAdd={(parentId) => openNodeModal({ kind: 'create', parentId })} onPre={openPre} rootPrerequisites={data.root_prerequisites} />
            </div>
            <div className="library-pane">
              <PlaceChecks data={data} place={place} parent={parent} loading={loading} chosen={writing || view.pre ? null : open?.code ?? view.check}
                pre={view.pre} onPre={() => (view.pre ? go({ pre: false }) : openPre(place?.id ?? null))}
                view={view.isNew ? { ...view, type: null } : view}
                hasBranches={hasBranches} bind={bind} menuOf={checkMenu}
                placeMenu={place ? nodeActs(place) : []} onType={(type) => go({ type }, true)}
                onNewBranch={() => place && openNodeModal({ kind: 'create', parentId: place.id })} />
            </div>
          </section>
          <section className={`library-card library-detail ${view.pre ? 'pre' : open || writing ? 'open' : ''}`}>
            {view.pre ? (
              panel
                ? <PrerequisitesPanel key={view.place ?? 'project'} panel={panel} nodes={nodes} adding={view.addPre} editing={view.editPlace && panel.node !== null}
                    onEditing={(on) => go({ pre: true, editPlace: on }, true)} onAdded={() => go({ pre: true }, true)} onClose={() => go({ pre: false })} />
                : <div className="loading">{t('common.loading')}</div>
            ) : writing ? (
              <CheckCard key="new" check={null} crumbs={crumbs} placeId={place!.id} nextCode={data.next_code ?? null} editing newType={newType}
                menu={[]} onEdit={() => undefined} onDone={done} />
            ) : open ? (
              <CheckCard key={open.code} check={open} line={openLine} crumbs={open.crumbs} placeId={open.node_id} nextCode={null}
                editing={editing} newType={null} onEdit={() => go({ check: open.code, edit: true }, true)} onDone={done} menu={[
                  { icon: 'ti-copy', label: t('library.ctx.copyCode'), onSelect: () => copyCode(open.code) },
                  { icon: 'ti-history', label: t('library.ctx.versions'), onSelect: () => navigate(pathOf('check', { slug, code: open.code })) },
                  { icon: open.is_active ? 'ti-archive' : 'ti-archive-off', label: t(open.is_active ? 'common.disable' : 'common.enable'),
                    onSelect: () => toggleCheck(open.code, open.is_active) },
                ]} />
            ) : (
              <div className="lc-empty big">
                <Icon name={place ? 'ti-checklist' : 'ti-folder-root'} />
                <b>{place === null ? t('library.choose') : hasBranches && place.depth === 0 ? t('library.chooseBranch', { section: place.title })
                  : place.depth > 0 ? t('library.writeFirst', { place: place.title }) : t('library.choose')}</b>
                {place && place.depth > 0 && !loading && (
                  <button type="button" className="btn primary" onClick={() => newCheckIn(place.id)}><Icon name="ti-plus" />{t('library.check')}</button>
                )}
              </div>
            )}
          </section>
        </div>
      )}
      {menu}
    </div>
  )
}
