// @vitest-environment node
// format.test.ts: dates and ages follow the UI language — English names the month so 06/10 is never misread, Arabic
// keeps its day/month/year digits, and both are in the reader's zone: Amman here, as the suite's clock is (vite.config.ts).
import { afterEach, expect, vi } from 'vitest'

import { age, allZones, browserZone, dayKey, fmtDate, fmtDateTime, fmtDay, fmtShort, fmtTime, fmtToday, setTimeZone, tomorrowDay, zoneLabel } from './format'

// 2026-10-05 21:59 UTC = 2026-10-06 00:59 in Amman (UTC+3): the date itself crosses midnight
const ISO = '2026-10-05T21:59:00+00:00'

describe('format by language', () => {
  it('writes the date and time in Amman time, per language', () => {
    expect(fmtDateTime(ISO, 'en')).toBe('6 Oct 2026 00:59')
    expect(fmtDateTime(ISO, 'ar')).toBe('06/10/2026 00:59')
    expect(fmtShort(ISO, 'en')).toBe('6 Oct 00:59')
    expect(fmtShort(ISO, 'ar')).toBe('06/10 00:59')
    expect(fmtDate(ISO, 'en')).toBe('6 Oct 2026')
    expect(fmtDate(ISO, 'ar')).toBe('06/10/2026')
    expect(fmtDateTime(null, 'en')).toBe('—')
  })

  it('words an age by count, singular for exactly one', () => {
    const now = new Date(ISO).getTime()
    const ago = (minutes: number) => new Date(now - minutes * 60000).toISOString()
    expect(age(ago(1), 'en', now)).toBe('now')
    expect(age(ago(60), 'en', now)).toBe('1 hour')
    expect(age(ago(180), 'en', now)).toBe('3 hours')
    expect(age(ago(60 * 24 * 3), 'en', now)).toBe('3 days')
    expect(age(ago(60 * 24 * 3), 'ar', now)).toBe('3 أيام')
  })
})

describe("Home's date", () => {
  it('names the day and the month in each language, with Western digits in Arabic', () => {
    const tuesday = new Date('2026-10-20T09:00:00Z')
    expect(fmtToday('en', tuesday)).toBe('Tuesday 20 October')
    expect(fmtToday('ar', tuesday)).toMatch(/20/)
    expect(fmtToday('ar', tuesday)).not.toMatch(/[٠-٩]/)
  })
})

describe("a deferral's earliest day", () => {
  it('is tomorrow in Amman, even in the hours when UTC is still on the day before', () => {
    // 01:00 on 24 October in Amman is 22:00 on 23 October in UTC: tomorrow is the 25th, not the 24th
    expect(tomorrowDay(new Date('2026-10-23T22:00:00Z'))).toBe('2026-10-25')
    expect(tomorrowDay(new Date('2026-10-23T12:00:00Z'))).toBe('2026-10-24')
    // the month and the year turn over
    expect(tomorrowDay(new Date('2026-12-31T12:00:00Z'))).toBe('2027-01-01')
  })
})

describe('the reader\'s zone', () => {
  const NOVEMBER = new Date('2026-11-06T12:00:00Z')

  afterEach(() => {
    vi.restoreAllMocks()
    setTimeZone(browserZone())
  })

  it('shows a time in the zone the session set', () => {
    setTimeZone('Africa/Cairo')
    expect(fmtShort('2026-12-06T21:59:00Z', 'en')).toBe('6 Dec 23:59')
    setTimeZone('Asia/Amman')
    expect(fmtShort('2026-12-06T21:59:00Z', 'en')).toBe('7 Dec 00:59')
  })

  it('keeps a day with no time on that day, west of UTC too', () => {
    setTimeZone('America/New_York')
    expect(fmtDate('2026-10-11', 'en')).toBe('11 Oct 2026')
    expect(fmtDay('2026-10-11', 'en')).toBe('11 Oct')
    expect(fmtDate('2026-10-11T02:00:00Z', 'en')).toBe('10 Oct 2026')  // its twin: a moment moves with the zone
  })

  it('reads a day with the formatter of the zone, not a new one: the bell asks for hundreds a draw', () => {
    setTimeZone('Asia/Tokyo')
    const built = vi.spyOn(Intl, 'DateTimeFormat')
    dayKey('2026-10-10T20:00:00Z')
    expect(built).not.toHaveBeenCalled()
  })

  it('offers UTC, which the browser\'s list leaves out', () => {
    expect(allZones(NOVEMBER).map((zone) => zone.name)).toContain('UTC')
  })

  it('names a zone by its city and its offset', () => {
    expect(zoneLabel('Asia/Amman', NOVEMBER)).toBe('Amman, UTC+3')
    expect(zoneLabel('America/New_York', NOVEMBER)).toBe('New York, UTC-5')
    expect(zoneLabel('Asia/Kolkata', NOVEMBER)).toBe('Kolkata, UTC+5:30')
    expect(zoneLabel('UTC', NOVEMBER)).toBe('UTC, UTC+0')
  })

  it('keys a day in the reader\'s zone', () => {
    setTimeZone('Asia/Tokyo')
    expect(dayKey('2026-10-10T20:00:00Z')).toBe('2026-10-11')
  })

  it('writes a time of day in the reader\'s zone', () => {
    setTimeZone('Asia/Tokyo')
    expect(fmtTime('2026-10-10T20:05:00Z')).toBe('05:05')
  })

  it('orders the zones by their offset, then their city', () => {
    const labels = allZones(NOVEMBER).map((zone) => zone.label)
    expect(labels.indexOf('New York, UTC-5')).toBeLessThan(labels.indexOf('Cairo, UTC+2'))
    expect(labels.indexOf('Cairo, UTC+2')).toBeLessThan(labels.indexOf('Amman, UTC+3'))
    expect(labels.indexOf('Amman, UTC+3')).toBeLessThan(labels.indexOf('Tokyo, UTC+9'))
    expect(labels.length).toBeGreaterThan(300)
  })
})
