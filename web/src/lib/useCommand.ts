/** Run a command from a screen: one place keeps whether it is on its way and the refusal the server gave. */
import { useCallback, useState } from 'react'

import type { ApiError } from './apiClient'

/**
 * Return `execute`, which sends a write and hands its answer to `then`, with `sending` and `refusal` for the screen to
 * draw.
 *
 * What the write made stale is read again by the client before `then` runs (stale.ts); the screen only puts the
 * answer in place, says it in a toast, or moves on. Where the refusal shows is the screen's choice (under a field,
 * in its dialog, above its table).
 */
export function useCommand() {
  const [refusal, setRefusal] = useState<ApiError | null>(null)
  const [sending, setSending] = useState(false)

  /**
   * Send the write; on success clear the refusal and run `then` with the answer.
   *
   * @returns null when it was done, or the refusal, for a dialog that shows it itself.
   */
  const execute = useCallback(async <T,>(send: () => Promise<T>, then?: (answer: T) => void | Promise<void>): Promise<ApiError | null> => {
    setSending(true)
    try {
      const answer = await send()
      setRefusal(null)
      await then?.(answer)
      return null
    } catch (refused) {
      setRefusal(refused as ApiError)
      return refused as ApiError
    } finally {
      setSending(false)
    }
  }, [])

  return { execute, sending, refusal, setRefusal }
}
