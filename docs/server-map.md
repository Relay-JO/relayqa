# The server map

This page is for contributors: which module of `api/app` owns what, and how its tables join;
`tools/server_map.py` writes it from the code, so do not edit it by hand: run
`cd api && .venv/Scripts/python ../tools/server_map.py > ../docs/server-map.md`.

## The modules

| Module | Layer (1 is the lowest) | What it owns | Tables |
|---|---|---|---|
| `infrastructure` | 1 | Infrastructure, the lowest layer (ADR 0008): the mechanisms every module uses, with no business decision. | `attachments`, `change_reasons`, `check_types`, `close_reasons`, `notifications`, `priorities`, `project_counters`, `repeat_keys`, `result_values`, `security_events`, `severities`, `ticket_kinds`, `ticket_statuses` |
| `identity` | 2 | Identity, the first module above infrastructure (ADR 0008): who a person is and how they sign in. | `accounts`, `agent_tokens`, `email_confirmations`, `mail_servers`, `messages`, `people`, `reset_links`, `reset_requests`, `sessions`, `settings`, `setup_codes`, `sign_in_locks`, `sign_up_links` |
| `projects` | 3 | Projects: who is in a project and as what, the project's world, its environments and languages, who is away. | `environments`, `invitations`, `membership_roles`, `memberships`, `owner_grants`, `product_languages`, `projects` |
| `releases` | 4 | Releases: what a set of rounds checks the product for, and the owner's verdict that it is ready. | `readiness_verdicts`, `releases` |
| `checks` | 5 | The checks module owns the tree, prerequisites and drafts that wait to become checks. | `check_event_languages`, `check_events`, `check_languages`, `check_versions`, `checks`, `draft_batches`, `draft_checks`, `nodes`, `prerequisites`, `steps` |
| `rounds` | 6 | Rounds, their results and the parts people hold in them. | `check_states`, `result_attachments`, `results`, `round_languages`, `round_parts`, `round_prerequisites`, `round_progress`, `round_scope_checks`, `round_scope_nodes`, `round_views`, `rounds`, `step_results` |
| `tickets` | 7 | Tickets: their lifecycle, their pool and ball, their bell lines, their timeline and their stall and stability reads. | `check_patterns`, `event_attachments`, `ticket_followers`, `tickets`, `timeline_events` |
| `views` | 8 | The read side's pages and reads: what a person or an agent opens. | none |
| `admin` | 9 | The admin panel: its pages on accounts, projects, sign-up links, mail and logs, and the abandoned attachments' sweep. | none |
| `reports` | 9 | The reports: the six reports of a project and their files. | none |
| `transfer` | 9 | The archive: a project's export, its import and the reconciliation of the stored state. | none |
| `workflows` | 10 | The workflows: each command that needs several modules, coordinating the owners' operations in the act's order. | none |

## infrastructure

Infrastructure, the lowest layer (ADR 0008): the mechanisms every module uses, with no business decision.

```mermaid
erDiagram
    direction LR
    attachments {
        int id PK
        int created_by FK
        int project_id FK
    }
    change_reasons {
        str code PK
    }
    check_types {
        str code PK
    }
    close_reasons {
        str code PK
    }
    notifications {
        int id PK
        int person_id FK
        int project_id FK
        int done_by FK
    }
    priorities {
        str code PK
    }
    project_counters {
        int project_id PK, FK
        str scope PK
    }
    repeat_keys {
        int person_id PK, FK
        str key PK
    }
    result_values {
        str code PK
    }
    security_events {
        int id PK
        int done_by FK
        int subject_id FK
        int project_id FK
    }
    severities {
        str code PK
    }
    ticket_kinds {
        str code PK
    }
    ticket_statuses {
        str code PK
    }
```

| Table named, with no line above | The keys that name it |
|---|---|
| `people` (identity) | `attachments.created_by`, `notifications.done_by`, `notifications.person_id`, `repeat_keys.person_id`, `security_events.done_by`, `security_events.subject_id` |
| `projects` (projects) | `attachments.project_id`, `notifications.project_id`, `project_counters.project_id`, `security_events.project_id` |

## identity

Identity, the first module above infrastructure (ADR 0008): who a person is and how they sign in.

```mermaid
erDiagram
    direction LR
    accounts {
        int id PK
        int person_id FK
        int last_project_id FK
    }
    agent_tokens {
        int id PK
        int agent_id FK
    }
    email_confirmations {
        int id PK
        int account_id FK
    }
    mail_servers {
        int id PK
    }
    messages {
        int id PK
        int person_id FK
    }
    people {
        int id PK
        int owner_id FK
    }
    reset_links {
        int id PK
        int account_id FK
        int created_by FK
    }
    reset_requests {
        int id PK
        int account_id FK
    }
    sessions {
        str id PK
        int account_id FK
    }
    settings {
        str key PK
    }
    setup_codes {
        int id PK
    }
    sign_in_locks {
        int account_id PK, FK
    }
    sign_up_links {
        int id PK
        int created_by FK
        int used_by FK
    }
    people ||--o| accounts : "person_id"
    people ||--o{ agent_tokens : "agent_id"
    accounts ||--o{ email_confirmations : "account_id"
    people |o--o{ messages : "person_id"
    accounts ||--o{ reset_links : "account_id"
    people |o--o{ reset_links : "created_by"
    accounts ||--o{ reset_requests : "account_id"
    accounts ||--o{ sessions : "account_id"
    accounts ||--o| sign_in_locks : "account_id"
    people ||--o{ sign_up_links : "created_by"
    people |o--o{ sign_up_links : "used_by"
```

| Table named, with no line above | The keys that name it |
|---|---|
| `people` (identity) | `people.owner_id` |
| `projects` (projects) | `accounts.last_project_id` |

## projects

Projects: who is in a project and as what, the project's world, its environments and languages, who is away.

```mermaid
erDiagram
    direction LR
    environments {
        int id PK
        int created_by FK
        int project_id FK
    }
    invitations {
        int id PK
        int invited_id FK
        int created_by FK
        int used_by FK
        int project_id FK
    }
    membership_roles {
        int id PK
        int membership_id FK
        int project_id FK
    }
    memberships {
        int id PK
        int person_id FK
        int away_set_by FK
        int project_id FK
    }
    owner_grants {
        int id PK
        int person_id FK
        int granted_by FK
        int project_id FK
    }
    product_languages {
        int id PK
        int created_by FK
        int project_id FK
    }
    projects {
        int id PK
    }
    projects ||--o{ environments : "project_id"
    projects ||--o{ invitations : "project_id"
    projects ||--o{ membership_roles : "project_id"
    memberships ||--o{ membership_roles : "membership_id"
    projects ||--o{ memberships : "project_id"
    projects ||--o{ owner_grants : "project_id"
    projects ||--o{ product_languages : "project_id"
```

| Table named, with no line above | The keys that name it |
|---|---|
| `people` (identity) | `environments.created_by`, `invitations.created_by`, `invitations.invited_id`, `invitations.used_by`, `memberships.away_set_by`, `memberships.person_id`, `owner_grants.granted_by`, `owner_grants.person_id`, `product_languages.created_by` |

## releases

Releases: what a set of rounds checks the product for, and the owner's verdict that it is ready.

```mermaid
erDiagram
    direction LR
    readiness_verdicts {
        int id PK
        int release_id FK
        int given_by FK
        int project_id FK
    }
    releases {
        int id PK
        int released_by FK
        int created_by FK
        int project_id FK
    }
    releases ||--o{ readiness_verdicts : "release_id"
```

| Table named, with no line above | The keys that name it |
|---|---|
| `people` (identity) | `readiness_verdicts.given_by`, `releases.created_by`, `releases.released_by` |
| `projects` (projects) | every table here, by `project_id` |

## checks

The checks module owns the tree, prerequisites and drafts that wait to become checks.

```mermaid
erDiagram
    direction LR
    check_event_languages {
        int id PK
        int check_event_id FK
        int product_language_id FK
        int project_id FK
    }
    check_events {
        int id PK
        int check_id FK
        int done_by FK
        int project_id FK
    }
    check_languages {
        int id PK
        int check_id FK
        int product_language_id FK
        int project_id FK
    }
    check_versions {
        int id PK
        int check_id FK
        str check_type FK
        str change_reason FK
        int created_by FK
        int project_id FK
    }
    checks {
        int id PK
        int node_id FK
        int related_ticket_id FK
        int created_by FK
        int project_id FK
    }
    draft_batches {
        int id PK
        int agent_id FK
        int node_id FK
        int project_id FK
    }
    draft_checks {
        int id PK
        int batch_id FK
        str check_type FK
        int related_ticket_id FK
        int project_id FK
    }
    nodes {
        int id PK
        int parent_id FK
        int created_by FK
        int updated_by FK
        int project_id FK
    }
    prerequisites {
        int id PK
        int node_id FK
        int created_by FK
        int project_id FK
    }
    steps {
        int id PK
        int check_version_id FK
        int project_id FK
    }
    check_events ||--o{ check_event_languages : "check_event_id"
    checks ||--o{ check_events : "check_id"
    checks ||--o{ check_languages : "check_id"
    checks ||--o{ check_versions : "check_id"
    nodes ||--o{ checks : "node_id"
    nodes ||--o{ draft_batches : "node_id"
    draft_batches ||--o{ draft_checks : "batch_id"
    nodes |o--o{ prerequisites : "node_id"
    check_versions ||--o{ steps : "check_version_id"
```

| Table named, with no line above | The keys that name it |
|---|---|
| `change_reasons` (infrastructure) | `check_versions.change_reason` |
| `check_types` (infrastructure) | `check_versions.check_type`, `draft_checks.check_type` |
| `nodes` (checks) | `nodes.parent_id` |
| `people` (identity) | `check_events.done_by`, `check_versions.created_by`, `checks.created_by`, `draft_batches.agent_id`, `nodes.created_by`, `nodes.updated_by`, `prerequisites.created_by` |
| `product_languages` (projects) | `check_event_languages.product_language_id`, `check_languages.product_language_id` |
| `projects` (projects) | every table here, by `project_id` |
| `tickets` (tickets) | `checks.related_ticket_id`, `draft_checks.related_ticket_id` |

## rounds

Rounds, their results and the parts people hold in them.

```mermaid
erDiagram
    direction LR
    check_states {
        int round_id PK, FK
        int check_id PK, FK
        int result_id FK
        int project_id FK
    }
    result_attachments {
        int id PK
        int result_id FK
        int attachment_id FK
        int project_id FK
    }
    results {
        int id PK
        int round_id FK
        int check_id FK
        str result FK
        str severity FK
        int tester_id FK
        int blocked_by_ticket_id FK
        int product_language_id FK
        int project_id FK
    }
    round_languages {
        int id PK
        int round_id FK
        int product_language_id FK
        int project_id FK
    }
    round_parts {
        int id PK
        int round_id FK
        int node_id FK
        int check_id FK
        int holder_id FK
        int done_by FK
        int ends_part_id FK
        int kept_part_id FK
        int project_id FK
    }
    round_prerequisites {
        int id PK
        int round_id FK
        int prerequisite_id FK
        int ticked_by FK
        int project_id FK
    }
    round_progress {
        int id PK
        int round_id FK
        int node_id FK
        int holder_id FK
        int project_id FK
    }
    round_scope_checks {
        int id PK
        int round_id FK
        int check_id FK
        int project_id FK
    }
    round_scope_nodes {
        int id PK
        int round_id FK
        int node_id FK
        int project_id FK
    }
    round_views {
        int id PK
        int person_id FK
        int round_id FK
        int project_id FK
    }
    rounds {
        int id PK
        int release_id FK
        int environment_id FK
        int started_by FK
        int project_id FK
    }
    step_results {
        int id PK
        int result_id FK
        str result FK
        int project_id FK
    }
    results |o--o| check_states : "result_id"
    rounds ||--o{ check_states : "round_id"
    results ||--o{ result_attachments : "result_id"
    rounds ||--o{ results : "round_id"
    rounds ||--o{ round_languages : "round_id"
    rounds ||--o{ round_parts : "round_id"
    rounds ||--o{ round_prerequisites : "round_id"
    rounds ||--o{ round_progress : "round_id"
    rounds ||--o{ round_scope_checks : "round_id"
    rounds ||--o{ round_scope_nodes : "round_id"
    rounds ||--o{ round_views : "round_id"
    results ||--o{ step_results : "result_id"
```

| Table named, with no line above | The keys that name it |
|---|---|
| `attachments` (infrastructure) | `result_attachments.attachment_id` |
| `checks` (checks) | `check_states.check_id`, `results.check_id`, `round_parts.check_id`, `round_scope_checks.check_id` |
| `environments` (projects) | `rounds.environment_id` |
| `nodes` (checks) | `round_parts.node_id`, `round_progress.node_id`, `round_scope_nodes.node_id` |
| `people` (identity) | `results.tester_id`, `round_parts.done_by`, `round_parts.holder_id`, `round_prerequisites.ticked_by`, `round_progress.holder_id`, `round_views.person_id`, `rounds.started_by` |
| `prerequisites` (checks) | `round_prerequisites.prerequisite_id` |
| `product_languages` (projects) | `results.product_language_id`, `round_languages.product_language_id` |
| `projects` (projects) | every table here, by `project_id` |
| `releases` (releases) | `rounds.release_id` |
| `result_values` (infrastructure) | `results.result`, `step_results.result` |
| `round_parts` (rounds) | `round_parts.ends_part_id`, `round_parts.kept_part_id` |
| `severities` (infrastructure) | `results.severity` |
| `tickets` (tickets) | `results.blocked_by_ticket_id` |

## tickets

Tickets: their lifecycle, their pool and ball, their bell lines, their timeline and their stall and stability reads.

```mermaid
erDiagram
    direction LR
    check_patterns {
        int id PK
        int check_id FK
        int environment_id FK
        int release_id FK
        int project_id FK
    }
    event_attachments {
        int id PK
        int event_id FK
        int attachment_id FK
        int project_id FK
    }
    ticket_followers {
        int ticket_id PK, FK
        int person_id PK, FK
        int project_id FK
    }
    tickets {
        int id PK
        str kind FK
        str priority FK
        int node_id FK
        int check_id FK
        int opened_by_result_id FK
        int found_round_id FK
        int product_language_id FK
        int parent_ticket_id FK
        str status FK
        int assignee_id FK
        int answer_assignee_id FK
        int return_release_id FK
        int found_in_release_id FK
        int paused_by FK
        str severity FK
        int ready_by_id FK
        str close_reason FK
        int duplicate_of_id FK
        int created_by FK
        int project_id FK
    }
    timeline_events {
        int id PK
        int ticket_id FK
        int done_by FK
        str from_status FK
        str to_status FK
        int round_id FK
        int project_id FK
    }
    timeline_events ||--o{ event_attachments : "event_id"
    tickets ||--o{ ticket_followers : "ticket_id"
    tickets ||--o{ timeline_events : "ticket_id"
```

| Table named, with no line above | The keys that name it |
|---|---|
| `attachments` (infrastructure) | `event_attachments.attachment_id` |
| `checks` (checks) | `check_patterns.check_id`, `tickets.check_id` |
| `close_reasons` (infrastructure) | `tickets.close_reason` |
| `environments` (projects) | `check_patterns.environment_id` |
| `nodes` (checks) | `tickets.node_id` |
| `people` (identity) | `ticket_followers.person_id`, `tickets.answer_assignee_id`, `tickets.assignee_id`, `tickets.created_by`, `tickets.paused_by`, `tickets.ready_by_id`, `timeline_events.done_by` |
| `priorities` (infrastructure) | `tickets.priority` |
| `product_languages` (projects) | `tickets.product_language_id` |
| `projects` (projects) | every table here, by `project_id` |
| `releases` (releases) | `check_patterns.release_id`, `tickets.found_in_release_id`, `tickets.return_release_id` |
| `results` (rounds) | `tickets.opened_by_result_id`, `tickets.(opened_by_result_id, found_round_id)` |
| `rounds` (rounds) | `tickets.found_round_id`, `timeline_events.round_id` |
| `severities` (infrastructure) | `tickets.severity` |
| `ticket_kinds` (infrastructure) | `tickets.kind` |
| `ticket_statuses` (infrastructure) | `tickets.status`, `timeline_events.from_status`, `timeline_events.to_status` |
| `tickets` (tickets) | `tickets.duplicate_of_id`, `tickets.parent_ticket_id` |
