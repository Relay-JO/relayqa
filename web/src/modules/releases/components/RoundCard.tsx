/**
 * A round's card (docs/design-system.md § 9.1): what it checks, how far it came, who holds it, and its acts.
 *
 * Closing opens in place with what it leaves; correcting its release, name and build and adding a product language open in
 * place on their facts. The acts a person may take come from the round's own `allowed_actions`, never from the frame.
 */
import { Fragment, useId, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'

import { useLanguage } from '../../../i18n/language'
import type { MessageKey } from '../../../i18n/en'
import { fmtDateTime } from '../../../lib/format'
import { pathOf } from '../../../lib/pages'
import { useProject } from '../../../lib/ProjectContext'
import { releasesPath, type ReleaseForm } from '../../../lib/releases'
import type { Release, Round } from '../../../lib/types'
import { useCommand } from '../../../lib/useCommand'
import { useLoad } from '../../../lib/useLoad'
import type { Origin } from '../../../lib/wayBack'
import { ActionMenu } from '../../../components/ActionMenu'
import { Icon } from '../../../components/Icon'
import type { MenuAct } from '../../../components/PopupMenu'
import { HolderChips } from './HolderChips'
import { OpenLink } from '../../../components/OpenLink'
import { RefusalNote } from '../../../components/RefusalNote'
import { RoundProgress } from './RoundProgress'
import { Select } from '../../../components/Select'

/** The words of each scope a round can have. */
const SCOPE_WORD: Record<Round['scope'], MessageKey> = { tree: 'rounds.scope.tree', nodes: 'rounds.scope.nodes', list: 'rounds.scope.list' }

/**
 * The question before a round is closed: what it leaves, each with its count, and the note that nothing is lost.
 *
 * The checks not checked ("unclear" among them), the blocked ones and the partial ones. This is the last chance before the
 * round stops taking results; the person decides, and nothing refuses.
 */
function CloseRoundForm({ round, onDone, onCancel }: { round: Round; onDone: () => void; onCancel: () => void }) {
  const { t } = useLanguage()
  const { api } = useProject()
  const { execute, sending, refusal } = useCommand()
  const { counts, partial_codes: partial } = round
  const left = [
    ['releases.leftNotChecked', counts.total - counts.tested - counts.blocked, ''],
    ['releases.leftBlocked', counts.blocked, ''],
    // the partial ones by code: the tester who closes the round can open each and finish it
    ['releases.leftPartial', partial.length, partial.join(t('common.listSep'))],
  ] as const
  const leaves = left.filter(([, n]) => n > 0)
  return (
    <div className="releases-form releases-close">
      <p><b>{t('releases.closeTitle', { n: round.number })}</b></p>
      {leaves.length > 0
        ? (
          <>
            <p className="small">{t('releases.leaves')}</p>
            <ul className="releases-left">{leaves.map(([key, n, codes]) => <li key={key}>{t(key, { n })}{codes && <>: <span className="code">{codes}</span></>}</li>)}</ul>
            <p className="small muted">{t('releases.closeNote')}</p>
          </>
        )
        : <p className="small">{t('releases.leavesNothing')}</p>}
      <RefusalNote message={refusal?.message} />
      <div className="releases-acts">
        <button type="button" className="btn sm primary" disabled={sending} onClick={() => void execute(() => api.closeRound(round.id), onDone)}>
          <Icon name="ti-lock" />{t('releases.closeIt')}
        </button>
        <button type="button" className="btn sm" onClick={onCancel}>{t('common.cancel')}</button>
      </div>
    </div>
  )
}

/** The form that corrects a running round's release, name and build: the release as a select of the open releases and "No release". */
function EditRoundForm({ round, releases, onDone, onCancel }: { round: Round; releases: Release[]; onDone: () => void; onCancel: () => void }) {
  const { t } = useLanguage()
  const { api } = useProject()
  const { execute, sending, refusal } = useCommand()
  const id = useId()
  const was = round.release ? String(round.release.id) : ''
  const [release, setRelease] = useState(was)
  const [name, setName] = useState(round.name ?? '')
  const [build, setBuild] = useState(round.build ?? '')
  const open = releases.filter((r) => r.status === 'open')
  // the round's own release stays in the list while it is released, so the field shows what the round has now
  const current = round.release && !open.some((r) => r.id === round.release?.id) ? [{ value: was, label: round.release.name }] : []

  /** Send the three fields as the form holds them; an empty name or build is none. */
  function submit(e: FormEvent) {
    e.preventDefault()
    void execute(() => api.updateRound(round.id, { release_id: release ? Number(release) : null, name: name.trim() || null, build: build.trim() || null }), onDone)
  }

  return (
    <form className="releases-form releases-edit" onSubmit={submit}>
      <p><b>{t('releases.editRoundTitle', { n: round.number })}</b></p>
      <div className="releases-fields">
        <div className="lb-f">
          <span className="field-label">{t('rounds.release')}</span>
          <Select label={t('rounds.release')} value={release} onChange={setRelease}
            options={[{ value: '', label: t('rounds.noRelease') }, ...current, ...open.map((r) => ({ value: String(r.id), label: r.name }))]} />
        </div>
        <div className="lb-f">
          <label className="field-label" htmlFor={`${id}-build`}>{t('rounds.col.build')}</label>
          <input id={`${id}-build`} className="field ltr" dir="ltr" autoFocus value={build} maxLength={40} autoComplete="off" onChange={(e) => setBuild(e.target.value)} />
        </div>
        <div className="lb-f wide">
          <label className="field-label" htmlFor={`${id}-name`}>{t('rounds.name')}</label>
          <input id={`${id}-name`} className="field" value={name} maxLength={80} autoComplete="off" onChange={(e) => setName(e.target.value)} />
        </div>
      </div>
      <RefusalNote message={refusal?.message} />
      <div className="releases-acts">
        <button type="submit" className="btn sm primary" disabled={sending}><Icon name="ti-device-floppy" />{t('common.save')}</button>
        <button type="button" className="btn sm" onClick={onCancel}>{t('common.cancel')}</button>
      </div>
    </form>
  )
}

/** A chip for each active product language the round lacks; one picked shows the counts before and after, and adds it. */
function AddLanguageField({ round, languages, onDone }: { round: Round; languages: { id: number; name: string }[]; onDone: () => void }) {
  const { t } = useLanguage()
  const { api, slug } = useProject()
  const { execute, sending, refusal } = useCommand()
  const [picked, setPicked] = useState<number | null>(null)
  const preview = useLoad('GET /api/p/{slug}/rounds/{round_id}/product-languages/{product_language_id}/preview',
    picked === null ? null : { path: { slug, round_id: round.id, product_language_id: picked } })
  // the previous language's figures stay in `preview.data` while the new ones load: only the ones for this language count
  const counted = picked !== null && preview.asked?.path.product_language_id === picked ? preview.data : null
  const name = languages.find((l) => l.id === picked)?.name ?? ''
  const lines = [['rounds.addLanguage.total', 'total'], ['rounds.addLanguage.tested', 'tested'], ['rounds.addLanguage.partial', 'partial']] as const
  return (
    <>
      <span className="chips releases-langs">
        {languages.map((l) => (
          <button key={l.id} type="button" className={`chip ${picked === l.id ? 'on' : ''}`} aria-pressed={picked === l.id} onClick={() => setPicked(l.id)}>
            <Icon name="ti-plus" /><bdi>{l.name}</bdi>
          </button>
        ))}
        <button type="button" className="btn sm ghost" aria-label={t('common.cancel')} onClick={onDone}><Icon name="ti-x" /></button>
      </span>
      {picked !== null && (
        <div className="releases-preview">
          <p className="small">{t('rounds.addLanguageEffect', { number: round.number, name })}</p>
          {counted && lines.map(([label, key]) => (
            <p key={key} className="small">{t('rounds.addLanguageCount', { label: t(label), before: counted.before[key], after: counted.after[key] })}</p>
          ))}
          <RefusalNote message={preview.error ?? refusal?.message} />
          <button type="button" className="btn sm primary" disabled={sending || !counted}
            onClick={() => void execute(() => api.addRoundLanguage(round.id, { product_language_id: picked }), onDone)}>{t('rounds.addLanguageSubmit')}</button>
        </div>
      )}
    </>
  )
}

/**
 * Who holds how many of a running round, and the way to its sections.
 *
 * A chip for each holder (the person themself as "You", the pool last) with the checks held, then a link to the page "Round's
 * sections" of this round, which any round has: the round is not entered first.
 */
function WithWhom({ round, origin }: { round: Round; origin: () => Origin }) {
  const { t } = useLanguage()
  const { slug } = useProject()

  return (
    <>
      <h3 className="releases-h">{t('releases.withWhom')}</h3>
      <div className="releases-held">
        <HolderChips holders={round.held} />
        <OpenLink className="small" to={pathOf('roundSections', { slug, id: round.id })} here={origin}>{t('releases.itsSections')}</OpenLink>
      </div>
    </>
  )
}

/**
 * Draw a round's card.
 *
 * @param releases - the project's releases, which the correction of a round chooses among.
 * @param form - the form open in the card: closing, correcting its release, name and build, or adding a product language.
 * @param origin - the getter `useHere` returns for the page, which the report's link carries as the way back.
 * @param go - opens a form of the card (null: closes it) or moves to a release's card.
 */
export function RoundCard({ round, releases, form, origin, go }: {
  round: Round
  releases: Release[]
  form: ReleaseForm | null
  origin: () => Origin
  go: (patch: { form?: ReleaseForm | null; card?: { kind: 'rel'; id: number } }) => void
}) {
  const { t, lang } = useLanguage()
  const { api, boot, slug } = useProject()
  const { execute, refusal } = useCommand()
  const running = round.status === 'running'
  const here = boot.round_in_view?.id === round.id
  const may = (action: Round['allowed_actions'][number]) => round.allowed_actions.includes(action)
  const missing = boot.product_languages.filter((l) => !round.product_languages.some((p) => p.id === l.id))
  const close = form === 'close' && running && may('close_round')

  const menu: MenuAct[] = running ? [
    ...(may('update_round') ? [{ icon: 'ti-edit', label: t('releases.editRound'), onSelect: () => go({ form: 'edit' }) }] : []),
    ...(may('add_round_language') && missing.length > 0 ? [{ icon: 'ti-language', label: t('releases.addLanguage'), onSelect: () => go({ form: 'lang' }) }] : []),
  ] : []

  return (
    <div className="releases-read">
      <div className="lc-rh">
        <span className="releases-num big">{round.number}</span>
        <h2>{t('rounds.roundN', { number: round.number })}</h2>
        <span className={`badge ${running ? 't-info' : 't-neutral'}`}>{t(running ? 'rounds.running' : 'rounds.closed')}</span>
        <span className="grow" />
        {running && (here
          ? <span className="badge t-info"><Icon name="ti-eye" />{t('releases.youAreIn')}</span>
          : <button type="button" className="btn sm primary" onClick={() => void execute(() => api.enterRound(round.id))}><Icon name="ti-login-2" />{t('releases.enterIt')}</button>)}
        <OpenLink className="btn sm" to={pathOf('roundReport', { slug, id: round.id })} here={origin}><Icon name="ti-report" />{t('releases.report')}</OpenLink>
        {running && may('close_round') && !close && (
          <button type="button" className="btn sm" onClick={() => go({ form: 'close' })}><Icon name="ti-lock" />{t('releases.closeIt')}</button>
        )}
        {menu.length > 0 && <ActionMenu icon="ti-dots" label={t('releases.more')} acts={menu} />}
      </div>
      <p className="lc-facts releases-title">{round.title.split(' · ').map((part, i) => <Fragment key={i}>{i > 0 && ' · '}<bdi>{part}</bdi></Fragment>)}</p>
      <RefusalNote message={refusal?.message} />
      {close && <CloseRoundForm round={round} onDone={() => go({ form: null })} onCancel={() => go({ form: null })} />}
      {form === 'edit' && running && may('update_round') && <EditRoundForm round={round} releases={releases} onDone={() => go({ form: null })} onCancel={() => go({ form: null })} />}

      <dl className="releases-facts">
        <div>
          <dt>{t('rounds.release')}</dt>
          <dd>
            {round.release
              ? <Link to={releasesPath(slug, { card: { kind: 'rel', id: round.release.id } })}>{round.release.name}</Link>
              : <span className="muted">{t('rounds.noRelease')}</span>}
          </dd>
        </div>
        <div><dt>{t('release.col.environment')}</dt><dd>{round.environment ? <bdi>{round.environment.name}</bdi> : <span className="muted">{t('release.noEnvironment')}</span>}</dd></div>
        <div><dt>{t('rounds.col.build')}</dt><dd>{round.build ? <bdi className="ltr">{round.build}</bdi> : '—'}</dd></div>
        <div><dt>{t('rounds.scope')}</dt><dd>{t(SCOPE_WORD[round.scope])}</dd></div>
        <div>
          <dt>{t('releases.productLanguages')}</dt>
          <dd>
            {form === 'lang' && running && may('add_round_language')
              ? <AddLanguageField round={round} languages={missing} onDone={() => go({ form: null })} />
              : round.product_languages.length > 0
                ? round.product_languages.map((l, i) => <span key={l.id}>{i > 0 && `${t('common.listSep').trim()} `}<bdi>{l.name}</bdi></span>)
                : <span className="muted">{t('rounds.noSpecificLanguage')}</span>}
          </dd>
        </div>
        <div><dt>{t('releases.startedBy')}</dt><dd><bdi>{round.started_by}</bdi> · {fmtDateTime(round.started_at, lang)}</dd></div>
      </dl>

      <h3 className="releases-h">{t('releases.progress')}</h3>
      <div className="releases-bar"><RoundProgress counts={round.counts} /></div>

      {running ? (
        <>
          {round.held.length > 0 && <WithWhom round={round} origin={origin} />}
          {!may('close_round') && <p className="small muted"><Icon name="ti-lock" /> {t('rounds.closeBy', { name: round.started_by })}</p>}
        </>
      ) : <p className="small muted">{t('releases.closedLine')}</p>}
    </div>
  )
}
