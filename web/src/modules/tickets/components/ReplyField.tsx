/**
 * A field and its button on one line (docs/design-system.md § 9.3): the field takes the button's height and
 * grows with what is written up to 160px, then scrolls; the button stays level with the field's foot.
 */
import { useLayoutEffect, useRef, type ClipboardEvent, type KeyboardEvent, type ReactNode, type SyntheticEvent } from 'react'

/** The tallest the field grows before it scrolls. */
const MAX_HEIGHT = 160

/** What the reply field takes: its label, its text and what happens to it, and the button beside it. */
export interface ReplyFieldProps {
  /** The field's name, for a screen reader. */
  label: string
  value: string
  onChange: (value: string) => void
  /** What the empty field says. */
  placeholder?: string
  /** A paste into the field, for an image the page takes in. */
  onPaste?: (e: ClipboardEvent<HTMLTextAreaElement>) => void
  /** The button beside the field. */
  button: ReactNode
  /** A key in the field, for the "@" list it opens (`useMentions`). */
  onKeyDown?: (e: KeyboardEvent<HTMLTextAreaElement>) => void
  /** A change of the field's selection, which reads its caret (`useMentions`). */
  onSelect?: (e: SyntheticEvent<HTMLTextAreaElement>) => void
  /** What is drawn after the field: the "@" list. */
  children?: ReactNode
}

/** Draw the field with its button, and after them what the caller adds (the "@" list). */
export function ReplyField({ label, value, onChange, placeholder, onPaste, button, onKeyDown, onSelect, children }: ReplyFieldProps) {
  const field = useRef<HTMLTextAreaElement>(null)
  // measured after each change of the text, so a text set from outside (cleared after a send) fits too
  useLayoutEffect(() => {
    const box = field.current
    if (!box) return
    box.style.height = 'auto'
    const height = Math.min(box.scrollHeight + 2, MAX_HEIGHT)
    box.style.height = `${height}px`
    box.style.overflowY = box.scrollHeight + 2 > MAX_HEIGHT ? 'auto' : 'hidden'
  }, [value])
  return (
    <div className="reply-field">
      <textarea ref={field} aria-label={label} value={value} rows={1} placeholder={placeholder}
        onChange={(e) => onChange(e.target.value)} onPaste={onPaste} onKeyDown={onKeyDown} onSelect={onSelect} />
      {button}
      {children}
    </div>
  )
}
