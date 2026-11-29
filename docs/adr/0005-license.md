# AGPL-3.0 for the server, MIT for the plugin and the skills

The server and the UI are published under **AGPL-3.0**: whoever modifies the tool and offers it as a service to others publishes their modifications under the same license. The Claude Code plugin and its skills are published under **MIT**.

The server and the UI carry one added term, under section 7(b) of the AGPL-3.0: a modified version, whether conveyed or offered over a network, keeps the notice "Built with RelayQA", linked to the upstream repo, in its UI. The term is written in [NOTICE](../../NOTICE), its one source.

We chose this because the server is the product, so we protect it from a company taking it and selling it as a closed cloud service. The plugin is what the agent connects with, so we put no obstacle in front of it. And using the tool inside any company, modified or not, imposes nothing on that company.

The added term exists because anyone may use, change, host or sell the tool, on one condition: the copy names RelayQA. Only section 7(b) with section 13 of the AGPL-3.0 makes that hold for a copy offered as a hosted service, since a hosted copy distributes nothing.

## Options discussed

- **MIT or Apache-2.0 for everything:** encourages companies more, but allows a closed cloud version that gives nothing back.
- **Apache-2.0 with its `NOTICE`:** the most widely used, but the notice reaches a distributed copy alone, so a hosted copy may hide the name.
- **FSL (Functional Source License):** forbids a competing service, but it is not open source, and we want the tool to spread.

## Consequences

- Changing the license after accepting contributions from outside the team needs the approval of every contributor. So it is settled before the first outside contribution, not after.
