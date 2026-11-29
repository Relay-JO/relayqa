// @vitest-environment node
import { describe, expect, it } from 'vitest'

import { insertMention, mentionChoices, mentionIds, mentionQuery, splitMentions } from './mentions'

const hala = { id: 9, name: 'Hala Mansour', away: false }
const rana = { id: 4, name: 'Rana Haddad', away: true }

describe('mentions', () => {
  it('reads the query the caret stands after', () => {
    expect(mentionQuery('hi @ha', 6)).toBe('ha')
    expect(mentionQuery('hi @', 4)).toBe('')
    expect(mentionQuery('@Hala Mansour hi', 16)).toBeNull()  // a space past the name closes it
    expect(mentionQuery('mail@ha', 7)).toBeNull()  // an "@" inside a word is no mention
  })

  it('lists names containing the query, the available first', () => {
    expect(mentionChoices([rana, hala], 'ha').map((p) => p.id)).toEqual([9, 4])
    expect(mentionChoices([rana, hala], 'man').map((p) => p.id)).toEqual([9])
  })

  it('puts "@Name " in place of the query and the caret after it', () => {
    expect(insertMention('hi @ha ok', 6, 'Hala Mansour')).toEqual({ text: 'hi @Hala Mansour  ok', caret: 17 })
  })

  it('drops an id whose name was deleted', () => {
    expect(mentionIds('ask @Hala Mansour', [rana, hala])).toEqual([9])
  })

  it('splits the "@Name" parts out of a text', () => {
    expect(splitMentions('ask @Hala Mansour now', ['Hala Mansour'])).toEqual([
      { text: 'ask ', mention: false }, { text: '@Hala Mansour', mention: true }, { text: ' now', mention: false }])
  })
})
