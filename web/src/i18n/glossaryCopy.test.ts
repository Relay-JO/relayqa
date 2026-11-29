// @vitest-environment node
// glossaryCopy.test.ts: the copy uses the glossary's terms (CONTEXT.md). The English texts never say case, issue,
// tracking or item; the Arabic texts never use a term the glossary replaced (OLD_ARABIC_TERMS: the old words for item,
// node, check, severity, My tasks and Away, and the long form of retire). api/tests/guards/test_glossary_copy.py holds
// the server's copy to the same terms. Numbers are written in Western digits, never Arabic-Indic ones (owner,
// 2026-10-08). Each list of exceptions is closed: a new entry is added here, with a reason, never by widening the
// pattern.
import { ar } from './ar'
import { en } from './en'

const OLD_ENGLISH_TERMS = /\b(case|cases|issue|issues|tracking|item|items|my work)\b/i
const OLD_ARABIC_TERMS = ['متابعة', 'عقدة', 'بند فحص', 'بند الفحص', 'الشدة', 'بند', 'بنود', 'أعمالي', 'غائب', 'إلى التقاعد', 'مهماتي']
const ARABIC_INDIC_DIGITS = /[٠-٪۰-۹]/
const hasOldArabic = (text: string) => OLD_ARABIC_TERMS.some((term) => text.includes(term))

// key -> why the text keeps the old term
const ENGLISH_EXCEPTIONS: Record<string, string> = {}
const ARABIC_EXCEPTIONS: Record<string, string> = {}

describe('the glossary terms in the copy', () => {
  it('reads both catalogs (an empty read would pass for the wrong reason)', () => {
    expect(Object.keys(en).length).toBeGreaterThan(100)
    expect(Object.keys(ar)).toContain('api.unreachable')
  })

  it('keeps case, issue, tracking and item out of the English texts', () => {
    const hits = Object.entries(en).filter(([key, text]) => OLD_ENGLISH_TERMS.test(text) && !(key in ENGLISH_EXCEPTIONS))
    expect(hits).toEqual([])
  })

  it('the English copy never calls a place in the tree a node', () => {
    expect(Object.entries(en).filter(([, text]) => /\bnodes?\b/i.test(text))).toEqual([])
  })

  it('the English copy never calls a place in the tree a door', () => {
    expect(Object.entries(en).filter(([, text]) => /\bdoors?\b/i.test(text))).toEqual([])
  })

  it('keeps the replaced Arabic terms out of the Arabic texts', () => {
    const hits = Object.entries(ar).filter(([key, text]) => hasOldArabic(text) && !(key in ARABIC_EXCEPTIONS))
    expect(hits).toEqual([])
  })

  it('writes numbers in Western digits in the Arabic texts', () => {
    expect(Object.entries(ar).filter(([, text]) => ARABIC_INDIC_DIGITS.test(text))).toEqual([])
  })

  it('has no exception that no longer applies', () => {
    expect(Object.keys(ARABIC_EXCEPTIONS).filter((key) => !hasOldArabic(ar[key as keyof typeof ar] ?? ''))).toEqual([])
    expect(Object.keys(ENGLISH_EXCEPTIONS).filter((key) => !OLD_ENGLISH_TERMS.test(en[key as keyof typeof en] ?? ''))).toEqual([])
  })
})
