# Sizing: no plan, SDDR or AP

Ask in order; the first "yes" wins.

1. **Is it trivial?** Copy text, a label, a color, a config value, an obvious one-place bug, a
   dependency patch bump with no code change. -> **No plan.** Hand to `docs-execute` direct mode.
2. **Does an active plan (draft/ready/running/blocked) already own this exact scope?** -> **Extend
   it**: edit its `prd.md`/`spec.md` where the plan lives (on its `sddr/<slug>` branch if it is
   already executing), note the change in `status.md`. Completed plans are never reopened.
3. **Is it one coherent change set that one agent can carry from start to finish?** Even if it
   touches many files or takes hours: a full feature, a module refactor, a set of related fixes on
   one screen, an integration with one external service. -> **SDDR**.
4. **Does it pay off to split into parallel units, or does it need architecture decisions across
   modules?** Rebuilds, new platforms, cross-cutting migrations, multi-tenancy, anything with
   several independent fronts. -> **AP**.

## Calibration (real cases)

| Request | Right call | Wrong call seen in practice |
| --- | --- | --- |
| "Change '10x sem juros' wording" | no plan | an SDDR with prd/spec/report |
| "Legal data on certificates: PDF, signature image, in-person flow" | one SDDR | four SDDRs, one per aspect |
| "PHP patch bump" | no plan (validate and note it in the build reference) | an SDDR with 7 files |
| "Filter bar per tab on orders" | one SDDR with a short prd and a focused spec | an 11 KB prd + 28 KB spec re-explaining the system |
| "Everything about the Sienge integration" | one SDDR per concrete deliverable; module knowledge in `references/integrations/` | one SDDR running for months as the module owner |
| "Rebuild the fiscal backend: API, workers, ingestion, export" | AP with ~16 subplans in waves | one giant SDDR |

## AP sanity checks

- Fewer than 3 subplans: probably an SDDR.
- A subplan that needs more than two agents: split it.
- Two subplans in the same wave editing the same files: re-cut them or put them in different waves.
- 60 subplans is fine when the job is that big.
