// wayBack.test.ts: the stack of places an open check or ticket was opened from
// (docs/design-system.md § 5.3).
import { renderHook } from '@testing-library/react'
import { createElement, type ReactNode } from 'react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'

import { openFrom, STACK_DEPTH, useWayBack, type Origin } from './wayBack'

const at = (label: string): Origin => ({ to: `/p/demo/${label}`, label, icon: 'ti-inbox', scroll: 0 })

describe('the way back', () => {
  it('opening from a list starts a stack of one', () => {
    expect(openFrom(at('tasks'), null, false)).toEqual({ from: [at('tasks')] })
    // a page whose state is not an open item's (a flash, a return) has no stack to extend
    expect(openFrom(at('tasks'), {}, false)).toEqual({ from: [at('tasks')] })
  })

  // a move between checks never puts the check left on the stack, even when there is
  // no stack to pass on; the way back then falls to the page's default origin
  it('moving between checks with no stack starts none', () => {
    expect(openFrom(at('check'), {}, true)).toEqual({ from: [] })
    expect(openFrom(at('check'), null, true)).toEqual({ from: [] })
  })

  it('moving between checks keeps the stack', () => {
    const stack = { from: [at('tasks')] }
    expect(openFrom(at('check.SAL-007'), stack, true)).toEqual({ from: [at('tasks')] })
  })

  it('opening a ticket from a check pushes the check, four deep at most', () => {
    const one = openFrom(at('check.SAL-007'), { from: [at('tasks')] }, false)
    expect(one.from.map((o) => o.label)).toEqual(['tasks', 'check.SAL-007'])
    const full = { from: ['a', 'b', 'c', 'd'].map(at) }
    expect(STACK_DEPTH).toBe(4)
    const pushed = openFrom(at('e'), full, false)
    expect(pushed.from.map((o) => o.label)).toEqual(['b', 'c', 'd', 'e'])
  })

  it('with no stack, the way back is the fallback', () => {
    const wrapper = ({ children }: { children: ReactNode }) => createElement(MemoryRouter, { initialEntries: ['/p/demo/checks/SAL-007'] }, children)
    const { result } = renderHook(() => useWayBack(at('round'), 'SAL-007'), { wrapper })
    expect(result.current.back).toEqual(at('round'))
  })

  it('with a stack, the way back is its last place', () => {
    const entry = { pathname: '/p/demo/checks/SAL-007', state: { from: [at('tasks'), at('tickets')] } }
    const wrapper = ({ children }: { children: ReactNode }) => createElement(MemoryRouter, { initialEntries: [entry] }, children)
    const { result } = renderHook(() => useWayBack(at('round'), 'SAL-007'), { wrapper })
    expect(result.current.back).toEqual(at('tickets'))
  })
})
