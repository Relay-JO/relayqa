# The MCP tools

This page is generated from the server's own tools by `tools/mcp_reference.py`; do not edit it by hand.
An agent connects as [plugin/README.md](../../plugin/README.md) says, and acts as its owner with the roles its owner
gave it.

## `my_tasks`

**Only reads.**

What do I have? One line, then the checks, tickets and retests waiting for you, in the order of the work.

No arguments.

**When to call it:** First, in every session: it shows what waits for you in every project, in the order of the work.

```json
{
  "name": "my_tasks",
  "arguments": {}
}
```

## `my_projects`

**Only reads.**

The projects you are a member of: each one's slug and the link of its code repo.

Every other tool takes the slug as `project`; the link (`repo_url`) is null when the project names none.

No arguments.

**When to call it:** To learn the slug of each project you are a member of, and the link of its code repo.

```json
{
  "name": "my_projects",
  "arguments": {}
}
```

## `read_ticket`

**Only reads.**

A whole ticket by its code. Read it first.

What its opener wrote, its check and that check's version, its steps, its images' ids, the tickets of its check,
its timeline and the ticket it arose from. Read it again before `mark_ready`: an event newer than your
last read refuses it.

| Argument | Type | Required |
|---|---|---|
| `project` | string | yes |
| `code` | string | yes |

**When to call it:** Before you work on a ticket, and again before you mark it ready.

```json
{
  "name": "read_ticket",
  "arguments": {
    "project": "demo-shop",
    "code": "BUG-001"
  }
}
```

## `read_image`

**Only reads.**

One image of a ticket or a result, by the id `read_ticket` or `read_check` names.

| Argument | Type | Required |
|---|---|---|
| `project` | string | yes |
| `attachment_id` | integer | yes |

**When to call it:** When a ticket or a result names an image and its text alone does not say enough.

```json
{
  "name": "read_image",
  "arguments": {
    "project": "demo-shop",
    "attachment_id": 1
  }
}
```

## `ticket_pool`

**Only reads.**

The tickets that wait for someone to take them, bugs, enhancements and features, by priority.

| Argument | Type | Required |
|---|---|---|
| `project` | string | yes |

**When to call it:** To pick the next ticket to fix, when you have none in progress.

```json
{
  "name": "ticket_pool",
  "arguments": {
    "project": "demo-shop"
  }
}
```

## `read_tree`

**Only reads.**

The project's tree of sections and branches, and the checks and prerequisites of one place: a node's id, or none.

Read it to find where a new check belongs before `write_checks`. The place's prerequisites (`panel`) are its own
and those it inherits: propose a new one only when none of them says it.

| Argument | Type | Required |
|---|---|---|
| `project` | string | yes |
| `place` | integer or null | no |

**When to call it:** To find where a new check belongs; with no `place`, it shows the whole tree.

```json
{
  "name": "read_tree",
  "arguments": {
    "project": "demo-shop",
    "place": 2
  }
}
```

## `read_check`

**Only reads.**

A check by its code: its text and steps, its version, its results and its tickets.

| Argument | Type | Required |
|---|---|---|
| `project` | string | yes |
| `code` | string | yes |

**When to call it:** To read one check whole: its steps, its results and its tickets.

```json
{
  "name": "read_check",
  "arguments": {
    "project": "demo-shop",
    "code": "CHK-001"
  }
}
```

## `unclear_checks`

**Only reads.**

The checks a tester found unclear, each with the tester's question: rewrite each with `rewrite_check`.

| Argument | Type | Required |
|---|---|---|
| `project` | string | yes |

**When to call it:** To find the checks a tester could not follow, before you rewrite them.

```json
{
  "name": "unclear_checks",
  "arguments": {
    "project": "demo-shop"
  }
}
```

## `search`

**Only reads.**

Checks by code or text, and tickets by code or title.

| Argument | Type | Required |
|---|---|---|
| `project` | string | yes |
| `words` | string | yes |

**When to call it:** To find a check or a ticket by its code or by words of its text, before you write a new one.

```json
{
  "name": "search",
  "arguments": {
    "project": "demo-shop",
    "words": "quantity"
  }
}
```

## `write_checks`

**Writes: the client asks its user first.**

Write many checks at once, after your owner read them: all are written, or none.

Each names its place (`node_id`, from `read_tree`), its type, its element and its steps; a refusal names the one
to correct.
If your owner turned your drafts on, each check is answered as a draft (`draft_id`, no code): it waits for your
owner and joins no round.

A check's type is one of: display, required, input, boundary, calculation, behavior, effect, protection, permission, language, exploratory, scenario.

| Argument | Type | Required |
|---|---|---|
| `project` | string | yes |
| `checks` | CheckCreate[] | yes |
| `repeat_key` | string | yes |

**`CheckCreate`**

| Field | Type | Required |
|---|---|---|
| `node_id` | integer | yes |
| `check_kind` | "field" or "scenario" | no |
| `check_type` | string | yes |
| `element` | string | yes |
| `steps` | StepIn[] | yes |
| `related_ticket_code` | string or null | no |
| `languages` | "none" or "all" or "some" | no |
| `product_language_ids` | integer[] | no |

**`StepIn`**

| Field | Type | Required |
|---|---|---|
| `action` | string | yes |
| `expected` | string | yes |

**When to call it:** After your owner read your drafts: to write many checks in one place at once.

```json
{
  "name": "write_checks",
  "arguments": {
    "project": "demo-shop",
    "repeat_key": "write-cart-checks-0001",
    "checks": [
      {
        "node_id": 2,
        "check_type": "input",
        "element": "Coupon field",
        "steps": [
          {
            "action": "Type an expired coupon",
            "expected": "The coupon is refused with a message"
          }
        ]
      }
    ]
  }
}
```

## `rewrite_check`

**Writes: the client asks its user first.**

Rewrite a check a tester found unclear (from `unclear_checks`): its new steps, and your answer.

`answer` answers the tester's question; the check's page shows it beside the new version. Steps and element the
same as the check's are refused: nothing would reach the tester.

| Argument | Type | Required |
|---|---|---|
| `project` | string | yes |
| `code` | string | yes |
| `steps` | StepIn[] | yes |
| `answer` | string | yes |
| `element` | string or null | no |

**`StepIn`**

| Field | Type | Required |
|---|---|---|
| `action` | string | yes |
| `expected` | string | yes |

**When to call it:** For each check from `unclear_checks`: to give it new steps and answer the tester's question.

```json
{
  "name": "rewrite_check",
  "arguments": {
    "project": "demo-shop",
    "code": "CHK-002",
    "steps": [
      {
        "action": "Type 0 in the quantity field",
        "expected": "The quantity is refused with a message"
      }
    ],
    "answer": "The quantity must be 1 or more; 0 is refused."
  }
}
```

## `add_place`

**Writes: the client asks its user first.**

Add a branch under a section or branch (`parent_id`, from `read_tree`), or a top section with no parent.

A top section takes its code prefix (`code_prefix`, 2 to 6 letters). Add one only when no place fits; your owner
read it first.

| Argument | Type | Required |
|---|---|---|
| `project` | string | yes |
| `title` | string | yes |
| `parent_id` | integer or null | no |
| `code_prefix` | string or null | no |
| `description` | string or null | no |

**When to call it:** Only when no branch of the tree fits a new check.

```json
{
  "name": "add_place",
  "arguments": {
    "project": "demo-shop",
    "title": "Coupons",
    "parent_id": 1
  }
}
```

## `add_prerequisite`

**Writes: the client asks its user first.**

Add a prerequisite to a section or branch: what a tester prepares before its checks (where, and why).

| Argument | Type | Required |
|---|---|---|
| `project` | string | yes |
| `place_id` | integer | yes |
| `title` | string | yes |
| `repeat_key` | string | yes |
| `location` | string or null | no |
| `reason` | string or null | no |

**When to call it:** When a place's checks need a preparation that no prerequisite of the place says.

```json
{
  "name": "add_prerequisite",
  "arguments": {
    "project": "demo-shop",
    "place_id": 3,
    "title": "A card that the test shop accepts",
    "repeat_key": "add-card-prerequisite-0001"
  }
}
```

## `rounds`

**Only reads.**

The project's running rounds and its newest 10 closed ones, each with its id, build, environment and progress.

`total` is how many rounds are closed; `offset` reads the next 10 closed ones.

| Argument | Type | Required |
|---|---|---|
| `project` | string | yes |
| `offset` | integer | no |

**When to call it:** To see the running rounds and the newest closed ones, with their progress.

```json
{
  "name": "rounds",
  "arguments": {
    "project": "demo-shop"
  }
}
```

## `project_settings`

**Only reads.**

The project's environments and product languages, with their ids: what a new round names.

| Argument | Type | Required |
|---|---|---|
| `project` | string | yes |

**When to call it:** Before `start_round`: to read the environments and product languages a round names, with their ids.

```json
{
  "name": "project_settings",
  "arguments": {
    "project": "demo-shop"
  }
}
```

## `enter_round`

**Only reads.**

Work in this round: `read_check` then shows its prerequisites' ticks and results in it.

| Argument | Type | Required |
|---|---|---|
| `project` | string | yes |
| `round_id` | integer | yes |

**When to call it:** Before you read checks of a round: afterwards `read_check` shows the round's ticks and results.

```json
{
  "name": "enter_round",
  "arguments": {
    "project": "demo-shop",
    "round_id": 1
  }
}
```

## `start_round`

**Writes: the client asks its user first.**

Start a round: one per environment named (from `project_settings`), on the scope given.

It starts in its pool: any tester records on a check no one took; `take_part` puts a part in your owner's queue.

| Argument | Type | Required |
|---|---|---|
| `project` | string | yes |
| `round` | RoundCreate | yes |
| `repeat_key` | string | yes |

**`RoundCreate`**

| Field | Type | Required |
|---|---|---|
| `name` | string or null | no |
| `build` | string or null | no |
| `note` | string or null | no |
| `release_id` | integer or null | no |
| `environment_ids` | integer[] | no |
| `scope` | RoundScopeIn | no |

**`RoundScopeIn`**

| Field | Type | Required |
|---|---|---|
| `kind` | "tree" or "nodes" or "list" | no |
| `node_ids` | integer[] | no |
| `check_codes` | string[] | no |

**When to call it:** When your owner asks for a round: it starts one round per environment named.

```json
{
  "name": "start_round",
  "arguments": {
    "project": "demo-shop",
    "repeat_key": "start-round-chrome-0001",
    "round": {
      "name": "Checkout",
      "build": "1.0.3",
      "environment_ids": [
        1
      ],
      "scope": {
        "kind": "tree"
      }
    }
  }
}
```

## `take_part`

**Writes: the client asks its user first.**

Take a part of a running round for your owner's queue: a section, a branch, a check, or the whole round.

You take a part no one holds, or one an away person holds.

| Argument | Type | Required |
|---|---|---|
| `project` | string | yes |
| `round_id` | integer | yes |
| `part` | PartIn | yes |

**`PartIn`**

| Field | Type | Required |
|---|---|---|
| `node_id` | integer or null | no |
| `check_code` | string or null | no |
| `check_codes` | string[] | no |

**When to call it:** Before you record results: to take a part of a running round into your owner's queue.

```json
{
  "name": "take_part",
  "arguments": {
    "project": "demo-shop",
    "round_id": 1,
    "part": {
      "node_id": 2
    }
  }
}
```

## `tick_prerequisite`

**Writes: the client asks its user first.**

Tick a prerequisite you prepared in this round (its id from `read_check`), or untick it.

| Argument | Type | Required |
|---|---|---|
| `project` | string | yes |
| `round_id` | integer | yes |
| `prerequisite_id` | integer | yes |
| `ticked` | boolean | no |

**When to call it:** After you prepared what a prerequisite says, in the round you work in.

```json
{
  "name": "tick_prerequisite",
  "arguments": {
    "project": "demo-shop",
    "round_id": 1,
    "prerequisite_id": 1
  }
}
```

## `record_result`

**Writes: the client asks its user first.**

Record a check's result in a running round.

A check of the pool, or an away person's, is taken first with `take_part`; a result is recorded on a check in
your owner's queue.

A fail, or a step with a note, opens its ticket by the round's rule: name its severity, and for a note the
ticket's kind. A bad step whose cause is an earlier bad step's in this save joins that step's ticket with
`with_step`, and names no severity or kind. With "blocked", name the open ticket that stops it.

A severity goes with "fail" or "note" alone; a note's is "major" or "minor".

| Argument | Type | Required |
|---|---|---|
| `project` | string | yes |
| `round_id` | integer | yes |
| `code` | string | yes |
| `result` | RecordedResult | yes |
| `repeat_key` | string | yes |

**`RecordedResult`**

| Field | Type | Required |
|---|---|---|
| `result` | string | yes |
| `severity` | string or null | no |
| `ticket_kind` | "bug" or "enhancement" or null | no |
| `note` | string or null | no |
| `steps` | StepResultIn[] | no |
| `blocked_by` | string or null | no |
| `product_language_id` | integer or null | no |

**`StepResultIn`**

| Field | Type | Required |
|---|---|---|
| `step_no` | integer | yes |
| `result` | string | yes |
| `note` | string or null | no |
| `ticket_kind` | "bug" or "enhancement" or null | no |
| `severity` | string or null | no |
| `with_step` | integer or null | no |

**When to call it:** After you walked a check of a running round that your owner holds.

```json
{
  "name": "record_result",
  "arguments": {
    "project": "demo-shop",
    "round_id": 1,
    "code": "CHK-001",
    "repeat_key": "record-chk-001-0001",
    "result": {
      "result": "pass"
    }
  }
}
```

## `open_ticket`

**Writes: the client asks its user first.**

Open a ticket directly; it waits in your owner's pool.

Name its kind (bug, enhancement, feature), title, severity, and a bug's steps to reproduce. Its section
(`node_id`) is optional: name one, or the check it comes from (`check_code`), or neither for a ticket that belongs
to no section.

| Argument | Type | Required |
|---|---|---|
| `project` | string | yes |
| `ticket` | TicketCreate | yes |
| `repeat_key` | string | yes |

**`TicketCreate`**

| Field | Type | Required |
|---|---|---|
| `kind` | "bug" or "enhancement" or "feature" | yes |
| `title` | string | yes |
| `body` | string or null | no |
| `steps_to_reproduce` | string or null | no |
| `found_in_release_id` | integer or null | no |
| `attachment_ids` | integer[] | no |
| `severity` | string or null | no |
| `node_id` | integer or null | no |
| `check_code` | string or null | no |
| `parent_code` | string or null | no |

**When to call it:** When you find a problem or a wish that no check of a round shows.

```json
{
  "name": "open_ticket",
  "arguments": {
    "project": "demo-shop",
    "repeat_key": "open-cart-bug-0001",
    "ticket": {
      "kind": "bug",
      "title": "The cart accepts a quantity of 100",
      "severity": "major",
      "steps_to_reproduce": "Type 100 in the quantity field and press Add.",
      "check_code": "CHK-003"
    }
  }
}
```

## `set_severity`

**Writes: the client asks its user first.**

Correct a ticket's severity: blocker, major or minor. The priority is the project owner's; never set it.

| Argument | Type | Required |
|---|---|---|
| `project` | string | yes |
| `code` | string | yes |
| `severity` | string | yes |

**When to call it:** When a ticket's severity is wrong; never its priority, which the project owner sets.

```json
{
  "name": "set_severity",
  "arguments": {
    "project": "demo-shop",
    "code": "BUG-001",
    "severity": "minor"
  }
}
```

## `take_ticket`

**Writes: the client asks its user first.**

Take a ticket from its pool (from `ticket_pool`) into your owner's queue, to fix it.

| Argument | Type | Required |
|---|---|---|
| `project` | string | yes |
| `code` | string | yes |

**When to call it:** To take a ticket of the pool into your owner's queue, to fix it.

```json
{
  "name": "take_ticket",
  "arguments": {
    "project": "demo-shop",
    "code": "BUG-001"
  }
}
```

## `start_ticket`

**Writes: the client asks its user first.**

Start the work on a ticket you hold: its status moves to in progress. Start before you change any code.

A ticket in progress that your owner holds and started by hand: start it too, to take its work over; until you
do, you cannot mark it ready.

`text`: what you understood, what you found (reproduced? the cause, by file), your plan, and how you will verify
it. Your owner reads it and corrects you by a comment.

| Argument | Type | Required |
|---|---|---|
| `project` | string | yes |
| `code` | string | yes |
| `text` | string | yes |

**When to call it:** Before you change any code for a ticket you hold: it says what you understood and your plan.

```json
{
  "name": "start_ticket",
  "arguments": {
    "project": "demo-shop",
    "code": "BUG-001",
    "text": "Reproduced: the total sums the first item only, in `cart_total`. Plan: sum every line. Verify: a test with two items."
  }
}
```

## `mark_ready`

**Writes: the client asks its user first.**

Mark a ticket ready for its retest, with the commit that fixes it (its hash). The tester retests it.

`note`: what changed (the feature and its effect), the tests, what to retest, what was not done.

| Argument | Type | Required |
|---|---|---|
| `project` | string | yes |
| `code` | string | yes |
| `commit` | string | yes |
| `note` | string | yes |

**When to call it:** After the fix is committed and read again: it hands the ticket to the tester.

```json
{
  "name": "mark_ready",
  "arguments": {
    "project": "demo-shop",
    "code": "BUG-001",
    "commit": "3f2a9c1",
    "note": "The cart total sums every item. Test: two items. Retest: the cart with two items. Not done: coupons."
  }
}
```

## `ask_for_information`

**Writes: the client asks its user first.**

Ask the ticket's opener one question you cannot answer from the code: the ball moves to them.

| Argument | Type | Required |
|---|---|---|
| `project` | string | yes |
| `code` | string | yes |
| `question` | string | yes |
| `repeat_key` | string | yes |

**When to call it:** When the code cannot answer a question that the ticket's opener can.

```json
{
  "name": "ask_for_information",
  "arguments": {
    "project": "demo-shop",
    "code": "BUG-001",
    "question": "Does the total include the shipping fee?",
    "repeat_key": "ask-shipping-fee-0001"
  }
}
```

## `comment`

**Writes: the client asks its user first.**

Add a comment to a ticket's timeline. If you cannot finish a ticket, say why here; your owner gives it back.

| Argument | Type | Required |
|---|---|---|
| `project` | string | yes |
| `code` | string | yes |
| `text` | string | yes |
| `repeat_key` | string | yes |

**When to call it:** To tell the ticket's readers something, or why you cannot finish it.

```json
{
  "name": "comment",
  "arguments": {
    "project": "demo-shop",
    "code": "BUG-001",
    "text": "The fix needs the payment service's test account; I stop here.",
    "repeat_key": "comment-test-account-0001"
  }
}
```

## `retest_verdict`

**Writes: the client asks its user first.**

Give the retest verdict on a ticket awaiting it, on the build you checked.

Fixed (or done) closes it; not fixed (or not done) reopens it to its developer, and then `note` is required:
what you saw.

| Argument | Type | Required |
|---|---|---|
| `project` | string | yes |
| `code` | string | yes |
| `fixed` | boolean | yes |
| `build` | string | yes |
| `note` | string or null | no |

**When to call it:** After you retested a ticket that awaits its retest, on the build you checked.

```json
{
  "name": "retest_verdict",
  "arguments": {
    "project": "demo-shop",
    "code": "BUG-001",
    "fixed": true,
    "build": "1.0.4"
  }
}
```

## `pause_ticket`

**Writes: the client asks its user first.**

Pause a ticket in progress you hold: why, and where you reached.

It stays yours and in progress; its pool's owner is told. Pause when you wait on an answer or stop for another
task.

| Argument | Type | Required |
|---|---|---|
| `project` | string | yes |
| `code` | string | yes |
| `reason` | string | yes |
| `reached` | string | yes |

**When to call it:** When you wait on an answer or stop for another task, with a ticket in progress.

```json
{
  "name": "pause_ticket",
  "arguments": {
    "project": "demo-shop",
    "code": "BUG-001",
    "reason": "Waiting for the answer about the shipping fee.",
    "reached": "The cause is found in `cart_total`; the fix is not written."
  }
}
```

## `resume_ticket`

**Writes: the client asks its user first.**

Resume a ticket you paused.

| Argument | Type | Required |
|---|---|---|
| `project` | string | yes |
| `code` | string | yes |

**When to call it:** When the answer came or the other task ended, for a ticket you paused.

```json
{
  "name": "resume_ticket",
  "arguments": {
    "project": "demo-shop",
    "code": "BUG-001"
  }
}
```
