/**
 * The project's settings: its environments, its product languages, its code
 * repo, and who judges a fix, a tab each, each in its frame (docs/design-system.md § 9.5).
 *
 * Every member reads the page; only an owner sees the buttons, so a tester meets a callout that says who changes it.
 * A project that was just created opens here with `?created=1`: a callout invites the first environments, the add
 * fields are open, and "Next" walks the tabs to "To the project"; "Skip" leaves for the project's first page.
 */
import { useState, type FormEvent } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'

import { Callout } from '../../../components/AuthShell'
import { Icon } from '../../../components/Icon'
import { ListFrame } from '../../../components/ListFrame'
import { RefusalNote } from '../../../components/RefusalNote'
import { SettingsList, type ListCopy, type ListWrites } from '../components/SettingsList'
import { Tabs } from '../../../components/Tabs'
import type { MessageKey } from '../../../i18n/en'
import { useLanguage } from '../../../i18n/language'
import { notify } from '../../../lib/notify'
import { pathOf } from '../../../lib/pages'
import { useAllowed, useProject } from '../../../lib/ProjectContext'
import { useCommand } from '../../../lib/useCommand'
import { useLoad } from '../../../lib/useLoad'

/** The words of the environments' card. */
const ENVIRONMENTS: ListCopy = {
  icon: 'ti-device-desktop', emptyIcon: 'ti-device-desktop-off', title: 'settings.environments.title', intro: 'settings.environments.intro',
  column: 'settings.environments.column', add: 'settings.environments.add', field: 'settings.environments.field',
  empty: 'settings.environments.empty', notOffered: 'settings.environments.notOffered',
}

/** The words of the product languages' card. */
const PRODUCT_LANGUAGES: ListCopy = {
  icon: 'ti-language', emptyIcon: 'ti-language-off', title: 'settings.productLanguages.title', intro: 'settings.productLanguages.intro',
  column: 'settings.productLanguages.column', add: 'settings.productLanguages.add', field: 'settings.productLanguages.field',
  empty: 'settings.productLanguages.empty', kept: 'settings.productLanguages.kept',
}

/** A tab of the settings page, named in the address (`?tab=`). */
type SettingsTab = 'environments' | 'languages' | 'repo' | 'retest'

/** The tabs in their order, each with its icon and its name (design-system.md § 9.5). */
const TABS: readonly { key: SettingsTab; icon: string; title: MessageKey }[] = [
  { key: 'environments', icon: ENVIRONMENTS.icon, title: ENVIRONMENTS.title },
  { key: 'languages', icon: PRODUCT_LANGUAGES.icon, title: PRODUCT_LANGUAGES.title },
  { key: 'repo', icon: 'ti-git-branch', title: 'settings.repo.title' },
  { key: 'retest', icon: 'ti-user-check', title: 'settings.retest.title' },
]

/** The project settings page. */
export function ProjectSettingsPage() {
  const { t, tn } = useLanguage()
  const { api, boot, slug } = useProject()
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const settings = useLoad('GET /api/p/{slug}/settings', { path: { slug } })
  const data = settings.data
  const canChange = useAllowed()('add_environment')
  const canSetRepo = useAllowed()('update_project')
  const canSetRetest = useAllowed()('set_fixer_does_not_judge')
  const tabs = TABS.filter(({ key }) => key !== 'retest' || boot.two_people)
  const created = canChange && params.get('created') === '1'

  const environments: ListWrites = {
    add: (name) => api.addEnvironment({ name }),
    rename: (id, name) => api.renameEnvironment(id, { name }),
    move: (id, beforeId) => api.moveEnvironment(id, { before_id: beforeId }),
    setActive: (id, active) => api.setEnvironmentActive(id, active),
    remove: (id) => api.deleteEnvironment(id),
  }
  const productLanguages: ListWrites = {
    add: (name) => api.addProductLanguage({ name }),
    rename: (id, name) => api.renameProductLanguage(id, { name }),
    move: (id, beforeId) => api.moveProductLanguage(id, { before_id: beforeId }),
    setActive: (id, active) => api.setProductLanguageActive(id, active),
    remove: (id) => api.deleteProductLanguage(id),
  }
  /** Leave for the project's first page. */
  const toProject = () => navigate(pathOf('round', { slug: boot.project.slug }))
  const total = boot.project.check_count
  const at = tabs.findIndex(({ key }) => key === params.get('tab'))
  const tab = tabs[Math.max(at, 0)]
  /** Open a tab, keeping the address's other marks (`created`). */
  const open = (key: SettingsTab) => setParams((now) => { now.set('tab', key); return now })

  return (
    <section className="settings">
      <div className="page-head">
        <div className="grow">
          <h1>{t('settings.title')}</h1>
          <p className="sub">{boot.project.name} · {t('settings.sub')}</p>
        </div>
      </div>
      <RefusalNote box message={settings.error} />
      {created && <div className="mb"><Callout tone="accent"><b>{t('settings.createdTitle')}</b> {t('settings.createdBody')}</Callout></div>}
      {data && !canChange && <div className="mb"><Callout tone="neutral">{t('settings.ownersOnly')}</Callout></div>}
      {data && (
        <>
          <Tabs label={t('settings.title')} className="kind-tabs" tabClassName="kind-tab" chosen={tab.key} onPick={open}
            items={tabs.map(({ key, icon, title }) => ({
              id: key,
              content: (
                <>
                  <Icon name={icon} />{t(title)}
                  {key === 'environments' && <b>{data.environments.length}</b>}
                  {key === 'languages' && <b>{data.product_languages.length}</b>}
                </>
              ),
            }))}>
            {tab.key === 'environments' && (
              <SettingsList copy={ENVIRONMENTS} rows={data.environments} canChange={canChange} opened={created} writes={environments}
                canDelete={(row) => row.round_count === 0}
                holds={(n, off) => [tn('settings.holds.environments', n), off > 0 && tn('settings.holds.disabled', off)].filter(Boolean).join(' · ')} />
            )}
            {tab.key === 'languages' && (
              <SettingsList copy={PRODUCT_LANGUAGES} rows={data.product_languages} canChange={canChange} opened={created} writes={productLanguages}
                canDelete={(row) => !row.in_use}
                extra={{
                  header: t('settings.productLanguages.checks'),
                  cell: (row) => {
                    const checks = tn('count.checks', row.check_count)
                    return row.check_count === total && total > 0 ? t('settings.productLanguages.allChecks', { checks }) : checks
                  },
                }}
                holds={(n) => `${tn('settings.holds.languages', n)} · ${tn('count.checks', total)}`} />
            )}
            {tab.key === 'repo' && <RepoCard canChange={canSetRepo} />}
            {tab.key === 'retest' && <RetestCard canChange={canSetRetest} />}
          </Tabs>
          {created && (
            <div className="foot">
              <span className="grow">{t('settings.step', { n: at < 0 ? 1 : at + 1 })}</span>
              <button type="button" className="btn ghost" onClick={toProject}>{t('settings.skip')}</button>
              {tab.key === 'repo' || tab.key === 'retest'
                ? <button type="button" className="btn primary" onClick={toProject}>{t('settings.toProject')}</button>
                : <button type="button" className="btn primary" onClick={() => open(tabs[tabs.indexOf(tab) + 1].key)}>
                    {t('settings.next', { tab: t(tabs[tabs.indexOf(tab) + 1].title) })}
                  </button>}
            </div>
          )}
        </>
      )}
    </section>
  )
}

/**
 * The card of the project's code repo: an owner sets or clears its link, any other member reads it.
 *
 * The link is the frame's project's; saving it reloads the frame (`STALE`), so the card shows what was saved.
 */
function RepoCard({ canChange }: { canChange: boolean }) {
  const { t } = useLanguage()
  const { api, boot } = useProject()
  const saved = boot.project.repo_url ?? ''
  const [link, setLink] = useState(saved)
  const { execute, sending, refusal } = useCommand()

  /** Save the link typed, an empty one clearing it, and say so. */
  const save = (e: FormEvent) => {
    e.preventDefault()
    void execute(() => api.updateProject({ repo_url: link.trim() || null }),
      () => notify.success(t(link.trim() ? 'settings.repo.saved' : 'settings.repo.cleared')))
  }

  return (
    <>
      <div className="hint-line settings-intro">{t('settings.repo.intro')}</div>
      <ListFrame heading={t('settings.repo.title')}>
        <div className="settings-repo">
          {canChange ? (
            <form className="row" onSubmit={save}>
              <input className={`field grow ${refusal ? 'bad' : ''}`} dir="ltr" aria-label={t('settings.repo.title')}
                placeholder="https://" value={link} onChange={(e) => setLink(e.target.value)} />
              <button type="submit" className="btn primary" disabled={sending || link.trim() === saved}>{t('common.save')}</button>
            </form>
          ) : saved ? <a className="text-link" href={saved} target="_blank" rel="noreferrer" dir="ltr">{saved}</a>
            : <span className="muted">{t('settings.repo.none')}</span>}
        </div>
      </ListFrame>
      <RefusalNote box message={refusal?.message} />
    </>
  )
}

/** The card of the fixer-does-not-judge setting: an owner turns it on or off, any other member reads it. */
function RetestCard({ canChange }: { canChange: boolean }) {
  const { t } = useLanguage()
  const { api, boot } = useProject()
  const { execute, sending, refusal } = useCommand()
  const on = boot.project.fixer_does_not_judge

  /** Flip the switch and say what it did. */
  const flip = () => execute(() => api.setFixerDoesNotJudge({ on: !on }), ({ retests_moved: n }) =>
    notify.success(n > 0 ? t('settings.retest.moved', { n }) : t(on ? 'settings.retest.turnedOff' : 'settings.retest.turnedOn')))

  return (
    <>
      <div className="hint-line settings-intro">{t('settings.retest.intro')}</div>
      <ListFrame heading={t('settings.retest.title')}>
        <div className="settings-repo">
          <button type="button" role="switch" className={`switch ${on ? 'on' : ''}`} aria-checked={on}
            aria-label={t('settings.retest.switch')} disabled={!canChange || sending} onClick={() => void flip()} />
          {t('settings.retest.switch')}
        </div>
      </ListFrame>
      <RefusalNote box message={refusal?.message} />
    </>
  )
}
