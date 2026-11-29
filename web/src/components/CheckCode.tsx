/**
 * A check's code as a link into its page, carrying where it stands so the way back returns here (docs/design-system.md
 * § 5.3). The report and the comparison list checks by this one link.
 */
import { pathOf } from '../lib/pages'
import { useProject } from '../lib/ProjectContext'
import type { Origin } from '../lib/wayBack'
import { OpenLink } from './OpenLink'

/** Draw a check's code; `here` is the getter `useHere` returns for the page the link stands on. */
export function CheckCode({ code, here }: { code: string; here: () => Origin }) {
  const { slug } = useProject()
  return <OpenLink className="code" to={pathOf('check', { slug, code })} here={here}>{code}</OpenLink>
}
