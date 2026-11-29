---
paths:
  - "api/**"
  - "web/src/**"
  - "tools/**"
---

# Code style: names and comments

The single source for how code here is named and documented. `CONTRIBUTING.md` points here. Each clause states its
rule, the check that fails when the rule breaks (or "the review", when no test holds it), and why. Every test named
runs in the server suite or the web tests (`CONTRIBUTING.md` § Before a merge); a lint named runs in the editor only.

## Names

A domain concept takes its English term from the glossary (`CONTEXT.md`), in every layer. Its spelling then follows the
layer:

| Layer | Shape | Example |
|---|---|---|
| Python module | `snake_case.py`, one file per decision in its module's package | `views/my_tasks.py` |
| Python class | `PascalCase` | `CheckVersion` |
| Python function, variable | `snake_case`; a module-private helper starts with `_` | `next_ticket_code`, `_add_event` |
| Python constant | `UPPER_SNAKE_CASE` | `ACTIONS`, `PARKED` |
| Table | plural `snake_case` | `rounds`, `check_versions` |
| Column | `snake_case`; a foreign key is `<thing>_id`, a human-readable code is `<thing>_code` | `round_id`, `check_code` |
| API path | plural nouns; an action that is not create/read/update is a verb segment at the end | `/rounds/{round_id}/close` |
| Error code | `<THING>_<PROBLEM>` in `UPPER_SNAKE_CASE`, defined once in `ERROR_CATALOG` | `ROUND_NOT_FOUND` |
| React component | `PascalCase.tsx`; a file exporting one component carries that export's name, and a file exporting several related components carries their family's name and stays whole; internal components do not count; a page is `<Name>Page.tsx` | `DataTable.tsx`, `PartForms.tsx`, `RoundsPage.tsx` |
| Other TypeScript file | `camelCase.ts` | `apiClient.ts` |
| Hook | `use` + `PascalCase` | `useLoad` |
| Type | `PascalCase` | `RoundDetail` |
| i18n key | `area.camelCase`, the same key in `en.ts` and `ar.ts`, in the module's `i18n/` when one module's files read it | `rounds.closePartial` |
| CSS class | `kebab-case`, one style file per area; the shell's classes start with `shell-` | `page-head`, `shell-sidebar` |
| Test file | Python `test_<area>.py`; TypeScript `<file>.test.ts(x)` beside the file | `test_rounds.py` |
| Test function | the behaviour, in words | `test_closing_a_round_twice_is_refused` |

A name says what the thing does. Two values with different meanings get two names, even when their types match.

Checked by: the review. The editor shows a name that breaks the table: ruff `N` (`ruff.toml`) for Python, and
`@typescript-eslint/naming-convention` (`web/eslint.config.js`) for TypeScript. A file exporting one component carries
that export's name; a family file's name, one name per concept, and whether a name says what the thing does are the
review's alone.

**Why:** a concept carries one name in every layer, so a search for its term finds every place it lives.

## Comments

Python uses docstrings (Google style); TypeScript uses TSDoc (`/** … */`). Both show in the editor on hover.

**Where:** every module, class and function in product code, private helpers included, and every TypeScript type and
interface at module level. A function nested inside another needs none. Test functions need none: the test name
carries it; a test whose reason is not obvious (a mutation it must fail under, a past incident) gets a comment saying
so.

**What:** the first line is one sentence on what the thing does or returns, in the imperative ("Return…", "Open…").
Below it, only what the signature cannot say: why, a constraint, a trap, a past incident. Types live in the signature.

- `Args:` / `@param`: only for a parameter whose meaning its name and type do not carry.
- `Raises:`: every catalog error code written in the function's own body that it raises, by name; `Returns:` names
  the ones it returns for its caller to raise. A code a called function writes is that function's to name, never
  copied: a copied list drifts from what the called function raises.
- A module docstring says what the module owns.
- A module-level constant whose meaning its name does not carry gets a `#` (Python) or `/** */` (TypeScript) comment
  above it.
- The old `// name:` comment format (the one with `inputs:` and `returns:`) stays out of `web/src`, tests included.

```python
def get_round(session: Session, round_id: int) -> Round:
    """Return a round by its id.

    Raises:
        DomainError: ROUND_NOT_FOUND when no round has that id.
    """
```

```python
def _add_event(session: Session, ticket: Ticket, actor: Person, event_type: str, **fields) -> TimelineEvent:
    """Append an event to the ticket's timeline — the only write path into it.

    The timeline is append-only: an event is never updated or deleted, so a correction is a new event.
    """
```

```tsx
/**
 * A table whose columns declare their kind; the kind sets alignment and width.
 *
 * A row that leads to a page does so through the one link the table draws for it.
 */
export function DataTable<R>({ rows, columns, rowKey, link }: DataTableProps<R>) {
```

An inline comment explains why, never restates the line below it.

Checked by: the review. The editor warns of a docstring that is missing or breaks the format: ruff `D1`, `D2`, `D3`,
`D4` (`ruff.toml`) for Python, and `jsdoc/require-jsdoc` (`web/eslint.config.js`) for TypeScript. A private function's
docstring, the error codes a docstring names, the old `// name:` format and what a comment says are the review's
alone.

**Why:** a name and a signature say what a thing takes, never what it is for; its comment says it where the editor
shows it.

## Language

- The copy uses the glossary's terms, and Arabic text uses Western digits (`CONTRIBUTING.md` § Language).
  Checked by: `web/src/i18n/glossaryCopy.test.ts` (the UI), `api/tests/guards/test_glossary_copy.py` (the server,
  `README.ar.md` and `docs/ar/`).
- Every file is in English except the allowed places (`CONTRIBUTING.md` § Language).
  Checked by: `api/tests/guards/test_english_code.py`, which allows the language files by their names.

**Why:** the copy, the code and the glossary name a concept with one word, so a person and the code mean the same
thing by it.
