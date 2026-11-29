/**
 * The result form of the open check: what the person picked, what the rules allow, and the save.
 *
 * Moved unchanged out of the check page, which became its parts. "Fail" or "note" opens a ticket automatically, and
 * "pass" closes the ones awaiting retest, on the server; here the rules are only displayed.
 */
import { useState } from 'react'

import { useLanguage } from '../../../i18n/language'
import { useProject } from '../../../lib/ProjectContext'
import type { Attachment, CheckDetail, Result, ResultIn, ResultSaved } from '../../../lib/types'
import { useCommand } from '../../../lib/useCommand'

/** Where the person goes after a save: the next check, back where the check was opened from, or out with nothing left. */
export type AfterSave = 'next' | 'back' | 'exit'

/** A ticket kind a result or a step names. */
type ResultTicketKind = NonNullable<ResultIn['ticket_kind']>

/** One ticket a save opens from its steps: the step that opens it, then the steps that joined it, and its kind. */
export interface StepOpening {
  steps: number[]
  kind: ResultTicketKind | null
}

/** Return a saved result's step results by step number; none for no result. */
function stepResultsOf(saved: Result | null): Record<number, string> {
  return Object.fromEntries((saved?.steps ?? []).map((s) => [s.step_no, s.result]))
}

/** Return a saved result's step notes by step number; none for no result. */
function stepNotesOf(saved: Result | null): Record<number, string> {
  return Object.fromEntries((saved?.steps ?? []).map((s) => [s.step_no, s.note ?? '']))
}

/**
 * Hold the result form of a check.
 *
 * @param onSaved - runs after a save, with its answer and where the person asked to go.
 */
export function useResultForm(c: CheckDetail, onSaved: (out: ResultSaved, after: AfterSave) => void) {
  const { api, boot, label } = useProject()
  const { t } = useLanguage()
  const mayRecord = c.allowed_actions.includes('record_result')
  // the languages the check takes, each with its latest result in the round in view; none for a project with no language.
  // The form, the title and the earlier results are the language picked's: the first with no result, else the first
  const languages = c.product_languages
  const firstPick = () => (languages.find((l) => !l.result) ?? languages[0])?.product_language.id ?? null
  const [pickedId, setPickedId] = useState<number | null>(firstPick)
  const picked = languages.find((l) => l.product_language.id === pickedId) ?? null
  const recorded = picked ? picked.result : c.current_result
  const round = boot.round_in_view
  // a closed round may be in view: its results are shown, and none is recorded in it
  const running = round?.status === 'running' ? round : null
  const [result, setResult] = useState<string | null>(recorded?.result ?? null)
  const [severityPicked, setSeverity] = useState<string | null>(recorded?.severity ?? null)
  const [ticketKind, setTicketKind] = useState<ResultTicketKind | null>(null)
  const [note, setNote] = useState(recorded?.note ?? '')
  // the open ticket a "blocked" result waits for; empty when its reason is the note
  const [blockedBy, setBlockedBy] = useState(recorded?.blocked_by ?? '')
  const [images, setImages] = useState<Attachment[]>([])
  const [steps, setSteps] = useState<Record<number, string>>(stepResultsOf(recorded))
  // each step's own note — what was seen in that step, apart from the overall note
  const [stepNotes, setStepNotes] = useState<Record<number, string>>(stepNotesOf(recorded))
  // each bad step that opens a ticket names its kind (a note) and its severity
  const [stepKinds, setStepKinds] = useState<Record<number, ResultTicketKind>>({})
  const [stepSeverities, setStepSeverities] = useState<Record<number, string>>({})
  // each bad step joined to an earlier bad step's ticket, by its host's number: one cause, one ticket
  const [stepJoins, setStepJoins] = useState<Record<number, number>>({})
  const { execute, sending, refusal } = useCommand()
  const scenario = c.check_kind === 'scenario'
  // which results take a severity and which a note takes, from the lookups
  const takesSeverity = (code: string | null) => !!boot.lookups.results.find((r) => r.code === code)?.takes_severity
  /** The severities a result offers: every one for "fail", the note's for "note", none for another. */
  const severitiesFor = (code: string | null) => !takesSeverity(code) ? []
    : boot.lookups.severities.filter((s) => code !== 'note' || s.for_note)
  const severityFits = (code: string | null, sv: string | null) => !sv || severitiesFor(code).some((s) => s.code === sv)
  // the severity the form holds: the one picked while the result takes it; a saved row's "blocker" on a note, or a
  // severity on a pass, saved before the form checked it, is none
  const severity = severityFits(result, severityPicked) ? severityPicked : null
  // "unclear": a question about the check text, not a defect — no severity, and the question is required (the server
  // enforces it)
  const unclear = result === 'unclear'
  // "blocked": the whole check could not be checked — no severity, and its reason is the note or an open ticket
  const blockedResult = result === 'blocked'
  // A scenario: the overall result is never better than the worst step ("n/a" has no badness), "pass" needs every step,
  // "fail" needs a failed step, and an overall worse than every step needs what did not happen at the end. Each
  // result's badness comes from the server (rank); the server enforces the rule, and here it is only displayed.
  const rankOf = (code: string | null | undefined) => (code ? label('results', code)?.rank ?? null : null)
  const ranked = Object.entries(steps).map(([n, r]) => [Number(n), rankOf(r)] as const).filter(([, r]) => r !== null) as [number, number][]
  const worst = scenario && ranked.length ? Math.max(...ranked.map(([, r]) => r)) : null
  const worstStep = worst === null ? null : Math.min(...ranked.filter(([, r]) => r === worst).map(([n]) => n))
  const allSteps = Object.keys(steps).length >= c.current.steps.length
  const anyFailed = Object.values(steps).includes('fail')
  const tooGood = (code: string) => {
    const rank = rankOf(code)
    return rank !== null && ((worst !== null && rank < worst) || (scenario && code === 'pass' && !allSteps))
  }
  /**
   * Return the reason an overall result is blocked, or null.
   *
   * The steps do not allow it when it is better than the worst, "pass" comes before every step, or "fail" has no failed
   * step.
   */
  const disallowed = (code: string) =>
    tooGood(code) ? t('check.blockedTooGood')
      : scenario && code === 'fail' && !anyFailed ? t('check.blockedFail') : null
  const worseThanSteps = worst !== null && (rankOf(result) ?? -1) > worst
  // "note" opens a new ticket where the server's table says so (`new_ticket_at`, its rule `opens_new_ticket`), for the
  // language picked and the worst bad step; "fail" always opens a bug
  const badStep = worst !== null && worst > 0 ? worstStep : null
  const opening = c.new_ticket_at.find((row) => row.product_language_id === (picked?.product_language.id ?? null))
  // a step that failed or got a note, and that no open ticket covers, opens its own ticket
  const stepOpens = (n: number) => scenario && (result === 'fail' || result === 'note') && !!opening
    && opening.steps.includes(n) && (steps[n] === 'fail' || steps[n] === 'note')
  // the whole check opens one: a field check, or a scenario's note with no bad step
  const needsKind = result === 'note' && !!opening && badStep === null && opening.without_step
  const needsSeverity = (!scenario && result === 'fail') || needsKind  // a ticket names its severity
  // the grouping of the steps' tickets, said once: the cards, the save's line and the save read it. A step joins an
  // earlier step's ticket, by that host's number; a step that opens no ticket joins none
  const joinOf = (n: number): number | null => (stepOpens(n) ? stepJoins[n] ?? null : null)
  /** Return the steps that joined this step's ticket, in step order. */
  const joinedTo = (host: number): number[] => c.current.steps.map((s) => s.step_no).filter((m) => joinOf(m) === host)
  // the earlier steps whose ticket this one may join: of its result, opening their own ticket in this save
  const joinable = (n: number) => stepOpens(n)
    ? c.current.steps.map((s) => s.step_no).filter((m) => m < n && stepOpens(m) && steps[m] === steps[n] && joinOf(m) === null)
    : []
  // a joined step asks nothing: it takes its host's kind and severity
  const stepMissing = c.current.steps.some((s) => stepOpens(s.step_no) && joinOf(s.step_no) === null
    && (!stepSeverities[s.step_no] || (steps[s.step_no] === 'note' && !stepKinds[s.step_no])))
  // what the save opens from its steps, each host with the steps that joined it (design-system § 9.3)
  const openingsLine: StepOpening[] = c.current.steps
    .filter((s) => stepOpens(s.step_no) && joinOf(s.step_no) === null)
    .map((s) => ({
      steps: [s.step_no, ...joinedTo(s.step_no)],
      kind: steps[s.step_no] === 'fail' ? 'bug' : stepKinds[s.step_no] ?? null,
    }))
  const cannotSave = (needsKind && !ticketKind) || (needsKind && !severity) || ((unclear || worseThanSteps) && !note.trim())
    || (blockedResult && !note.trim() && !blockedBy) || stepMissing

  // the step cards open folded except the first step without a result — where the tester starts
  const firstWithoutResult = (done: Record<number, string>) => {
    const first = c.current.steps.find((s) => !(s.step_no in done))
    return new Set(first ? [first.step_no] : [])
  }
  const [openSteps, setOpenSteps] = useState<Set<number>>(() => firstWithoutResult(steps))

  /** Pick a language: the form, the steps and the earlier results become that language's, as its saved result has them. */
  function pickLanguage(id: number) {
    setPickedId(id)
    fill(languages.find((l) => l.product_language.id === id)?.result ?? null)
  }

  /** Fill the form from a saved result, or empty it for none. */
  function fill(saved: Result | null) {
    setResult(saved?.result ?? null)
    setSeverity(saved?.severity ?? null)
    setNote(saved?.note ?? '')
    setBlockedBy(saved?.blocked_by ?? '')
    setTicketKind(null)
    setStepKinds({})
    setStepSeverities({})
    setStepJoins({})
    setImages([])
    setSteps(stepResultsOf(saved))
    setStepNotes(stepNotesOf(saved))
    setOpenSteps(firstWithoutResult(stepResultsOf(saved)))
  }
  const languagesLeft = languages.filter((l) => !l.result).length
  // the page stays open while the person moves to another check: the form starts over for it, as it opened on the first
  const [formOf, setFormOf] = useState(c.code)
  if (formOf !== c.code) {
    setFormOf(c.code)
    const first = firstPick()
    if (first === null) {
      setPickedId(null)
      fill(c.current_result)
    } else pickLanguage(first)
  }

  /** Open or fold a step card. */
  function toggleStep(stepNo: number) {
    setOpenSteps((prev) => {
      const next = new Set(prev)
      if (next.has(stepNo)) next.delete(stepNo)
      else next.add(stepNo)
      return next
    })
  }

  /** Pick the check's result. */
  function pickResult(code: string) {
    if (!severityFits(code, severity)) setSeverity(null)
    setResult(code)
  }

  /**
   * Record a step's result, and lift the overall result to the worst one if it was better.
   *
   * A step's first result opens the next step without a result; a first "pass" also folds it, any other first result
   * keeps it open for its note, and changing a recorded result keeps it open too.
   */
  function pickStep(stepNo: number, code: string) {
    const next = { ...steps, [stepNo]: code }
    setSteps(next)
    if (!severityFits(code, stepSeverities[stepNo] ?? null)) {
      setStepSeverities((prev) => Object.fromEntries(Object.entries(prev).filter(([n]) => Number(n) !== stepNo)))
    }
    // another result is another cause: the step leaves its join, and the steps that joined it leave theirs
    if (steps[stepNo] !== code) joinTo(stepNo, null, true)
    if (!(stepNo in steps)) {
      const following = c.current.steps.find((s) => s.step_no > stepNo && !(s.step_no in next))
      setOpenSteps((prev) => {
        const open = new Set(prev)
        if (code === 'pass') open.delete(stepNo)
        if (following) open.add(following.step_no)
        return open
      })
    }
    const ranks = Object.values(next).map(rankOf).filter((r): r is number => r !== null)
    const top = ranks.length ? Math.max(...ranks) : null
    if (top !== null && (rankOf(result) ?? -1) < top) {
      setResult(boot.lookups.results.find((r) => r.rank === top)?.code ?? result)
    }
  }
  /**
   * Join a step to an earlier step's ticket, or split it out with null.
   *
   * @param hostToo - also split the steps that joined this one, as when its result changes.
   */
  function joinTo(stepNo: number, host: number | null, hostToo = host === null) {
    setStepJoins((prev) => {
      const next = { ...prev }
      if (host === null) delete next[stepNo]
      else next[stepNo] = host
      if (hostToo) for (const m of Object.keys(next).map(Number)) if (next[m] === stepNo) delete next[m]
      return next
    })
  }
  // your result is on an older version of the text: the check was rewritten after it, so it is tested again
  const outOfScope = c.in_scope === false
  const textChanged = !!recorded && recorded.check_version !== c.current.version
  // the person records here now: a running round, an active check at an active place in it, and the right to
  const recording = !!running && c.is_active && c.place_is_live && !outOfScope && !c.not_in_round_languages && mayRecord
  const canSave = recording && !!result && !sending && !cannotSave
  // the earlier results of the language picked alone; of every one for a check with no language
  const earlier = picked ? c.earlier_results.filter((r) => r.product_language?.id === picked.product_language.id) : c.earlier_results

  /** Save the result, then go where the person asked. */
  async function save(after: AfterSave) {
    if (!result || !running) return
    await execute(() => api.recordResult(running.id, c.code, {
      result, severity: !scenario || badStep === null ? severity : null, note: note || null, attachment_ids: images.map((i) => i.id),
      ticket_kind: needsKind ? ticketKind : null, blocked_by: blockedResult ? blockedBy || null : null,
      product_language_id: picked?.product_language.id,
      steps: Object.entries(steps).map(([n, r]) => {
        const joined = joinOf(Number(n))
        return {
          step_no: Number(n), result: r, note: stepNotes[Number(n)]?.trim() || null, with_step: joined,
          ticket_kind: r === 'note' && stepOpens(Number(n)) && joined === null ? stepKinds[Number(n)] ?? null : null,
          severity: stepOpens(Number(n)) && joined === null ? stepSeverities[Number(n)] ?? null : null,
        }
      }),
    }), (out) => {
      setImages([])
      onSaved(out, after)
    })
  }

  return {
    mayRecord, languages, picked, recorded, round, running, result, pickResult, severity, setSeverity, ticketKind, setTicketKind,
    note, setNote, blockedBy, setBlockedBy, images, setImages, steps, stepNotes, setStepNotes, stepKinds, setStepKinds,
    stepSeverities, setStepSeverities, joinOf, joinedTo, joinable, joinTo, openingsLine, scenario, unclear, blockedResult, worstStep, allSteps, anyFailed, disallowed,
    worseThanSteps, badStep, stepOpens, needsKind, needsSeverity, openSteps, pickLanguage, languagesLeft, toggleStep,
    pickStep, outOfScope, textChanged, recording, canSave, sending, refusal, save, earlier, severitiesFor,
    showsSeverity: takesSeverity(result),
  }
}

/** What `useResultForm` holds. */
export type ResultForm = ReturnType<typeof useResultForm>
