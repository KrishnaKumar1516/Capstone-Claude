---
name: Run Agentic SDLC
description: Start or resume the human-gated SDLC pipeline for a supplied user story.
agent: SDLC Orchestrator
---

Start or resume the repository's Agentic SDLC pipeline for this user story:

${input:story:Paste the user story or provide the path/link to its JIRA, Confluence, or document source}

Follow the phase order and approval gates in the SDLC Orchestrator. Ask clarifying questions before drafting requirements. At every phase, stop for an explicit human `approve <phase>` or `reject <phase>: <reason>` decision; never advance on implied approval. For implementation, request approval for each planned task before editing and after completing it. Maintain `sdlc-status.md` as the durable gate record.
