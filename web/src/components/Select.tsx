/**
 * The one dropdown of the tool, on React Aria.
 *
 * Keyboard, type-to-find, screen readers and right-to-left come from the library; the look comes from the tokens
 * (forms.css, `.select-*`). Every dropdown in the pages is this one, with the same shape as a native select: a value,
 * the options, and a change function.
 */
import type { CSSProperties, ReactNode } from 'react'
import { Button, ListBox, ListBoxItem, Popover, Select as AriaSelect, SelectValue } from 'react-aria-components'

import { Icon } from './Icon'

/**
 * One choice: its value, its text, its depth for a tree shown as a list (sections and their branches), and whether it can
 * be picked (a line that says the list is loading cannot).
 */
export interface Option { value: string; label: string; depth?: number; disabled?: boolean }

/**
 * React Aria gives an item with an empty id a generated one, so the empty value travels under this name inside Select.
 */
const NONE = '__none__'
/** Return the key React Aria sees for a value: the empty value travels as NONE. */
const inner = (value: string) => (value === '' ? NONE : value)
/** Return the value for a React Aria key: NONE and null both mean the empty value. */
const outer = (key: unknown) => (key === NONE || key === null ? '' : String(key))

/**
 * The dropdown.
 *
 * @param label - its accessible name.
 * @param compact - a compact size.
 * @param renderValue - what the closed button shows (the project switch draws its own).
 * @param onOpen - called when the list opens: a list whose options are an act's read loads them then.
 * @param invalid - the choice is one a save waits on and is empty: its border turns to the danger colour.
 */
export function Select({ value, options, onChange, label, disabled, compact, className, renderValue, onOpen, invalid }: {
  value: string
  options: Option[]
  onChange: (value: string) => void
  label: string
  disabled?: boolean
  compact?: boolean
  className?: string
  renderValue?: (option: Option | undefined) => ReactNode
  onOpen?: () => void
  invalid?: boolean
}) {
  const current = options.find((o) => o.value === value)
  return (
    <AriaSelect aria-label={label} selectedKey={inner(value)} isDisabled={disabled} isInvalid={invalid}
      onSelectionChange={(key) => onChange(outer(key))} onOpenChange={(open) => { if (open) onOpen?.() }}
      className={`select ${compact ? 'compact' : ''} ${className ?? ''}`}>
      <Button className="select-trigger">
        {renderValue ? renderValue(current) : <SelectValue className="select-value" />}
        <Icon name="ti-selector" className="select-icon" />
      </Button>
      <Popover className="select-popover" offset={6}>
        <ListBox className="select-list" items={options.map((o) => ({ ...o, id: inner(o.value) }))}>
          {(o) => (
            <ListBoxItem id={o.id} textValue={o.label} className="select-option" isDisabled={o.disabled}
              style={o.depth ? { '--depth': o.depth } as CSSProperties : undefined}>
              <span className="select-option-label">{o.label}</span>
              <Icon name="ti-check" className="select-check" />
            </ListBoxItem>
          )}
        </ListBox>
      </Popover>
    </AriaSelect>
  )
}
