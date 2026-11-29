---
layout: home

hero:
  text: Manual testing, with an agent on the team
  tagline: A self-hosted tool for the checks a person makes by eye, the rounds they run, and the tickets they open.
  image:
    light: /screenshots/my-projects-light.png
    dark: /screenshots/my-projects-dark.png
    alt: My projects, with three projects
  actions:
    - theme: brand
      text: Your first result
      link: /guide/quickstart
    - theme: alt
      text: Learn the model
      link: /guide/how-the-tool-works
    - theme: alt
      text: Run it for a team
      link: /guide/install

features:
  - title: A library of checks
    details: Each check is one thing a person verifies by eye, in a tree of sections and branches. An agent can write them from the code.
  - title: Rounds
    details: A round walks the checks on one build and one environment. Testers take parts of it and record each result.
  - title: Tickets
    details: A failed check opens a ticket. A developer, or an agent, fixes it and marks it ready with its commit; a tester gives the retest verdict.
---

## Install

With Docker running, one line installs the latest tool version.

<!--@include: ./parts/install-lines.md-->

The browser opens the tool, and the terminal prints the setup code for the first account.
[Install and the first project](./guide/install) tells the rest.
