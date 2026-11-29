// @vitest-environment node
// Repeat keys survive an unanswered write and end when its answer arrives; a refusal reaches its caller as sent.
import { afterEach, expect, it, vi } from 'vitest'
import { ApiError, projectApi } from './apiClient'

const given = { kind: 'bug' as const, title: 'Synthetic repeated ticket', severity: 'major', steps_to_reproduce: 'Open' }

/** Return the header carried by the indexed fetch call. */
function key(fetcher: ReturnType<typeof vi.fn>, index: number): string | undefined {
  return (fetcher.mock.calls[index][1].headers as Record<string, string>)['Repeat-Key']
}

/** Return a synthetic JSON answer or rejection. */
function answer(status: number): Response {
  return new Response(JSON.stringify(status >= 400 ? { code: 'SYNTHETIC', message: 'Synthetic refusal' } : {}), { status })
}

afterEach(() => vi.unstubAllGlobals())

it("gives the caller the server's own words for a wrong input", async () => {
  const refused = { code: 'INPUT_INVALID', message: 'Invalid input: title', params: { fields: ['title'] } }
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify(refused), { status: 422 })))
  const error = await projectApi('refused-input').createTicket(given).catch((thrown: unknown) => thrown as ApiError)
  expect(error).toBeInstanceOf(ApiError)
  const { status, code, message, params } = error as ApiError
  expect({ status, code, message, params }).toEqual({ status: 422, ...refused })
})

it('keeps the key of a write whose network answer was lost', async () => {
  const fetcher = vi.fn().mockRejectedValueOnce(new TypeError('Synthetic network loss')).mockResolvedValue(answer(201))
  vi.stubGlobal('fetch', fetcher)
  const api = projectApi('repeat-network')
  await expect(api.createTicket(given)).rejects.toThrow()
  await api.createTicket(given)
  expect(key(fetcher, 0)).toBeTruthy()
  expect(key(fetcher, 1)).toBe(key(fetcher, 0))
})

it('ends the key after a successful answer', async () => {
  const fetcher = vi.fn().mockImplementation(async () => answer(201))
  vi.stubGlobal('fetch', fetcher)
  const api = projectApi('repeat-success')
  await api.createTicket(given)
  await api.createTicket(given)
  expect(key(fetcher, 1)).not.toBe(key(fetcher, 0))
})

it.each([409, 503])('ends a key on 409 and keeps it on 503: %s', async status => {
  const fetcher = vi.fn().mockResolvedValueOnce(answer(status)).mockResolvedValueOnce(answer(201))
  vi.stubGlobal('fetch', fetcher)
  const api = projectApi(`repeat-status-${status}`)
  await expect(api.createTicket(given)).rejects.toThrow()
  await api.createTicket(given)
  expect(key(fetcher, 1) === key(fetcher, 0)).toBe(status === 503)
})

it('gives different bodies different keys and gives a read none', async () => {
  const fetcher = vi.fn().mockRejectedValueOnce(new TypeError('Synthetic network loss'))
    .mockResolvedValueOnce(answer(201)).mockResolvedValueOnce(answer(200))
  vi.stubGlobal('fetch', fetcher)
  const api = projectApi('repeat-body')
  await expect(api.createTicket(given)).rejects.toThrow()
  await api.createTicket({ ...given, title: 'Another synthetic title' })
  await api.bootstrap()
  expect(key(fetcher, 1)).not.toBe(key(fetcher, 0))
  expect(key(fetcher, 2)).toBeUndefined()
})

it('keeps the key when a successful response loses its JSON body', async () => {
  const lost = answer(201)
  vi.spyOn(lost, 'json').mockRejectedValueOnce(new TypeError('Synthetic response interrupted'))
  const fetcher = vi.fn().mockResolvedValueOnce(lost).mockResolvedValueOnce(answer(201))
  vi.stubGlobal('fetch', fetcher)
  const api = projectApi('repeat-lost-body')
  await expect(api.createTicket(given)).rejects.toThrow()
  await api.createTicket(given)
  expect(key(fetcher, 1)).toBe(key(fetcher, 0))
})

it('can write over LAN HTTP where randomUUID is unavailable', async () => {
  vi.stubGlobal('crypto', { getRandomValues: crypto.getRandomValues.bind(crypto) })
  const fetcher = vi.fn().mockResolvedValue(answer(201))
  vi.stubGlobal('fetch', fetcher)
  await projectApi('repeat-lan').createTicket(given)
  expect(key(fetcher, 0)).toMatch(/^[A-Za-z0-9_-]{8,64}$/)
})
