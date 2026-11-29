// @vitest-environment node
import { describe, expect, it } from 'vitest'

import { ar } from '../../../i18n/ar'
import { en } from '../../../i18n/en'
import { detailText } from './securityDetail'
import type { SecurityEvent } from '../../../lib/types'

const event = (event_type: SecurityEvent['event_type'], detail: string | null): SecurityEvent =>
  ({ id: 1, at: '2026-10-30T02:03:00Z', event_type, detail, name_en: '', name_ar: '', done_by: 1, done_by_name: 'Lina', ip: '127.0.0.1', project_slug: 'demo' }) as SecurityEvent
const inArabic = (key: keyof typeof ar) => ar[key]
const inEnglish = (key: keyof typeof en) => en[key]

describe("the security log's detail", () => {
  it('names the roles of a change, before and after, in the reader\'s language', () => {
    expect(detailText(event('roles_changed', 'developer -> tester,developer'), inArabic)).toBe('مطوّر -> فاحص،مطوّر')
    expect(detailText(event('member_added', 'developer,tester'), inEnglish)).toBe('Developer, Tester')
  })

  it('tells the two fixed words, and leaves an email, a slug and nothing as they are', () => {
    expect(detailText(event('owner_granted', 'transfer'), inArabic)).toBe('نقل')
    expect(detailText(event('password_changed', 'reset link'), inEnglish)).toBe('Reset link')
    // an email that starts with a role's code is no role: only the events that carry roles are read as roles
    expect(detailText(event('reset_link_asked', 'owner@example.com'), inArabic)).toBe('owner@example.com')
    expect(detailText(event('sign_in', null), inArabic)).toBeNull()
  })

  it('tells why a reset request sent nothing, after the email', () => {
    expect(detailText(event('reset_link_asked', 'sara@example.com · over the limit'), inArabic)).toBe('sara@example.com · تجاوز الحد')
    expect(detailText(event('reset_link_asked', 'sara@example.com · suspended'), inArabic)).toBe('sara@example.com · موقوف')
    expect(detailText(event('reset_link_asked', 'sara@example.com · suspended'), inEnglish)).toBe('sara@example.com · Suspended')
  })
})
