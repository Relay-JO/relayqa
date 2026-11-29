# How to write a check

> **For:** the agent, when it writes a new check or rewrites one the owner marked "unclear".
> **The owner has the last word:** a check that follows the seven rules and that the owner still does not understand is
> unclear. The rules are a tool, not a certificate.
>
> **Language:** the examples below are in English, but the check itself is written in the owner's language, and every
> element name is quoted exactly as the screen shows it.

## Why this file exists

The owner checks by eye and by hand, not by reading code. A check that needs guessing gets checked wrong, or never.
An "unclear" result means the **text** failed, not the program and not the tester.

## The seven rules

| # | Rule | Vague ✗ | Clear ✓ |
|---|---|---|---|
| 1 | **A known starting point** — the first step starts from a place anyone knows | "Open users" | "From the home page: sidebar -> Users -> Terminal users" |
| 2 | **One action per step** | "Add a user, save it and edit it" | three separate steps |
| 3 | **Literal values** — what is typed is written out | "Type a short password" | "Type `abc` in the "Password" field" |
| 4 | **The element name as it shows on screen** — in quotes | "the delete button" | "the "Deactivate" button at the end of the row" |
| 5 | **The expected result is something you can see** — the message text, where it shows, the state of the screen after | "It should be refused" | "A red message shows under the field: "At least 4 characters", and the dialog stays open" |
| 6 | **What is needed before starting is stated** — which account, which existing data | (nothing) | "Needs: at least one terminal user, and you are logged in as the manager" |
| 7 | **No technical terms** — no API, no database, no HTTP codes, no function names | "Check the status code" | "The message "Name already in use" shows" |

### Rule 6 — where to write it

The tool has no separate "needs" field on a check. So it goes **at the start of the first step**:
"**Needs:** … — then: from the home page -> …". If the same need repeats for every check in a section or branch, its place is
its prerequisites.

## Rewriting an "unclear" check — the steps

1. **Read the owner's question word for word** (`unclear_checks` -> `question`). The new text must answer it.
2. **Open the same screen in the code** and check the element names as they really show, not from memory and not from
   an old spec.
3. **Write the new text** with `rewrite_check`: the new steps and your `answer` to the owner's question. It makes a
   new version, its reason "unclear", and the old one stays; the check's page shows the answer beside it.
4. **Review it against the seven rules, one by one.** A rule that does not hold? Do not send it.
5. **Write the `answer` so it ties the question to the step that answers it:**
   > Your question: "Where do I find the deactivate button?" — the answer is in step 2: "the "Deactivate" button at the
   > end of the row".

   **Cannot point to the one step that answers the question? Then you fixed nothing.** Rewrite it.

## The second time — ask, do not write

`rewritten_before: true` in the queue = the developer wrote the current version, and the owner still does not understand
it. Two failed texts mean the agent did not understand what the owner needs, not that it needs a third try.
=> **Do not rewrite.** Ask the owner one specific question in your report ("Is the problem reaching the
screen, or what you should see after the click?") and write after their answer.

## A full example

**Before** (USR-034, "unclear": "I don't know where to look"):

| Step | Expected |
|---|---|
| Look for a button to deactivate a control-panel account, or to reset its password | Both buttons are there |

**After:**

| Step | Expected |
|---|---|
| **Needs:** at least two control-panel accounts, and you are logged in as the super manager — then: from the home page -> sidebar -> Users -> "Control-panel accounts" | The accounts table shows, with a "Status" column in every row |
| Click the "Deactivate" button in the row of an account that is not yours | The row fades and "Status" changes to "Deactivated" |
| Click the "Reset password" button in the same account's row | A dialog shows a link and how long it stays valid, and it does not close on a click outside it |
