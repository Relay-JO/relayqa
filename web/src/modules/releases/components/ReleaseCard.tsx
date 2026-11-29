/**
 * A release's card (docs/design-system.md § 9.1): its facts, the latest round in each environment, the open tickets found in
 * its rounds and, for an open release, the open tickets of the released releases; then the readiness verdict, given and
 * changed in place, and "Mark it released", confirmed in place.
 *
 * Everything it shows comes in the releases' one read. An owner's forms open where the words stand (`form` in the address).
 */
import { useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'

import { useLanguage } from '../../../i18n/language'
import { fmtDate, fmtDateTime, isolated, joinNames } from '../../../lib/format'
import { pathOf } from '../../../lib/pages'
import { useAllowed, useProject } from '../../../lib/ProjectContext'
import { coverageOf } from '../lib/releaseCoverage'
import { releasesPath, type ReleaseForm as FormName } from '../../../lib/releases'
import type { ReleasePage, Round } from '../../../lib/types'
import type { Origin } from '../../../lib/wayBack'
import { StatusBadge, VerdictBadge } from '../../../components/Badge'
import { DataTable } from '../../../components/DataTable'
import { Icon } from '../../../components/Icon'
import { KindIcon } from '../../../components/KindMark'
import { OpenLink } from '../../../components/OpenLink'
import { ProgressBar } from '../../../components/ProgressBar'
import { ReleaseForm, ReleasedConfirm, VerdictForm } from './ReleaseForms'

/** A row of an open ticket: its kind, code and title, and its status; `from` names the release it was found in. */
function TicketRow({ ticket, from, origin }: { ticket: ReleasePage['open_tickets'][number]; from?: string; origin: () => Origin }) {
  const { slug } = useProject()
  const { t } = useLanguage()
  return (
    <OpenLink to={pathOf('ticket', { slug, code: ticket.code })} here={origin} className="releases-ticket">
      <KindIcon kind={ticket.kind} />
      <span className="code">{ticket.code}</span>
      <span className="grow"><bdi>{ticket.title}</bdi>{from && <small>{t('releases.foundIn', { release: isolated(from) })}</small>}</span>
      <StatusBadge status={ticket.status} reason={ticket.close_reason} />
    </OpenLink>
  )
}

/** A tile of the release's coverage: its name, its number, and what it counts; the number takes its tone only above 0. */
function CoverageTile({ label, value, tone, children }: { label: ReactNode; value: number; tone: 'warning' | 'danger'; children: ReactNode }) {
  return <div className="release-tile"><small>{label}</small><b className={value ? `tone-text t-${tone}` : undefined}>{value}</b> <span>{children}</span></div>
}

/**
 * A heading that folds the list under it, with its count; it opens folded, so the card keeps the facts and the verdict in
 * view.
 *
 * @param icon - the icon class that stands before the title, when it has one.
 */
function TicketsFold({ heading, count, icon, children }: { heading: string; count: number; icon?: string; children: ReactNode }) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <h3 className="releases-h">
        <button type="button" className="releases-fold" aria-expanded={open} onClick={() => setOpen(!open)}>
          <Icon name={open ? 'ti-chevron-up' : 'ti-chevron-down'} />
          {icon && <Icon name={icon} />}
          {heading} <b>{count}</b>
        </button>
      </h3>
      {open && children}
    </>
  )
}

/**
 * The readiness verdict's box: what was said, and an owner's acts.
 *
 * @param rounds - the project's rounds, of which the release's running ones name what stops "released".
 * @param go - opens or closes a form of the card.
 */
function VerdictBox({ page, rounds, form, go }: { page: ReleasePage; rounds: Round[]; form: FormName | null; go: (form: FormName | null) => void }) {
  const { t, tn, lang } = useLanguage()
  const allowed = useAllowed()
  const { release, verdict, dropped_verdict: dropped, release_blockers: blockers } = page
  const released = release.status === 'released'
  const running = rounds.filter((r) => r.release?.id === release.id && r.status === 'running').map((r) => r.number).sort((a, b) => a - b)
  const reasons = [
    blockers.includes('round_running') && running.length ? tn('releases.whyRunning', running.length, { numbers: joinNames(running.map(String), lang) }) : null,
    blockers.includes('not_ready') ? t('releases.whyNoReady') : null,
  ].filter((reason): reason is string => reason !== null)
  const mayGive = allowed('give_verdict') && !released
  const mayRelease = allowed('mark_released') && !released

  const said = verdict
    ? (
      <p className="small">
        {verdict.verdict === 'ready'
          ? t('releases.saidReady', { name: verdict.given.by, date: fmtDateTime(verdict.given.at, lang) })
          : t('releases.saidNotReady', { reason: verdict.reason ?? '', name: verdict.given.by, date: fmtDateTime(verdict.given.at, lang) })}
      </p>
    )
    : dropped && page.dropped_by_round !== null
      ? (
        <p className="small muted">
          {t('release.verdict.dropped', {
            verdict: t(dropped.verdict === 'ready' ? 'release.verdict.ready' : 'release.verdict.notReady'),
            name: dropped.given.by, date: fmtDateTime(dropped.given.at, lang), number: page.dropped_by_round,
          })}
        </p>
      )
      : <p className="small muted">{t('releases.noVerdict')}</p>

  return (
    <div className={`releases-verdict ${released ? 'done' : ''}`}>
      <div className="lc-rh">
        <h3><Icon name="ti-gavel" />{t('releases.verdict')}</h3>
        <span className="grow" />
        <VerdictBadge verdict={verdict?.verdict ?? null} />
      </div>
      {said}
      {released && release.released_at && (
        <p className="small"><Icon name="ti-package-export" />{t('releases.releasedLine', { date: fmtDate(release.released_at, lang), name: release.released_by ?? '—' })}</p>
      )}
      {!released && !mayGive && <p className="small muted">{t('releases.ownerOnly')}</p>}
      {mayGive && form === 'verdict' && <VerdictForm page={page} onDone={() => go(null)} onCancel={() => go(null)} />}
      {mayGive && form === 'release' && reasons.length === 0 && <ReleasedConfirm release={release} onDone={() => go(null)} onCancel={() => go(null)} />}
      {mayGive && form !== 'verdict' && !(form === 'release' && reasons.length === 0) && (
        <>
          <div className="releases-acts">
            <button type="button" className="btn sm" onClick={() => go('verdict')}>
              <Icon name="ti-gavel" />{t(verdict ? 'releases.changeVerdict' : 'releases.giveVerdict')}
            </button>
            {mayRelease && (
              <button type="button" className="btn sm" disabled={reasons.length > 0} aria-describedby={reasons.length ? 'releases-why' : undefined} onClick={() => go('release')}>
                <Icon name="ti-package-export" />{t('releases.markReleased')}
              </button>
            )}
          </div>
          {reasons.length > 0 && <p className="small muted" id="releases-why">{t('releases.whyNot', { reasons: joinNames(reasons, lang) })}</p>}
        </>
      )}
    </div>
  )
}

/**
 * Draw a release's card.
 *
 * @param page - the release's page, which the read carries for the card chosen.
 * @param rounds - the project's rounds.
 * @param form - the form open in the card: the release's correction, the verdict, or the question of "released".
 * @param origin - where the page stands, which a ticket's link takes as its way back.
 * @param go - opens a form of the card (null: closes it) or moves to another card.
 */
export function ReleaseCard({ page, rounds, form, origin, go }: {
  page: ReleasePage
  rounds: Round[]
  form: FormName | null
  origin: () => Origin
  go: (patch: { form?: FormName | null; card?: { kind: 'rnd'; id: number } }) => void
}) {
  const { t, tn, lang } = useLanguage()
  const { slug, label, nameOf } = useProject()
  const allowed = useAllowed()
  const { release } = page
  const released = release.status === 'released'
  const editing = form === 'editrel' && !released
  const none = release.round_count === 0
  const coverage = coverageOf(page)
  const mayStart = allowed('start_rounds')

  return (
    <div className="releases-read">
      {editing ? (
        <ReleaseForm release={release} onDone={() => go({ form: null })} onCancel={() => go({ form: null })} />
      ) : (
        <>
          <div className="lc-rh">
            <Icon name={released ? 'ti-package-export' : 'ti-package'} />
            <h2>{t('rounds.releaseLine', { name: release.name })}</h2>
            <span className={`badge ${released ? 't-success' : 't-info'}`}>{released ? t('releases.released') : t('releases.open')}</span>
            <span className="grow" />
            {allowed('update_release') && !released && (
              <button type="button" className="btn sm" onClick={() => go({ form: 'editrel' })}><Icon name="ti-edit" />{t('common.edit')}</button>
            )}
          </div>
          <p className="lc-facts">
            {t('releases.facts', {
              target: release.target_date ? t('releases.factTarget', { date: fmtDate(release.target_date, lang) }) : t('releases.factNoTarget'),
              name: release.created.by, date: fmtDate(release.created.at, lang), rounds: tn('count.rounds', release.round_count),
            })}
          </p>
          {!none && (
            <div className="release-tiles">
              <CoverageTile label={t('release.coverage.notChecked')} value={coverage.notChecked} tone="warning">
                {tn('release.coverage.inEnvironments', coverage.environments)}
              </CoverageTile>
              <CoverageTile label={t('release.coverage.failed')} value={coverage.failed} tone="danger">{t('release.coverage.latestRounds')}</CoverageTile>
              <CoverageTile label={nameOf(label('severities', 'blocker'))} value={coverage.blocker} tone="danger">{t('release.coverage.openTickets')}</CoverageTile>
              <CoverageTile label={nameOf(label('severities', 'major'))} value={coverage.major} tone="warning">{t('release.coverage.openTickets')}</CoverageTile>
            </div>
          )}
        </>
      )}

      <h3 className="releases-h">{t('releases.latestTitle')}</h3>
      {none ? (
        <div className="lc-empty">
          <Icon name="ti-player-play" />
          <b>{t('releases.noRounds', { name: release.name })}</b>
          <span>{t('releases.noRoundsLine')}</span>
          {mayStart && !released && (
            <Link className="btn sm primary" to={releasesPath(slug, { card: { kind: 'rel', id: release.id }, form: 'start', release: String(release.id) })}>
              <Icon name="ti-player-play" />{t('releases.startIn', { name: release.name })}
            </Link>
          )}
        </div>
      ) : (
        <DataTable rows={page.environments} rowKey={(row) => row.environment ?? ''} columns={[
          {
            key: 'environment', header: t('release.col.environment'), kind: 'auto',
            cell: (row) => (row.environment === null ? <span className="muted">{t('release.noEnvironment')}</span> : <b><bdi>{row.environment}</bdi></b>),
          },
          {
            key: 'round', header: t('nav.round'), kind: 'auto',
            cell: (row) => (row.latest
              ? (
                <>
                  <button type="button" className="releases-link" onClick={() => go({ card: { kind: 'rnd', id: row.latest!.id } })}>
                    <span className="releases-num">{row.latest.number}</span>{t(row.latest.status === 'running' ? 'rounds.running' : 'rounds.closed')}
                  </button>
                  {row.rounds > 1 && <small className="muted"> {t('releases.ofRounds', { rounds: tn('count.rounds', row.rounds) })}</small>}
                </>
              )
              : <span className="badge t-warning">{t('release.notChecked')}</span>),
          },
          { key: 'build', header: t('rounds.col.build'), kind: 'code', cell: (row) => (row.latest?.build ? <bdi className="ltr">{row.latest.build}</bdi> : '—') },
          {
            key: 'progress', header: t('rounds.col.progress'), kind: 'progress',
            cell: (row) => row.latest && <><ProgressBar counts={row.latest.counts} /><small className="muted">{row.latest.counts.tested} / {row.latest.counts.total}</small></>,
          },
          {
            key: 'actions', header: '', kind: 'fit',
            cell: (row) => row.latest && (
              <OpenLink className="btn sm ghost" to={pathOf('roundReport', { slug, id: row.latest.id })} here={origin}><Icon name="ti-report" />{t('releases.report')}</OpenLink>
            ),
          },
        ]} />
      )}

      {!none && (
        <>
          <h3 className="releases-h">{t('release.coverage.title')}</h3>
          {page.environments.map((row) => (
            <div className="release-env" key={row.environment ?? ''}>
              {row.environment === null ? <span className="muted">{t('release.noEnvironment')}</span> : <bdi>{row.environment}</bdi>}
              {row.latest ? <ProgressBar counts={row.latest.counts} /> : <span />}
              <span className="muted small">
                {!row.latest ? t('release.notChecked') : row.not_checked ? t('release.coverage.notCheckedN', { n: row.not_checked }) : t('release.coverage.complete')}
              </span>
            </div>
          ))}
        </>
      )}

      {page.open_tickets.length === 0
        ? <><h3 className="releases-h">{t('releases.openTitle')} <b>0</b></h3><p className="muted small">{t('releases.noOpen')}</p></>
        : (
          <TicketsFold key={`open-${release.id}`} heading={t('releases.openTitle')} count={page.open_tickets.length}>
            <div className="releases-tickets">{page.open_tickets.map((ticket) => <TicketRow key={ticket.code} ticket={ticket} origin={origin} />)}</div>
          </TicketsFold>
        )}
      {page.carried_tickets.length > 0 && (
        <TicketsFold key={`carried-${release.id}`} heading={t('releases.carriedTitle')} count={page.carried_tickets.length} icon="ti-history">
          <div className="releases-tickets">
            {page.carried_tickets.map((c) => <TicketRow key={c.ticket.code} ticket={c.ticket} from={c.release} origin={origin} />)}
          </div>
        </TicketsFold>
      )}

      <VerdictBox page={page} rounds={rounds} form={form} go={(next) => go({ form: next })} />
    </div>
  )
}
