/**
 * The bell's feed: the one place that decides how the UI hears of a new notification.
 *
 * In version 2 the UI asks the server every 30 seconds, and stops while its tab is hidden, unless the browser's
 * notifications are allowed (a line shows while the tab is hidden): a hidden tab asks nothing, and
 * the first look at it asks at once. The rest of the UI calls `watchNotifications` and knows nothing of the interval,
 * so a later move to server-sent events changes this file alone. The request never renews the session on the server, so
 * a tab nobody looks at never keeps itself signed in.
 */
import { loadNotifications } from './apiClient'
import type { Notifications } from './types'

/** How often the UI asks the server, in milliseconds. */
export const POLL_MS = 30_000

/**
 * Call `onChange` with the bell now and then every `POLL_MS`, until the returned function is called.
 *
 * A failed ask is skipped and the next one tries again. A hidden tab keeps asking while `options.whileHidden()` says so.
 */
export function watchNotifications(
  onChange: (bell: Notifications) => void, options: { whileHidden?: () => boolean } = {},
): () => void {
  let timer: ReturnType<typeof setInterval> | null = null
  let stopped = false

  /** Ask once and hand the answer on. */
  const ask = async () => {
    try {
      const bell = await loadNotifications()
      if (!stopped) onChange(bell)
    } catch {
      // the server is away, or the session ended and the client's own listener sends the person to sign in
    }
  }
  /** Ask at once and then at each interval; a tab already waiting for its next ask keeps its timer. */
  const start = () => {
    if (timer !== null) return
    void ask()
    timer = setInterval(() => void ask(), POLL_MS)
  }
  /** Stop asking while the tab is hidden. */
  const pause = () => {
    if (timer !== null) clearInterval(timer)
    timer = null
  }
  /** Follow the tab: ask while it shows, wait while it is hidden unless a hidden tab is to keep asking. */
  const follow = () => (document.hidden && !options.whileHidden?.() ? pause() : start())

  document.addEventListener('visibilitychange', follow)
  follow()
  return () => {
    stopped = true
    pause()
    document.removeEventListener('visibilitychange', follow)
  }
}

/** Return whether the browser shows the tool's notifications: it has them, and the person allowed them. */
export const browserNotifies = (): boolean => typeof Notification !== 'undefined' && Notification.permission === 'granted'

/** Show a line as the system's notification while the tab is hidden; pressing it brings the tab to the front. */
export function showInBrowser(title: string, body: string, tag: string): void {
  if (!browserNotifies() || !document.hidden) return
  const shown = new Notification(title, { body, tag })
  shown.onclick = () => {
    window.focus()
    shown.close()
  }
}
