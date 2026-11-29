/** The reports (docs/design-system.md § 9.4), in their tabs' order. A ticket that builds a report adds its row. */
import type { MessageKey } from '../../../i18n/en'
import type { ProjectCommand, QualityRound } from '../../../lib/types'

/**
 * A report's tab: its page, its icon and its name.
 *
 * `command` draws it only for whoever the frame allows it; `hiddenWith` hides it from whoever the frame allows that
 * command, so one person sees one of two tabs.
 */
export interface ReportTab {
  page: 'reportQuality' | 'reportFlow' | 'reportStability' | 'reportHotSpots' | 'reportTeam' | 'reportMyPerformance'
  icon: string
  label: MessageKey
  command?: ProjectCommand
  hiddenWith?: ProjectCommand
}

/** The reports' tabs, in their order. */
export const REPORT_TABS: readonly ReportTab[] = [
  { page: 'reportQuality', icon: 'ti-chart-line', label: 'reports.quality' },
  { page: 'reportFlow', icon: 'ti-arrows-exchange', label: 'reports.flow' },
  { page: 'reportStability', icon: 'ti-activity', label: 'reports.stability' },
  { page: 'reportHotSpots', icon: 'ti-flame', label: 'reports.hotSpots' },
  { page: 'reportTeam', icon: 'ti-users', label: 'reports.team', command: 'report_team' },
  { page: 'reportMyPerformance', icon: 'ti-user', label: 'reports.myPerformance', command: 'report_my_performance', hiddenWith: 'report_team' },
]

/** How many of the newest closed rounds the report can show; the first is the default. */
export const ROUND_COUNTS = [8, 16, 24] as const

/** How many of the last days a report can read; 90, the second, is the default. */
export const DAY_COUNTS = [30, 90, 180, 365] as const

/**
 * Return the round the newest one is compared with: the newest earlier round on the same environment, or none.
 *
 * Rounds come oldest first. An environment's name is unique in a project, and two rounds with no environment match.
 */
export function roundBefore(rounds: readonly QualityRound[]): QualityRound | undefined {
  const last = rounds.at(-1)
  if (!last) return undefined
  return [...rounds.slice(0, -1)].reverse().find((r) => r.environment === last.environment)
}
