# A ticket is one thing: what its opener sends is what the developer answers on

What a tester or a person opens and sends to the developers, and what the developer answers on, is **one entity**: the
**ticket**, of three kinds (bug, enhancement, feature). It is born from a check, its details taken from the check and
from what produced it (the result, the step, the round, so its build and environment, and the product language), or
written directly by a person with no check behind it. The developer's answer is the commit: "ready" carries it, and
anything else they want to say is a comment on the ticket. There is no second entity that plans the work. An agent
that likes to write its plan before it works writes it as a comment on the same ticket.

The ticket lives in the tool alone, with no file in the repo. The link to the code is its number in the commit; if
someone needs a copy in the repo, it is a manual export, not a sync.

We chose this because it is how every real team works: a tester finds a bug and explains it; the report reaches the
developer as a message with the check, the environment, the language and the explanation, and that message is the
ticket; the developer fixes it and answers that it is fixed, with the commit as proof; the tester retests, and the cycle
goes on until the check is sound. A bug, an enhancement or a feature with no check behind it goes through the same
cycle, outside any round. A plan written before the work is no part of that cycle: no human works that way.

## Consequences

- **One name:** the entity is named Ticket in every layer, with its Arabic name in the glossary. "Item" and "issue" are not used, nor the Arabic word for item.
- **Each ticket is judged on its own.** Two tickets with one cause each go through their own cycle, and the developer
  marks each "ready" with the same commit. No link between tickets exists beyond "arose from" and "duplicate of".
- **A ticket per cause:** every step of a scenario that failed or got a note opens a ticket, judged by its own step, unless
  the tester joins it to the ticket of an earlier bad step of the same save with the same cause (a **joined step**); that
  ticket is judged by both in one verdict. The tickets of one check, found in rounds of the same environment and the
  same release, show together.
- **"Ready" requires the commit;** the developer's whole answer is the commit and the comments.

## Options discussed

- **The ticket as a work plan the developer writes, gathering the items that share a root cause:** two entities to
  keep in step, and a plan no human writes before they work. The one job it did that the industry's cycle does not,
  moving tickets with one cause together, is done by the shared commit.
- **"Issue" for the one entity:** with one entity, "ticket" says what it is.
- **The ticket as a file in the repo, a view of the entity or its source:** it keeps the ticket in git, but it brings
  back the sync between two copies, and it cannot work when the server is on another machine than the developer's repo.
