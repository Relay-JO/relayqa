/**
 * The state of a check being written or changed, and its save (docs/design-system.md § 9.1).
 *
 * The rules are the ones the check form had: a field check is one step and a scenario several (the server refuses
 * anything else with its own text); a change of the text, which makes a new version, asks for the reason for the change,
 * and "other" for its note.
 */
import { useState } from 'react'

import { useProject } from '../../../lib/ProjectContext'
import type { CheckCreate, CheckDetail, CheckKind, CheckLanguagesCode, DraftOut } from '../../../lib/types'
import { useCommand } from '../../../lib/useCommand'

/** A scenario step as the card edits it. */
export interface StepForm { action: string; expected: string }

/** A step with no words. */
const blankStep = (): StepForm => ({ action: '', expected: '' })

/** The type a new check starts with when the address names none. */
const DEFAULT_TYPE = 'display'

/** What the form starts from: the check being changed, or the place and the type of a new one. */
export interface FormSource {
  /** The check being changed; null for a new check. */
  check: CheckDetail | null
  /** The place a new check is written in. */
  nodeId: number
  /** The type a new check starts with; null for the default. */
  type: string | null
  /** The draft check whose text the form starts from. */
  draft?: DraftOut
}

/** The fields a source starts with. */
function fieldsOf({ check, nodeId, type, draft }: FormSource) {
  if (draft) {
    return {
      nodeId, kind: draft.check_kind as CheckKind, element: draft.element, checkType: draft.check_type,
      steps: draft.steps.map((s) => ({ action: s.action, expected: s.expected })), related: draft.related_ticket_code ?? '',
      languages: draft.languages as CheckLanguagesCode, languageIds: draft.product_language_ids, changeReason: '', changeNote: '',
    }
  }
  return {
    nodeId,
    kind: check?.check_kind ?? 'field' as CheckKind,
    element: check?.current.element ?? '',
    checkType: check?.current.check_type ?? type ?? DEFAULT_TYPE,
    steps: check?.current.steps.map((s) => ({ action: s.action, expected: s.expected })) ?? [blankStep()],
    related: check?.related_ticket?.code ?? '',
    languages: check?.languages ?? 'none' as CheckLanguagesCode,
    languageIds: check?.product_language_ids ?? [],
    changeReason: '',
    changeNote: '',
  }
}

/**
 * Hold the fields of a check and save them.
 *
 * `save` creates the check, or updates it with the reason for the change when the text changed; `reset` puts every field
 * back to where the source has it, and `clear` empties the text for another check of the same place and type.
 */
export function useCheckForm(source: FormSource) {
  const { api } = useProject()
  const { execute, sending, refusal, setRefusal } = useCommand()
  const [fields, setFields] = useState(() => fieldsOf(source))
  const { check } = source
  const set = (patch: Partial<ReturnType<typeof fieldsOf>>) => setFields((now) => ({ ...now, ...patch }))

  // the text the server compares: a change of it is a new version, which needs the reason for the change
  const textChanged = !!check && (fields.element.trim() !== check.current.element || fields.checkType !== check.current.check_type
    || fields.steps.length !== check.current.steps.length
    || fields.steps.some((s, i) => s.action.trim() !== check.current.steps[i].action || s.expected.trim() !== check.current.steps[i].expected))
  // the fields a save waits on that are empty: the reason only when the text changed, and its note only for "other"
  const missing = {
    element: !fields.element.trim(),
    steps: fields.steps.map((s) => ({ action: !s.action.trim(), expected: !s.expected.trim() })),
    reason: textChanged && !fields.changeReason,
    note: textChanged && fields.changeReason === 'other' && !fields.changeNote.trim(),
  }
  const complete = !missing.element && missing.steps.every((s) => !s.action && !s.expected) && !missing.reason && !missing.note
  // how many saves were asked for with a field empty: the fields are marked from the first, and each one moves the focus
  const [tries, setTries] = useState(0)

  /** Empty the text, keeping the place, the type and the kind: the next check of a run in the same place. */
  const clear = () => { set({ element: '', steps: [blankStep()], changeReason: '', changeNote: '' }); setTries(0) }

  // what a save sends of the fields, whichever act it is
  const written = {
    check_kind: fields.kind, check_type: fields.checkType, element: fields.element, steps: fields.steps,
    related_ticket_code: fields.related || null, languages: fields.languages,
    product_language_ids: fields.languages === 'some' ? fields.languageIds : [],
  }

  /** Return the fields as the text of a new check at the place chosen. */
  const text = (): CheckCreate => ({ node_id: fields.nodeId, ...written })

  /**
   * Save the check and hand the answer to `then`.
   *
   * @param another - the person stays for another check: the text is emptied once the save is done.
   */
  async function save(another: boolean, then: (saved: CheckDetail) => void) {
    const body = {
      ...written,
      ...(textChanged ? { change_reason: fields.changeReason, change_note: fields.changeNote || null } : {}),
    }
    await execute(() => check ? api.updateCheck(check.code, body) : api.createCheck({ node_id: source.nodeId, ...body }), (saved) => {
      if (another) clear()
      then(saved)
    })
  }

  return {
    ...fields, textChanged, complete, sending, refusal, save, clear, text, tries,
    /** The empty fields to mark: none until a save is asked for with one empty. */
    marked: tries > 0 ? missing : null,
    /** A save was asked for with a field empty: mark the empty fields. */
    markMissing: () => setTries((n) => n + 1),
    setNodeId: (nodeId: number) => set({ nodeId }),
    reset: () => { setFields(fieldsOf(source)); setRefusal(null); setTries(0) },
    setElement: (element: string) => set({ element }),
    setCheckType: (checkType: string) => set({ checkType }),
    setRelated: (related: string) => set({ related }),
    setLanguages: (languages: CheckLanguagesCode) => set({ languages }),
    setLanguageIds: (languageIds: number[]) => set({ languageIds }),
    setChangeReason: (changeReason: string) => set({ changeReason }),
    setChangeNote: (changeNote: string) => set({ changeNote }),
    /** Change the kind: a field check keeps its first step alone, a scenario starts with at least two. */
    setKind: (kind: CheckKind) => setFields((now) => ({
      ...now, kind,
      steps: kind === 'field' ? now.steps.slice(0, 1) : now.steps.length > 1 ? now.steps : [...now.steps, blankStep()],
    })),
    setStep: (i: number, patch: Partial<StepForm>) => setFields((now) => ({ ...now, steps: now.steps.map((s, j) => (j === i ? { ...s, ...patch } : s)) })),
    addStep: () => setFields((now) => ({ ...now, steps: [...now.steps, blankStep()] })),
    removeStep: (i: number) => setFields((now) => ({ ...now, steps: now.steps.filter((_, j) => j !== i) })),
  }
}
