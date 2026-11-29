---
paths:
  - "web/src/**"
---

# UI

How a screen is designed and checked by eye. Each rule states its reason. No test can judge a look, so every rule here
is checked by the review, which looks at the page in a browser.

- **The design system is `docs/design-system.md`:** tokens, layout, components, and its rules for implementation. Read
  it before changing how anything looks.
  **Why:** the design system holds every decision a page is built to, and a page built from memory contradicts one.
- **A new screen or a new layout is proposed in its pull request or an issue, with a screenshot or a prototype, and
  built once a maintainer agrees;** `docs/design-system.md` keeps the decision. Work inside an existing screen's
  structure needs no proposal. When a maintainer's note on the proposal is ambiguous, restate it in one line before
  rebuilding.
  **Why:** a screen is judged by eye, in a browser, before it is built.
- **A proposal that changes a word or an element of a built page draws that page exactly as the tool shows it today,**
  and changes that element alone, marked as the change. The page is never redrawn from memory or as a shorter version.
  **Why:** a later reader takes every difference in the proposal for a decision.
- **A change to how a page looks is seen in a browser in both languages and both directions, in every theme (cream
  among them), at a narrow window and a wide one,** before it is called done.
  **Why:** a page right in one language, direction, theme or width can be broken in another.

Checked by: the review.
