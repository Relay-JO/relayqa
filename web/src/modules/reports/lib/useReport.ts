/** A report read with the filters picked, and its Excel file of the answer drawn. */
import type { ProjectApi } from '../../../lib/apiClient'
import { useProject } from '../../../lib/ProjectContext'
import { useLoad, type ReadParts } from '../../../lib/useLoad'
import type { ReadKey } from '../../../lib/wire'

/** A report's name in its file's address. */
type ReportName = Parameters<ProjectApi['reportFile']>[0]

/** The filters a report's file takes. */
type ReportFilters = NonNullable<Parameters<ProjectApi['reportFile']>[1]>

/** A report's file, as the Excel button takes it. */
export interface ReportFile {
  /** Make the file with the filters that made the answer drawn. */
  make: () => Promise<{ name: string; content: Blob }>
  /** Whether the answer drawn is of the filters picked: false while a read of new filters is on its way, or failed. */
  ready: boolean
}

/**
 * Read a report with the filters picked, and give its file of the answer drawn.
 *
 * The answer on screen stays while a new read is on its way, and under an error box when it fails (`useLoad`); the
 * file is made with the filters of that answer, and is not ready until the filters picked have theirs.
 *
 * @param filters - what the read and the file both take.
 * @param extra - what the read takes and the file does not (a page of the matrix); a change of it reads again.
 * @returns `{data, error, file}`: the answer drawn, the read's error, and the file once there is an answer.
 */
export function useReport<K extends ReadKey, F extends ReportFilters>(read: K, name: ReportName, filters: F, extra: object = {}) {
  const { api, slug } = useProject()
  const { data, error, asked } = useLoad(read, { path: { slug }, query: { ...filters, ...extra } } as ReadParts<K>)
  // the filters of the answer drawn: what it was asked, less what only the read takes
  const answered = Object.fromEntries(Object.entries((asked as { query?: object } | null)?.query ?? {})
    .filter(([key]) => !(key in extra))) as ReportFilters
  const file: ReportFile | undefined = data
    ? { make: () => api.reportFile(name, answered), ready: JSON.stringify(answered) === JSON.stringify(filters) }
    : undefined
  return { data, error, file }
}
