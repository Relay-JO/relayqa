/**
 * The meeting point of the server's colours and the interface's.
 *
 * The server names a colour for every catalog value (green · red · amber · blue · olive · grey); the interface draws it
 * with its own meaning colours (docs/design-system.md § 2). This is the one place the two meet: the server and the
 * database keep their names.
 */
import type { ServerTone } from './types'

/** An interface tone, as the design system names it. */
export type Tone = 'success' | 'danger' | 'warning' | 'info' | 'purple' | 'neutral'

/** Each server colour and the interface colour it becomes. */
export const SERVER_TONES: Record<ServerTone, Tone> = {
  green: 'success',
  red: 'danger',
  amber: 'warning',
  blue: 'info',
  olive: 'purple',
  grey: 'neutral',
}

/** Return the interface colour of a server colour, neutral for none. */
export function toneOf(server: ServerTone | null | undefined): Tone {
  return (server && SERVER_TONES[server]) || 'neutral'
}

/** Return the colour a server colour is drawn in where no class sets `--tone`: a bar's part, a chart's line. */
export function toneColour(server: ServerTone | null | undefined): string {
  const tone = toneOf(server)
  return `var(--${tone === 'neutral' ? 'text-muted' : tone})`
}

/** Return the CSS class that sets `--tone` for a server colour (`t-success` …). */
export function toneClass(server: ServerTone | null | undefined): string {
  return `t-${toneOf(server)}`
}
