# One server the team hosts itself, with PostgreSQL only and one database

The tool is one server the team hosts itself (self-hosted), run as a Docker image on a machine at the company or on a VPS, and everyone connects to it: humans through the UI, agents through MCP. A developer working alone runs the same server on their own machine with the same `docker compose`, so there is only one code path.

The database is **PostgreSQL only, everywhere**, tests included. And there is **one database for all projects**; isolation between them is a condition on every query, with a test that guarantees it.

We chose this because the focus is a team of developers writing at the same moment, and because the "My tasks" page, people and memberships span all projects.

## Options discussed

- **A cloud service we host (SaaS):** needs infrastructure, billing and security at another level, and goes against the tool being open source for each team to run itself.
- **A local copy per developer, with the copies syncing:** complicated, and it brings back the problem of state in two places.
- **PostgreSQL for the team and SQLite locally and for tests:** lighter local running, but every feature is written and tested twice, and some things really differ between the two databases. An example is the triggers that keep the timeline from being edited. A bug that shows up in one and not the other is the worst kind of bug.
- **One SQLite file per project:** strong isolation with no query condition, but it does not allow people, memberships and a "My tasks" queue shared across projects.
