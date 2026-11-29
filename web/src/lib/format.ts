/**
 * Dates in the reader's time zone and ages, in the UI language.
 *
 * The server always sends UTC, and only the display converts, in the zone the session set; with nobody signed in,
 * the browser's. Arabic keeps day/month/year in digits; English names the
 * month so 06/10 is never read as June 10.
 */
import { translate, translateCount, type Lang } from '../i18n/language'

/** Return the zone the browser is in, which an automatic zone follows. */
export function browserZone(): string {
  return Intl.DateTimeFormat().resolvedOptions().timeZone
}

/** The zone every time is shown in: the person's, which the session sets; the browser's until then. */
let zone = browserZone()

/** Return the formatter of a zone's days: "2026-10-27". */
const dayFormatOf = (name: string) => new Intl.DateTimeFormat('en-CA', { timeZone: name })

/** The days of the zone in force, kept: the bell and What's New ask for hundreds a draw, and a new one costs 0.1ms. */
let dayFormat = dayFormatOf(zone)

/** Show every time in this zone from now on: the session calls it with the person's zone. */
export function setTimeZone(next: string): void {
  zone = next
  dayFormat = dayFormatOf(next)
}

/** A day with no time, such as a deferral's return date: no zone moves it. */
const CALENDAR_DAY = /^\d{4}-\d{2}-\d{2}$/

/** Return the parts of a date in the reader's zone, as a map. */
function parts(iso: string, lang: Lang): Record<string, string> {
  const fmt = new Intl.DateTimeFormat('en-GB', {
    timeZone: CALENDAR_DAY.test(iso) ? 'UTC' : zone, year: 'numeric', month: lang === 'en' ? 'short' : '2-digit', day: lang === 'en' ? 'numeric' : '2-digit',
    hour: '2-digit', minute: '2-digit', hour12: false,
  })
  return Object.fromEntries(fmt.formatToParts(new Date(iso)).map((p) => [p.type, p.value]))
}

/**
 * Format a date and time: "6 Oct 2026 00:59" · "06/10/2026 00:59".
 *
 * An empty value gives an empty text.
 */
export function fmtDateTime(iso: string | null | undefined, lang: Lang): string {
  if (!iso) return '—'
  const p = parts(iso, lang)
  return lang === 'en' ? `${p.day} ${p.month} ${p.year} ${p.hour}:${p.minute}` : `${p.day}/${p.month}/${p.year} ${p.hour}:${p.minute}`
}

/**
 * Format a short date and time: "6 Oct 00:59" · "06/10 00:59".
 *
 * An empty value gives an empty text.
 */
export function fmtShort(iso: string | null | undefined, lang: Lang): string {
  if (!iso) return '—'
  const p = parts(iso, lang)
  return lang === 'en' ? `${p.day} ${p.month} ${p.hour}:${p.minute}` : `${p.day}/${p.month} ${p.hour}:${p.minute}`
}

/** Format a day without its year: "14 Oct" · "14/10". */
export function fmtDay(iso: string, lang: Lang): string {
  const p = parts(iso, lang)
  return lang === 'en' ? `${p.day} ${p.month}` : `${p.day}/${p.month}`
}

/** Return how many days from the reader's today to a day such as "2026-10-27": 0 for today, below 0 for a day gone. */
export function daysUntil(day: string, now: Date = new Date()): number {
  const today = dayFormat.format(now)
  return Math.round((Date.parse(day) - Date.parse(today)) / 86_400_000)
}

/**
 * Format today as Home's head says it: "Tuesday 20 October", and the same fields in Arabic with Western digits
 * (CONTRIBUTING.md § Language).
 */
export function fmtToday(lang: Lang, now: Date = new Date()): string {
  const options = { timeZone: zone, weekday: 'long', day: 'numeric', month: 'long' } as const
  return new Intl.DateTimeFormat(lang === 'en' ? 'en-GB' : 'ar-u-nu-latn', options).format(now)
}

/**
 * Return tomorrow in the reader's zone as a date field takes it: "2026-10-25".
 *
 * A deferral's return date is a day after the person's today.
 */
export function tomorrowDay(now: Date = new Date()): string {
  const today = dayFormat.format(now)
  const next = new Date(`${today}T00:00:00Z`)
  next.setUTCDate(next.getUTCDate() + 1)
  return next.toISOString().slice(0, 10)
}

/** Return the reader's day of a moment as "2026-10-27": the bell and What's New group by it. */
export function dayKey(iso: string): string {
  return dayFormat.format(new Date(iso))
}

/** Format a time of day in the reader's zone: "09:05". */
export function fmtTime(iso: string): string {
  const p = parts(iso, 'en')
  return `${p.hour}:${p.minute}`
}

/** Return a zone's offset from UTC at a moment, in minutes. */
function zoneOffset(name: string, now: Date): number {
  const gmt = new Intl.DateTimeFormat('en-GB', { timeZone: name, timeZoneName: 'longOffset' })
    .formatToParts(now).find((p) => p.type === 'timeZoneName')?.value ?? 'GMT'
  const [, sign = '+', hours = '0', minutes = '0'] = /GMT([+-])(\d{2}):(\d{2})/.exec(gmt) ?? []
  return (sign === '-' ? -1 : 1) * (Number(hours) * 60 + Number(minutes))
}

/** Return a zone's name in the list, from its offset in minutes. */
function labelOf(name: string, offset: number): string {
  const city = (name.split('/').pop() ?? name).replace(/_/g, ' ')
  const minutes = Math.abs(offset) % 60
  return `${city}, UTC${offset < 0 ? '-' : '+'}${Math.floor(Math.abs(offset) / 60)}${minutes ? `:${minutes}` : ''}`
}

/** Return a zone's name in the list: "Amman, UTC+3", "New York, UTC-5", "Kolkata, UTC+5:30" (design-system.md § 9.5). */
export function zoneLabel(name: string, now: Date = new Date()): string {
  return labelOf(name, zoneOffset(name, now))
}

/** A zone of the list: its IANA name, and how the list words it. */
export interface ZoneChoice {
  name: string
  label: string
}

/**
 * Return every zone the browser knows and UTC, which its list leaves out, ordered by the offset now, then the city.
 *
 * Each offset is read once, about 90ms in all.
 */
export function allZones(now: Date = new Date()): ZoneChoice[] {
  return [...Intl.supportedValuesOf('timeZone'), 'UTC']
    .map((name) => {
      const offset = zoneOffset(name, now)
      return { name, offset, label: labelOf(name, offset) }
    })
    .sort((a, b) => a.offset - b.offset || a.label.localeCompare(b.label))
    .map(({ name, label }) => ({ name, label }))
}

/** Format a month from its first day, such as "2026-08-01": "Aug 2026" · "08/2026". */
export function fmtMonth(day: string, lang: Lang): string {
  const p = parts(day, lang)
  return lang === 'en' ? `${p.month} ${p.year}` : `${p.month}/${p.year}`
}

/** Format a date: "6 Oct 2026" · "06/10/2026". */
export function fmtDate(iso: string, lang: Lang): string {
  const p = parts(iso, lang)
  return lang === 'en' ? `${p.day} ${p.month} ${p.year}` : `${p.day}/${p.month}/${p.year}`
}

/**
 * Format a short age: "3 days" · "2 hours" · "now".
 *
 * @param now - the current time in milliseconds.
 */
export function age(iso: string, lang: Lang, now = Date.now()): string {
  const minutes = Math.max(0, Math.round((now - new Date(iso).getTime()) / 60000))
  if (minutes < 2) return translate(lang, 'age.now')
  if (minutes < 60) return translateCount(lang, 'age.minutes', minutes)
  const hours = Math.round(minutes / 60)
  if (hours < 24) return translateCount(lang, 'age.hours', hours)
  return translateCount(lang, 'age.days', Math.round(hours / 24))
}

/** Return a whole percentage, with no division by zero. */
export function pct(part: number, whole: number): number {
  return whole ? Math.round((part / whole) * 100) : 0
}

/**
 * Count the days left until a time, rounded up: a link that ends in 20 hours has 1 day left, one that ended has 0.
 *
 * @param now - the current time in milliseconds.
 */
export function daysLeft(iso: string, now = Date.now()): number {
  return Math.max(0, Math.ceil((new Date(iso).getTime() - now) / 86_400_000))
}

/** Join names the way the UI language does: "A, B and C" in English, with the Arabic conjunction in Arabic. */
export function joinNames(names: string[], lang: Lang): string {
  return new Intl.ListFormat(lang, { style: 'long', type: 'conjunction' }).format(names)
}

/** Return a name between the marks that keep it apart from the sentence around it, in either direction. */
export function isolated(text: string): string {
  return `⁨${text}⁩`
}
