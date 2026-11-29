/** The search field above a list, which filters it in place as the person types (My projects, Home). */

import { Icon } from './Icon'

/** Draw a search field; its placeholder and its accessible name are the same words. */
export function SearchField({ label, typed, onType }: { label: string; typed: string; onType: (text: string) => void }) {
  return (
    <label className="project-search">
      <Icon name="ti-search" />
      <input type="search" value={typed} onChange={(e) => onType(e.target.value)} autoComplete="off" placeholder={label} aria-label={label} />
    </label>
  )
}
