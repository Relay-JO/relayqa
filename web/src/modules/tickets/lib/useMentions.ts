/**
 * The "@" of a field of a ticket's conversation: it opens the list of the project's human
 * members, moves in it with the arrows, picks with Enter, Tab or a click, and keeps the ids of the "@Name" still written.
 */
import { createElement, useEffect, useRef, useState, type KeyboardEvent, type SyntheticEvent } from 'react'

import { MentionList } from '../components/MentionList'
import { insertMention, mentionChoices, mentionIds, mentionQuery, type Mentionable } from './mentions'
import { useProject } from '../../../lib/ProjectContext'
import { useSession } from '../../../lib/SessionContext'

/** Return the field's handlers, the list to draw under it, and the ids its text mentions. */
export function useMentions(text: string, setText: (text: string) => void) {
  const { boot } = useProject()
  const { me } = useSession()
  const [caret, setCaret] = useState<number | null>(null)
  const [active, setActive] = useState(0)
  const [chosen, setChosen] = useState<Mentionable[]>([])
  const field = useRef<HTMLTextAreaElement | null>(null)
  const people: Mentionable[] = boot.people
    .filter((p) => p.kind === 'human' && p.id !== me?.id)
    .map((p) => ({ id: p.id, name: p.name, away: p.away }))
  const query = caret === null ? null : mentionQuery(text, caret)
  const choices = query === null ? [] : mentionChoices(people, query)
  const open = choices.length > 0

  // a name chosen and then deleted is no longer chosen: a reply sent and cleared keeps none for the next (decision 1)
  useEffect(() => {
    setChosen((c) => (c.every((p) => text.includes(`@${p.name}`)) ? c : c.filter((p) => text.includes(`@${p.name}`))))
  }, [text])

  // Esc closes the open list alone: taken on the window before the page's own Esc, which would leave the field (wayBack)
  useEffect(() => {
    if (!open) return
    const onEsc = (e: globalThis.KeyboardEvent) => {
      if (e.key !== 'Escape' || e.target !== field.current) return
      e.preventDefault()
      setCaret(null)
    }
    window.addEventListener('keydown', onEsc, true)
    return () => window.removeEventListener('keydown', onEsc, true)
  }, [open])

  /** Put the person's "@Name" in the text and the caret after it. */
  const pick = (p: Mentionable) => {
    if (caret === null) return
    const next = insertMention(text, caret, p.name)
    setText(next.text)
    setChosen((c) => [...c, p])
    setCaret(next.caret)
    setActive(0)
    requestAnimationFrame(() => field.current?.setSelectionRange(next.caret, next.caret))
  }

  /** Read the caret after each change of the text or of the selection. */
  const onSelect = (e: SyntheticEvent<HTMLTextAreaElement>) => {
    field.current = e.currentTarget
    if (e.currentTarget.selectionStart !== caret) setActive(0)
    setCaret(e.currentTarget.selectionStart)
  }

  /** Move in the open list, or pick; the key is taken so the page and the form see nothing. */
  const onKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (!open) return
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') setActive((a) => (a + (e.key === 'ArrowDown' ? 1 : choices.length - 1)) % choices.length)
    else if (e.key === 'Enter' || e.key === 'Tab') pick(choices[Math.min(active, choices.length - 1)])
    else return
    e.preventDefault()
    e.stopPropagation()
  }

  const list = open ? createElement(MentionList, { choices, active: Math.min(active, choices.length - 1), onPick: pick }) : null
  return { onKeyDown, onSelect, list, chosen, ids: mentionIds(text, chosen) }
}
