// AppToaster.test.tsx: a request the server fails (5xx) or cannot answer shows a danger toast
// with its catalog text, a rejection that belongs to a form stays beside the form, an action on a ticket is confirmed
// by a toast, and the toast speaks the UI's language in its direction.
import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { TicketPage } from '../pages/TicketPage'
import { findToast, member, ticketDetail, toastsMatching, type StubRoutes } from '../../../test/fixtures'
import { openAt } from '../../../test/openAt'

/** Open the ticket, with its action answered by the given response (or a network failure). */
function renderTicket(action: Response | 'offline', routes: StubRoutes = {}) {
  return openAt('/p/demo/tickets/BUG-001', { ticket: <TicketPage /> }, {
    'GET /api/p/{slug}/tickets/{code}': ticketDetail,
    'POST /api/p/{slug}/tickets/{code}/actions': () => {
      if (action === 'offline') throw new TypeError('Failed to fetch')
      return action
    },
    ...routes,
  })
}

/** Write a reply and send it. */
async function reply() {
  const user = userEvent.setup()
  await user.type(await screen.findByRole('textbox'), 'ردّ')
  await user.click(screen.getByRole('button', { name: /Send reply|إرسال الرد/ }))
}

const typeOf = (text: RegExp) => toastsMatching(text)[0]?.getAttribute('data-type')

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
})

describe('toasts', () => {
  // the box beside the action still says it failed too: the page cannot tell a 5xx from a rejection it owns
  it('a server failure shows a danger toast with the catalog text', async () => {
    renderTicket(new Response('boom', { status: 500 }))
    await reply()
    await findToast(/The request failed \(500\)/)
    expect(typeOf(/The request failed \(500\)/)).toBe('error')
  })

  it('a server that cannot be reached shows a danger toast', async () => {
    renderTicket('offline')
    await reply()
    await findToast(/The server cannot be reached/)
    expect(typeOf(/The server cannot be reached/)).toBe('error')
  })

  it('a rejection that belongs to the form stays beside it, with no toast', async () => {
    renderTicket(new Response(JSON.stringify({ code: 'BAD', message: 'not now' }), { status: 409 }))
    await reply()
    expect((await screen.findByText('not now')).className).toBe('error-box')
    expect(toastsMatching(/not now/)).toEqual([])
  })

  it('an action on a ticket is confirmed by a toast', async () => {
    renderTicket(new Response(JSON.stringify(ticketDetail), { status: 200, headers: { 'Content-Type': 'application/json' } }))
    await reply()
    expect(await findToast(/Reply sent on BUG-001/)).toBeTruthy()
    expect(typeOf(/Reply sent on BUG-001/)).toBe('success')
  })

  it('speaks Arabic right-to-left when the UI is Arabic', async () => {
    localStorage.setItem('relayqa.lang', 'ar')
    renderTicket(new Response('boom', { status: 500 }), { 'GET /api/me': { ...member, lang: 'ar' } })
    await reply()
    const text = await findToast(/تعذّر الطلب \(500\)/)
    expect(text).toContain('500')
    expect(document.querySelector('[data-sonner-toaster]')?.getAttribute('dir')).toBe('rtl')
  })
})
