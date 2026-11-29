/** A line's link word drawn inside its text (docs/design-system.md § 5.2): a ticket's code, a place's or a project's name. */

/**
 * A text with one piece of it drawn as the line's link: a code in the accent and mono, a name underlined in the text's
 * colour. A piece the text does not hold leaves the text plain.
 */
export function WithLink({ text, piece, code }: { text: string; piece: string | null | undefined; code?: boolean }) {
  const at = piece ? text.indexOf(piece) : -1
  if (!piece || at < 0) return <>{text}</>
  const link = code ? <code className="wn-code" dir="ltr">{piece}</code> : <span className="wn-link">{piece}</span>
  return <>{text.slice(0, at)}{link}{text.slice(at + piece.length)}</>
}
