/** The note that says what the server refused, drawn the one way each place draws it. */
import { Callout } from './AuthShell'

/**
 * Draw the message of a refusal, or nothing when there is none.
 *
 * A dialog and a form draw it as a callout; a page draws it in its error box, where it may stand beside the error of a
 * read (`error ?? refusal?.message`).
 *
 * @param message - the refusal's message; empty draws nothing.
 * @param box - draw it in the page's error box, not as a callout.
 */
export function RefusalNote({ message, box = false }: { message?: string | null; box?: boolean }) {
  if (!message) return null
  return box ? <div className="error-box">{message}</div> : <Callout tone="danger">{message}</Callout>
}
