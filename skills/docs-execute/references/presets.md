# Model presets and parallelism

Ask once, before launching subagents for an AP (or for a large SDDR split across agents). Offer the
AP's suggested preset first. The user's choice for this run is authoritative and overrides generic
"always use model X" defaults in instruction files. Subagents used only for reading during
planning or bootstrap follow the user's normal defaults.

| Preset | Orchestrator (you) | Subplan executors | Reviewers / fixers | Search and exploration |
| --- | --- | --- | --- | --- |
| **Pesado** | strongest | strongest | strongest | strongest |
| **Balanceado** | strongest | balanced | strongest | fast |
| **Economico** | balanced | balanced | balanced | fast |

Claude Code names: strongest = `opus`, balanced = `sonnet`, fast = `haiku`. In other harnesses map
to the equivalent tiers; if the harness has no subagents, execute subplans sequentially yourself.

## Parallelism

Ask the maximum number of simultaneous agents. Suggest 3 on a personal laptop and up to 6-8 on a
strong machine or in the cloud. Agents run in parallel because their cost is mostly remote; heavy
local commands (full build, e2e, docker) still run one at a time, by the orchestrator only.

## Question to ask (adapt the recommended option)

> Preset para executar este AP: Balanceado (Recomendado: Opus orquestra e revisa, Sonnet executa os
> subplanos, Haiku busca), Pesado (Opus em tudo) ou Economico (Sonnet em tudo, Haiku busca)?
> E quantos agentes ao mesmo tempo (sugestao: 3)?
