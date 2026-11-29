/** The reports' frame (design-system.md § 9.4): the head, its filters, and the tabs; each report is a page inside it. */
import { type ReactNode, useState } from 'react'
import { Link, useLocation, useSearchParams } from 'react-router-dom'

import { useLanguage } from '../../../i18n/language'
import { ApiError } from '../../../lib/apiClient'
import { notify } from '../../../lib/notify'
import { saveFile } from '../../../lib/saveFile'
import { numberOf, pathOf } from '../../../lib/pages'
import { useAllowed, useProject } from '../../../lib/ProjectContext'
import { DAY_COUNTS, REPORT_TABS } from '../lib/reports'
import type { ReportChoices } from '../../../lib/types'
import type { ReportFile } from '../lib/useReport'
import { Hint } from '../../../components/Hint'
import { Icon } from '../../../components/Icon'
import { Select } from '../../../components/Select'

/** One filter: a label, a value and the tool's menu; "" is the first choice. */
export function ReportFilter({ name, param, choices, fallback }: {
  name: string
  param: string
  choices: { value: string; label: string }[]
  fallback?: string
}) {
  const [query, setQuery] = useSearchParams()
  return (
    <Select compact className="report-filter" label={name} value={query.get(param) ?? fallback ?? ''} options={choices}
      onChange={(value) => setQuery((old) => {
        const next = new URLSearchParams(old)
        if (value && value !== fallback) next.set(param, value)
        else next.delete(param)
        return next
      }, { replace: true })}
      renderValue={(option) => <><small>{name}</small>{option?.label}</>} />
  )
}

/**
 * The "Excel" button (design-system.md § 9.4): it saves the file only once the server has made it, and says a failure in a toast.
 *
 * A server down or broken (5xx) is already said by the call; a refusal is said here, never offered as a file to save.
 * A second press while one is on its way does nothing. It waits, disabled, while the answer drawn is not of the
 * filters picked.
 */
function ReportFileButton({ file }: { file: ReportFile }) {
  const { t } = useLanguage()
  const [busy, setBusy] = useState(false)
  const take = async () => {
    setBusy(true)
    try {
      const made = await file.make()
      saveFile(made.name, made.content)
    } catch (failed) {
      if (failed instanceof ApiError && failed.status >= 400 && failed.status < 500 && failed.code !== 'SIGN_IN_REQUIRED') {
        notify.error(t('reports.fileFailed'))
      }
    } finally {
      setBusy(false)
    }
  }
  return (
    <Hint text={t('reports.fileHint')}>
      <button type="button" className="btn report-file" disabled={busy || !file.ready} aria-busy={busy} onClick={() => void take()}>
        <Icon name="ti-file-spreadsheet" />{t('reports.file')}
      </button>
    </Hint>
  )
}

/** Return the period in the address: one of `DAY_COUNTS`, else 90, as an unknown tab reads as the default. */
export function usePeriod(): (typeof DAY_COUNTS)[number] {
  const [query] = useSearchParams()
  return DAY_COUNTS.find((n) => n === numberOf(query.get('days'))) ?? 90
}

/** The period's filter of a report: 30, 90, 180 or 365 days, 90 by default. */
export function PeriodFilter() {
  const { t } = useLanguage()
  return (
    <ReportFilter name={t('reports.period')} param="days" fallback="90"
      choices={DAY_COUNTS.map((n) => ({ value: String(n), label: t('reports.days', { n }) }))} />
  )
}

/** The release's and the environment's filters of a report. */
export function PlaceFilters({ choices }: { choices: ReportChoices | undefined }) {
  const { t } = useLanguage()
  const all = { value: '', label: t('reports.all') }
  return (
    <>
      <ReportFilter name={t('reports.release')} param="release"
        choices={[all, ...(choices?.releases ?? []).map((r) => ({ value: String(r.id), label: r.name }))]} />
      <ReportFilter name={t('reports.environment')} param="environment"
        choices={[all, ...(choices?.environments ?? []).map((e) => ({ value: String(e.id), label: e.name }))]} />
    </>
  )
}

/**
 * Draw the head, the tabs and the report. A move between report tabs drops the filters: the next report has its own.
 *
 * @param file - the report's Excel file of the answer drawn; none while the report has too little to say (design-system.md § 9.4).
 */
export function ReportsFrame({ filters, file, children }: { filters: ReactNode; file?: ReportFile; children: ReactNode }) {
  const { slug, boot } = useProject()
  const { t } = useLanguage()
  const here = useLocation().pathname
  const allowed = useAllowed()
  const shown = REPORT_TABS.filter((tab) => (!tab.command || allowed(tab.command)) && !(tab.hiddenWith && allowed(tab.hiddenWith)))
  return (
    <div className="reports-page">
      <div className="page-head">
        <div className="grow"><h1>{t('nav.reports')}</h1><p className="sub"><bdi>{boot.project.name}</bdi></p></div>
        <div className="report-filters">
          {filters}
          {file && <ReportFileButton file={file} />}
        </div>
      </div>
      <nav className="kind-tabs" aria-label={t('nav.reports')}>
        {shown.map((tab) => {
          const to = pathOf(tab.page, { slug })
          return (
            <Link key={tab.page} to={to} className={`kind-tab ${here === to ? 'on' : ''}`} aria-current={here === to ? 'page' : undefined}>
              <Icon name={tab.icon} />{t(tab.label)}
            </Link>
          )
        })}
      </nav>
      <div className="reports-body">{children}</div>
    </div>
  )
}
