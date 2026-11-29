/**
 * The one tab row of the pages, on React Aria (docs/design-system.md § 5.1).
 *
 * The arrows, Home and End move the pick in reading order, one tab of the row is in the Tab order, and the content under
 * the row is a panel named by the chosen tab. The look is the row's own classes (`kind-tabs`, `task-tabs`), with `on` on
 * the chosen tab. A pick opens its panel at once: no row's pick sends a request.
 */
import type { ReactNode } from 'react'
import { Tab, TabList, TabPanel, Tabs as AriaTabs, type Key } from 'react-aria-components'

/** One tab: its key, what is drawn inside it, its own classes, and its address when the tab is a link. */
export interface TabItem<K extends string> { id: K; content: ReactNode; className?: string; href?: string }

/**
 * Draw a tab row and, under it, the chosen tab's panel.
 *
 * A row of links keeps each tab's address on it, for a person to see or open, while a pick leaves the page's address
 * as it is.
 *
 * @param items - the tabs in their order.
 * @param label - the row's accessible name.
 * @param chosen - the chosen tab's key, one of the items'.
 * @param onPick - called with the key picked, the chosen one's too when it is picked again.
 * @param className - the row's classes.
 * @param tabClassName - the classes every tab takes.
 * @param panelClassName - the panel's classes.
 * @param wrapRow - draws the row inside a line of its own, beside what the page puts there.
 * @param children - the chosen tab's content.
 */
export function Tabs<K extends string>({ items, label, chosen, onPick, className, tabClassName, panelClassName, wrapRow, children }: {
  items: TabItem<K>[]
  label: string
  chosen: K
  onPick: (key: K) => void
  className?: string
  tabClassName?: string
  panelClassName?: string
  wrapRow?: (row: ReactNode) => ReactNode
  children: ReactNode
}) {
  const row = (
    <TabList aria-label={label} className={className}>
      {items.map((item) => (
        <Tab key={item.id} id={item.id} href={item.href}
          className={[tabClassName, item.className, item.id === chosen && 'on'].filter(Boolean).join(' ')}
          // every way of picking a link tab clicks it: the pick is the click's, and the address stays
          onClickCapture={item.href ? (e) => { e.preventDefault(); onPick(item.id) } : undefined}>
          {item.content}
        </Tab>
      ))}
    </TabList>
  )
  // React Aria reports the old key of a link tab before its click, so a link tab's report is dropped
  const report = (key: Key) => { if (!items.find((item) => item.id === key)?.href) onPick(key as K) }
  return (
    <AriaTabs className="contents" selectedKey={chosen} onSelectionChange={report}>
      {wrapRow ? wrapRow(row) : row}
      {/* a panel of its own for each tab: React Aria keeps a panel's id from its first draw */}
      <TabPanel key={chosen} id={chosen} className={panelClassName}>{children}</TabPanel>
    </AriaTabs>
  )
}
