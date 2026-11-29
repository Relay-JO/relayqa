/**
 * The releases' page (docs/design-system.md § 9.1): rounds and releases on one page.
 *
 * Two cards, the library's pattern: the list (the open releases with their rounds under them, "No release", the released
 * ones folded) and the card of the release or the round chosen. Every form opens in the card. One read answers it all
 * (`?card=rel:1` or `?card=rnd:2` names the card, and the release's page comes with the first); what is chosen and the
 * form open live in the address, so a link names a card and Esc or "Cancel" only remove `form`.
 */
import { useLocation, useNavigate, useSearchParams } from 'react-router-dom'

import { Icon } from '../../../components/Icon'
import type { MenuAct } from '../../../components/PopupMenu'
import { useContextMenu, type LineMenu } from '../../../components/PopupMenu'
import { ReleaseCard } from '../components/ReleaseCard'
import { ReleaseForm } from '../components/ReleaseForms'
import { ReleasesList } from '../components/ReleasesList'
import { RoundCard } from '../components/RoundCard'
import { StartRoundsForm } from '../components/StartRoundsForm'
import { useLanguage } from '../../../i18n/language'
import { isolated } from '../../../lib/format'
import { notify } from '../../../lib/notify'
import { pathOf } from '../../../lib/pages'
import { useAllowed, useProject } from '../../../lib/ProjectContext'
import { useMoreRounds } from '../../../lib/moreRounds'
import { cardText, hotfixName, newestFirst, newestOpen, releasesPath, viewOf, type GroupKey, type ReleasesView } from '../../../lib/releases'
import type { Release, Round } from '../../../lib/types'
import { useCommand } from '../../../lib/useCommand'
import { useLoad } from '../../../lib/useLoad'
import { openFrom, useHere, type OpenState } from '../../../lib/wayBack'

/** What a move changes in the address: the card and the form, and what a form starts with. */
type Patch = Partial<Pick<ReleasesView, 'card' | 'form' | 'release' | 'environment' | 'scope' | 'nodes' | 'name'>>

/** The releases page. */
export function ReleasesPage() {
  const { api, slug, boot } = useProject()
  const { t } = useLanguage()
  const allowed = useAllowed()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const view = viewOf(params)
  // only a release's card asks for more: a round's card has all it needs in the rounds the read carries
  const asked = view.card?.kind === 'rel' ? cardText(view.card) : undefined
  const { data, error } = useLoad('GET /api/p/{slug}/releases', { path: { slug }, query: { card: asked } })
  const { menu, bind } = useContextMenu()
  const { execute } = useCommand()
  const origin = useHere({ key: 'nav.releases' }, 'ti-package')
  const current = useLocation().state as Partial<OpenState> | null

  /** Move to another choice, in the address: only the card stays unless the patch says more. A form replaces the entry. */
  const go = (patch: Patch, replace = false) => navigate(releasesPath(slug, { card: view.card, ...patch }), { replace })
  const choose = (card: NonNullable<ReleasesView['card']>) => go({ card })
  const closeForm = () => go({ form: null }, true)

  const releases = data?.releases ?? []
  // the rounds the read carries, "No release"'s first page, and those read since by "More" or a release opened
  const later = useMoreRounds('GET /api/p/{slug}/releases',
    (key: GroupKey, offset: number) => api.releaseRounds({ release_id: key === 'none' ? undefined : key, offset })
      .then((page) => ({ rows: page.rounds, offset: page.offset })),
    // "No release"'s first page comes with the page's read; its next page follows it
    (key: GroupKey) => (key === 'none' && data ? data.no_release.offset + data.no_release.rounds.length : 0))
  const rounds = newestFirst([...(data?.rounds ?? []), ...(data?.no_release.rounds ?? []), ...later.rows])
  const mayStart = allowed('start_rounds')
  const mayRelease = allowed('create_release')
  const released = (r: Release) => r.status === 'released'

  /** What a release's line offers: its card's acts, and on a released one the hotfix. */
  const releaseActs = (release: Release): MenuAct[] => {
    const card = { kind: 'rel', id: release.id } as const
    if (released(release)) {
      return [
        ...(mayRelease ? [{ icon: 'ti-first-aid-kit', label: t('releases.hotfix', { name: hotfixName(release.name) }), onSelect: () => go({ form: 'newrel', name: hotfixName(release.name) }) }] : []),
        { icon: 'ti-copy', label: t('releases.copyName'), onSelect: () => { void navigator.clipboard?.writeText(release.name); notify.success(t('releases.copied', { name: isolated(release.name) })) } },
      ]
    }
    return [
      ...(mayStart ? [{ icon: 'ti-player-play', label: t('releases.startIn', { name: release.name }), onSelect: () => go({ card, form: 'start', release: String(release.id) }) }] : []),
      ...(allowed('give_verdict')
        ? ['rule' as const,
          { icon: 'ti-gavel', label: t(release.verdict ? 'releases.changeVerdict' : 'releases.giveVerdict'), onSelect: () => go({ card, form: 'verdict' }) },
          ...(allowed('mark_released') ? [{ icon: 'ti-package-export', label: t('releases.markReleased'), onSelect: () => go({ card, form: 'release' }) }] : [])]
        : []),
      ...(allowed('update_release') ? ['rule' as const, { icon: 'ti-edit', label: t('common.edit'), onSelect: () => go({ card, form: 'editrel' }) }] : []),
    ]
  }

  /** What a round's line offers: its card's acts, and "the same round on a new build". */
  const roundActs = (round: Round): MenuAct[] => {
    const card = { kind: 'rnd', id: round.id } as const
    const running = round.status === 'running'
    const may = (action: Round['allowed_actions'][number]) => round.allowed_actions.includes(action)
    const open = releases.find((r) => r.id === round.release?.id)?.status === 'open'
    return [
      ...(running && boot.round_in_view?.id !== round.id ? [{ icon: 'ti-login-2', label: t('releases.enterIt'), onSelect: () => void execute(() => api.enterRound(round.id)) }] : []),
      { icon: 'ti-report', label: t('releases.report'), onSelect: () => navigate(pathOf('roundReport', { slug, id: round.id }), { state: openFrom(origin(), current, false) }) },
      ...(running ? [{ icon: 'ti-users', label: t('nav.roundSections'), onSelect: () => navigate(pathOf('roundSections', { slug, id: round.id }), { state: openFrom(origin(), current, false) }) }] : []),
      ...(mayStart ? [
        'rule' as const,
        {
          icon: 'ti-repeat', label: t('releases.sameRound'),
          // a released release takes no round, so the new one starts in the newest open release, as a new start does
          onSelect: () => go({
            form: 'start', release: round.release === null ? 'none' : String(open ? round.release.id : newestOpen(releases)?.id ?? 'none'),
            environment: round.environment ? String(round.environment.id) : undefined, scope: round.scope, nodes: round.scope_node_ids,
          }),
        },
      ] : []),
      ...(may('update_round') || may('add_round_language') || may('close_round') ? ['rule' as const] : []),
      ...(may('update_round') ? [{ icon: 'ti-edit', label: t('releases.editRound'), onSelect: () => go({ card, form: 'edit' }) }] : []),
      ...(may('add_round_language') && boot.product_languages.some((l) => !round.product_languages.some((p) => p.id === l.id))
        ? [{ icon: 'ti-language', label: t('releases.addLanguage'), onSelect: () => go({ card, form: 'lang' }) }] : []),
      ...(may('close_round') ? [{ icon: 'ti-lock', label: t('releases.closeIt'), onSelect: () => go({ card, form: 'close' }) }] : []),
    ]
  }

  /** A round whose release the person may change can be lifted in the list: only a running round offers it. */
  const canMove = (round: Round) => round.allowed_actions.includes('set_round_release')
  /** Put a round dropped on a release (null: on "No release") in it, and say so. */
  const move = (round: Round, releaseId: number | null) => {
    const name = releases.find((r) => r.id === releaseId)?.name ?? ''
    void execute(() => api.setRoundRelease(round.id, { release_id: releaseId }), () => {
      notify.success(releaseId === null ? t('releases.movedNone', { n: round.number }) : t('releases.moved', { n: round.number, name }))
    }).then((refused) => { if (refused) notify.error(refused.message) })
  }

  /** The right click's menu of a line: a release's, a round's, or the line of "No release". */
  const menuOf = (line: { release: Release } | { round: Round } | null): LineMenu => {
    if (line === null) {
      return { heading: t('releases.none'), acts: mayStart ? [{ icon: 'ti-player-play', label: t('releases.startNone'), onSelect: () => go({ form: 'start', release: 'none' }) }] : [] }
    }
    if ('release' in line) return { heading: line.release.name, acts: releaseActs(line.release) }
    return { heading: t('rounds.roundN', { number: line.round.number }), acts: roundActs(line.round) }
  }

  const chosenRelease = view.card?.kind === 'rel' ? releases.find((r) => r.id === view.card!.id) : undefined
  const chosenRound = view.card?.kind === 'rnd' ? rounds.find((r) => r.id === view.card!.id) : undefined
  // the release's page comes with the read of its card: the card waits for the one that names this release
  const page = data?.release_page && data.release_page.release.id === view.card?.id ? data.release_page : null

  /** What a card's own acts do: open or close its form, or move to the card it names (a form replaces the entry, a move adds one). */
  const inCard = (next: { form?: ReleasesView['form']; card?: NonNullable<ReleasesView['card']> }) => go({ form: next.form, ...(next.card && { card: next.card }) }, next.card === undefined)

  /** The card: a form that needs no card, else the release's or the round's, else the invitation to choose. */
  function card() {
    if (view.form === 'start') {
      return (
        <StartRoundsForm key={params.toString()} releases={releases} newestNumber={data?.newest_round_number ?? null} view={view} onCancel={closeForm}
          onStarted={(started) => go({ card: { kind: 'rnd', id: started[0].id } }, true)}
          onEntered={closeForm} />
      )
    }
    if (view.form === 'newrel') {
      return <ReleaseForm name={view.name} onCancel={closeForm} onDone={(made) => go({ card: { kind: 'rel', id: made.id } }, true)} />
    }
    if (chosenRelease) {
      return page
        ? <ReleaseCard key={page.release.id} page={page} rounds={rounds} form={view.form} origin={origin} go={inCard} />
        : <div className="loading">{t('common.loading')}</div>
    }
    if (chosenRound) {
      return <RoundCard key={chosenRound.id} round={chosenRound} releases={releases} form={view.form} origin={origin} go={inCard} />
    }
    return <div className="lc-empty big"><Icon name="ti-package" /><b>{t('releases.choose')}</b></div>
  }

  return (
    <div className="releases-page" onKeyDown={(e) => { if (e.key === 'Escape' && view.form && !e.defaultPrevented) { e.preventDefault(); closeForm() } }}>
      <div className="page-head">
        <div className="grow">
          <h1>{t('nav.releases')}</h1>
          <p className="sub">{t('releases.line', { project: isolated(boot.project.name) })}</p>
        </div>
        <div className="releases-tools">
          {mayRelease && <button type="button" className="btn" onClick={() => go({ form: 'newrel' }, true)}><Icon name="ti-package" />{t('releases.new')}</button>}
          {mayStart && <button type="button" className="btn primary" onClick={() => go({ form: 'start' }, true)}><Icon name="ti-player-play" />{t('rounds.start')}</button>}
        </div>
      </div>
      {error && <div className="error-box">{error}</div>}
      {!data && !error && <div className="loading">{t('common.loading')}</div>}
      {data && (
        <div className="releases-grid">
          <ReleasesList releases={releases} rounds={rounds} noReleaseTotal={data?.no_release.total ?? 0} reading={later.reading} onMore={(key) => void later.more(key)} card={view.card} onChoose={choose} menuOf={menuOf} bind={bind} canMove={canMove} onMove={move} />
          <section className="library-card releases-card">{card()}</section>
        </div>
      )}
      {menu}
    </div>
  )
}
