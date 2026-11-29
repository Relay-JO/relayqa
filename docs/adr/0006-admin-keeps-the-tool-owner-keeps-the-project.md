# The admin keeps the tool, and a project belongs to its owners

One server serves one organisation: several projects, several owners, people who join some projects and not others. A
small team is the same case with one project. Many organisations on one server is not a target.

So the tool works like GitHub. Any account may create a project and becomes its first owner; the owners invite people
to it and grant their roles. The **admin** keeps the tool itself (accounts, maintenance, backups) and stands outside
every project: they see each project's name, owners, member count and size, never its content, and they may create a
project of their own only as any other account does. They never change the owner of a project whose owner's account is
active, and they remove no member whose account is active: that is the project's owner's act.

The admin reaches into a project in two ways, both through an account they suspended:

- **Naming an owner.** For a project with no active owner, they name a new one among its members, or a person from
  outside it by their account's email: a new project lead is often not a member yet. The named person becomes an owner
  on accepting. The admin never names themself.
- **Ending memberships.** When they suspend an account they choose: suspend only, and the memberships stay for a
  reactivation; or suspend and remove the person from all projects, the owner role included. An account already
  suspended can be removed from all projects later. For this choice they see the account's projects and its roles in
  each, never content. This is the only way an owner is removed by another person: an owner's roles are otherwise
  changed by that owner alone. The owners of each project concerned are notified.

We chose this because an admin who created projects and invited people would make one person the gate for every team
in the organisation, and would mix two jobs that a company gives to two people: running the server, and managing a
product. With no admin at all, no one could suspend an account that belongs to several projects.
