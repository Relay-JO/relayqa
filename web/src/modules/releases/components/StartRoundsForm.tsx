/**
 * The form that starts rounds, in the releases' card (docs/design-system.md § 9.1).
 *
 * One start makes a round for each environment chosen, all or none: the release, the build, the scope, the name and the note
 * are the same for every one of them. A project with no environments starts one round with none, and the form does not show
 * the field. An owner adds an environment on the fly. A duplicate of a running round is refused in the form, with the way into it.
 */
import { useEffect, useId, useState, type CSSProperties, type FormEvent } from 'react'

import type { MessageKey } from '../../../i18n/en'
import { useLanguage } from '../../../i18n/language'
import { isolated } from '../../../lib/format'
import { useAllowed, useProject } from '../../../lib/ProjectContext'
import { newestOpen, type ReleasesView } from '../../../lib/releases'
import type { Release, Round, RoundCreate, RoundScopeIn, SearchHit } from '../../../lib/types'
import { useCommand } from '../../../lib/useCommand'
import { Callout } from '../../../components/AuthShell'
import { Icon } from '../../../components/Icon'
import { RefusalNote } from '../../../components/RefusalNote'
import { SegmentedSwitch } from '../../../components/SegmentedSwitch'
import { Select } from '../../../components/Select'
import { TagList } from './TagList'

/** The pause after the last keystroke before the search for checks runs, in milliseconds. */
const SEARCH_DELAY_MS = 250

/** What a round checks: the whole tree, sections and branches, or picked checks. */
type ScopeKind = NonNullable<RoundScopeIn['kind']>

/** The words of each scope on the switch, in the order the switch draws them. */
const SCOPE_LABEL: Record<ScopeKind, MessageKey> = { tree: 'rounds.scope.tree', nodes: 'rounds.scope.nodes', list: 'rounds.scope.list' }

/** The `t()` function, as the helper outside the component takes it. */
type T = ReturnType<typeof useLanguage>['t']

/**
 * Return the title a round with no name would take, in the server's order and words (`rounds.round_title`).
 *
 * The release, the environment and the scope's kind, joined by " · "; a whole tree with neither release nor environment
 * is "Round {number}".
 *
 * @param count - the sections and branches, or the checks, picked.
 * @param nextNumber - the number the next round takes.
 */
function exampleTitle(t: T, parts: { release?: string; environment?: string; kind: ScopeKind; count: number }, nextNumber: number): string {
  if (parts.kind === 'tree' && !parts.release && !parts.environment) return t('rounds.roundN', { number: nextNumber })
  const scope = parts.kind === 'tree' ? t('rounds.scope.tree') : t(parts.kind === 'nodes' ? 'rounds.scopeTitle.nodes' : 'rounds.scopeTitle.list', { n: parts.count })
  return [parts.release, parts.environment, scope].filter(Boolean).join(' · ')
}

/** The picker under the scope: the tree with a box per section and branch, or a search whose checks join as chips above its results. */
function ScopePicker({ kind, nodeIds, onNodeIds, codes, onCodes }: {
  kind: ScopeKind
  nodeIds: number[]
  onNodeIds: (ids: number[]) => void
  codes: string[]
  onCodes: (codes: string[]) => void
}) {
  const { t } = useLanguage()
  const { api, boot } = useProject()
  const [q, setQ] = useState('')
  const [hits, setHits] = useState<SearchHit[] | null>(null)

  useEffect(() => {
    if (kind !== 'list' || !q.trim()) {
      setHits(null)
      return
    }
    // an answer that comes back after the text changed again is dropped, so a slow old search never covers a newer one
    let current = true
    const timer = setTimeout(() => {
      api.search(q).then((found) => { if (current) setHits(found.checks) }, () => { if (current) setHits([]) })
    }, SEARCH_DELAY_MS)
    return () => {
      current = false
      clearTimeout(timer)
    }
  }, [kind, q, api])

  if (kind === 'nodes') {
    return (
      <div className="releases-picker" role="group" aria-label={t('rounds.pickNodes')}>
        {boot.tree.filter((n) => n.is_active).map((n) => (
          <label key={n.id} className="releases-node" style={{ '--depth': n.depth } as CSSProperties}>
            <input type="checkbox" checked={nodeIds.includes(n.id)}
              onChange={() => onNodeIds(nodeIds.includes(n.id) ? nodeIds.filter((id) => id !== n.id) : [...nodeIds, n.id])} />
            <Icon name={['ti-folder', 'ti-git-branch', 'ti-corner-down-left'][Math.min(n.depth, 2)]} />
            <span className="grow"><bdi>{n.title}</bdi></span>
            <small>{n.counts.total}</small>
          </label>
        ))}
      </div>
    )
  }
  if (kind === 'list') {
    return (
      <>
        <input className="field" value={q} placeholder={t('tree.search')} aria-label={t('rounds.checksFound')} onChange={(e) => setQ(e.target.value)}
          // Enter ends a word in a search field, not the form
          onKeyDown={(e) => e.key === 'Enter' && e.preventDefault()} />
        <TagList label={t('rounds.chosenChecks')} tags={codes.map((c) => ({ key: c, label: c, code: true }))} onRemove={(c) => onCodes(codes.filter((x) => x !== c))} />
        {hits && (
          <div className="releases-picker" role="group" aria-label={t('rounds.checksFound')}>
            {hits.length === 0 && <div className="empty">{t('tree.noResults')}</div>}
            {hits.map((h) => (
              <button key={h.code} type="button" className="releases-found" onClick={() => !codes.includes(h.code) && onCodes([...codes, h.code])}>
                <span className="code">{h.code}</span><span className="grow"><bdi>{h.element}</bdi></span>
                <Icon name={codes.includes(h.code) ? 'ti-check' : 'ti-plus'} />
              </button>
            ))}
          </div>
        )}
      </>
    )
  }
  return null
}

/**
 * The project's environments as boxes, and for an owner the "+ Environment" that adds one in its place.
 *
 * @param chosen - the ids ticked, in the order they were chosen.
 */
function Environments({ chosen, onChange }: { chosen: string[]; onChange: (chosen: string[]) => void }) {
  const { t } = useLanguage()
  const { api, boot } = useProject()
  const mayAdd = useAllowed()('add_environment')
  const { execute, refusal, setRefusal } = useCommand()
  const [adding, setAdding] = useState(false)
  const [name, setName] = useState('')
  const [note, setNote] = useState('')

  /** Leave the field that adds an environment, with nothing typed. */
  const stop = () => { setAdding(false); setName(''); setNote(''); setRefusal(null) }

  /** Add the environment typed to the project and tick it; a name the project has is only ticked. */
  function add() {
    const typed = name.trim()
    if (!typed) return setNote(t('releases.envName'))
    const had = boot.environments.find((e) => e.name.localeCompare(typed, undefined, { sensitivity: 'base' }) === 0)
    if (had) {
      if (!chosen.includes(String(had.id))) onChange([...chosen, String(had.id)])
      return stop()
    }
    void execute(() => api.addEnvironment({ name: typed }), (added) => { onChange([...chosen, String(added.id)]); stop() })
  }

  return (
    <div className="lb-f wide">
      <div className="releases-lh">
        <span className="field-label req">{t('rounds.environments')}</span>
        {mayAdd && !adding && <button type="button" className="btn sm ghost releases-addenv" onClick={() => setAdding(true)}><Icon name="ti-plus" />{t('releases.addEnv')}</button>}
        {mayAdd && adding && (
          <span className="releases-envadd">
            <input className={`field ${note || refusal ? 'bad' : ''}`} autoFocus value={name} placeholder="iPad" aria-label={t('releases.envName')} autoComplete="off"
              onChange={(e) => { setName(e.target.value); setNote('') }}
              onKeyDown={(e) => {
                if (e.key === 'Enter') { e.preventDefault(); add() }
                // Esc leaves the field alone, not the form around it
                if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); stop() }
              }} />
            <button type="button" className="btn sm primary" onClick={add}><Icon name="ti-plus" />{t('releases.addIt')}</button>
            <button type="button" className="btn sm ghost" aria-label={t('common.cancel')} onClick={stop}><Icon name="ti-x" /></button>
          </span>
        )}
      </div>
      <div className="chips releases-envs" role="group" aria-label={t('rounds.environments')}>
        {boot.environments.map((e) => {
          const on = chosen.includes(String(e.id))
          return (
            <label key={e.id} className={`chip releases-check ${on ? 'on' : ''}`}>
              <input type="checkbox" checked={on} onChange={() => onChange(on ? chosen.filter((id) => id !== String(e.id)) : [...chosen, String(e.id)])} />
              <bdi>{e.name}</bdi>
            </label>
          )
        })}
      </div>
      <RefusalNote message={note || refusal?.message} />
      <span className="hint-line">{t('releases.envHint')}</span>
    </div>
  )
}

/**
 * The form.
 *
 * @param releases - the project's releases, of which the open ones are offered.
 * @param newestNumber - the number of the project's newest round, which the next one follows.
 * @param view - the address: what the form starts with (the release, the environment, the scope and the sections).
 * @param onStarted - called with the rounds started.
 * @param onEntered - called after the round a refusal names was entered.
 *
 * Its "Start" stands at the head's end, as a release's "Save" (design-system.md § 5.3).
 */
export function StartRoundsForm({ releases, newestNumber, view, onStarted, onEntered, onCancel }: {
  releases: Release[]
  newestNumber: number | null
  view: ReleasesView
  onStarted: (started: Round[]) => void
  onEntered: () => void
  onCancel: () => void
}) {
  const { t, tn } = useLanguage()
  const { api, boot } = useProject()
  const { execute, sending, refusal } = useCommand()
  const open = releases.filter((r) => r.status === 'open').sort((a, b) => b.id - a.id)
  const [releaseId, setReleaseId] = useState(view.release === 'none' ? '' : view.release ?? String(newestOpen(releases)?.id ?? ''))
  const [build, setBuild] = useState('')
  const [environmentIds, setEnvironmentIds] = useState<string[]>(view.environment ? [view.environment] : [])
  const [kind, setKind] = useState<ScopeKind>(view.scope ?? (view.nodes.length ? 'nodes' : 'tree'))
  const [nodeIds, setNodeIds] = useState<number[]>(view.nodes)
  const [codes, setCodes] = useState<string[]>([])
  const [name, setName] = useState('')
  const [note, setNote] = useState('')
  const id = useId()

  const chosen = open.find((r) => String(r.id) === releaseId)
  const environments = boot.environments
  const nextNumber = (newestNumber ?? 0) + 1
  const example = exampleTitle(t, {
    release: chosen?.name, environment: environments.find((e) => String(e.id) === environmentIds[0])?.name ?? environments[0]?.name,
    kind, count: kind === 'nodes' ? nodeIds.length : codes.length,
  }, nextNumber)
  const empty = (kind === 'nodes' && nodeIds.length === 0) || (kind === 'list' && codes.length === 0)

  /** Send one request that starts a round for each environment chosen. */
  function submit(e: FormEvent) {
    e.preventDefault()
    const body: RoundCreate = {
      name: name.trim() || null, build: build.trim() || null, note: note || null, release_id: releaseId ? Number(releaseId) : null,
      environment_ids: environmentIds.map(Number),
      scope: { kind, node_ids: kind === 'nodes' ? nodeIds : [], check_codes: kind === 'list' ? codes : [] },
    }
    void execute(() => api.startRounds(body), onStarted)
  }

  const overlap = refusal?.code === 'ROUND_OVERLAPS' ? refusal : null

  return (
    <form className="releases-new" onSubmit={submit}>
      <div className="lc-rh">
        <Icon name="ti-player-play" />
        <h2>{t('rounds.new')}</h2>
        <span className="grow" />
        <button type="button" className="btn sm" onClick={onCancel}>{t('common.cancel')}</button>
        <button type="submit" className="btn sm primary" disabled={sending || empty}><Icon name="ti-player-play" />{t('rounds.begin')}</button>
      </div>
      {overlap && (
        <Callout tone="warning">
          <span className="releases-clash">
            <span className="grow">{t('releases.clash', {
              n: String(overlap.params.number), environment: isolated(String(overlap.params.environment)), build: isolated(String(overlap.params.build)) })}</span>
            <button type="button" className="btn sm" disabled={sending}
              onClick={() => void execute(() => api.enterRound(Number(overlap.params.round_id)), onEntered)}>
              {t('releases.enterRound', { n: String(overlap.params.number) })}
            </button>
          </span>
        </Callout>
      )}
      <div className="releases-fields">
        <div className="lb-f">
          <span className="field-label">{t('rounds.release')}</span>
          <Select label={t('rounds.release')} value={releaseId} onChange={setReleaseId}
            options={[...open.map((r) => ({ value: String(r.id), label: r.name })), { value: '', label: t('rounds.noRelease') }]} />
          <span className="hint-line">{t('releases.newestFirst')}</span>
          {chosen?.verdict && <span className="hint-line">{t('releases.dropsVerdict', { name: isolated(chosen.name) })}</span>}
        </div>
        <div className="lb-f">
          <label className="field-label" htmlFor={`${id}-build`}>{t('rounds.col.build')}</label>
          <input id={`${id}-build`} className="field ltr" dir="ltr" autoFocus value={build} placeholder="563605aa" maxLength={40} autoComplete="off" onChange={(e) => setBuild(e.target.value)} />
          <span className="hint-line">{t('releases.buildHint')}</span>
        </div>
        {environments.length > 0 && <Environments chosen={environmentIds} onChange={setEnvironmentIds} />}
        <div className="lb-f wide">
          <span className="field-label">{t('rounds.scope')}</span>
          <SegmentedSwitch label={t('rounds.scope')} value={kind} onChange={setKind}
            options={(Object.keys(SCOPE_LABEL) as ScopeKind[]).map((k) => ({ value: k, label: t(SCOPE_LABEL[k]) }))} />
          <ScopePicker kind={kind} nodeIds={nodeIds} onNodeIds={setNodeIds} codes={codes} onCodes={setCodes} />
          {kind === 'list' && <span className="hint-line">{t('releases.scopeListHint')}</span>}
          {kind === 'nodes' && <span className="hint-line">{t('releases.scopeNodesHint')}</span>}
        </div>
        <div className="lb-f wide">
          <label className="field-label" htmlFor={`${id}-name`}>{t('rounds.name')}</label>
          <input id={`${id}-name`} className="field" value={name} maxLength={80} autoComplete="off" onChange={(e) => setName(e.target.value)} />
          <span className="hint-line">
            {kind !== 'tree' && `${t('rounds.namePartial')} `}{t('rounds.nameTree', { example })}
            {environments.length > 0 && ` ${t('rounds.nameEnvironment')}`}
          </span>
        </div>
        <div className="lb-f wide">
          <label className="field-label" htmlFor={`${id}-note`}>{t('common.note')}</label>
          <textarea id={`${id}-note`} value={note} rows={2} maxLength={2000} onChange={(e) => setNote(e.target.value)} />
        </div>
      </div>
      <div className="hint-line">{tn('rounds.willStart', Math.max(1, environmentIds.length))}</div>
      {!overlap && <RefusalNote message={refusal?.message} />}
    </form>
  )
}
