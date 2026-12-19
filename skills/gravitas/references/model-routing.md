# Gravitas -- Model Routing Reference

> WARNING: This document describes a conceptual routing policy.
> The specific model ordering has NOT been benchmarked.
> Do not treat these recommendations as optimal until GravitasBench data confirms them.
> Model names below are dated examples -- check host `/usage` for current offerings.

## The Principle

Spend intelligence where expected error cost exceeds expected inference cost. Route to stronger models (or deeper effort) when the cost of getting it wrong exceeds the cost of a longer, more expensive run.

## Conceptual Routing Policy

simple fix / answer / review
  -> fast model + low/medium reasoning effort + eco

moderate feature / debugging
  -> default Codex model + medium reasoning effort + balanced

high uncertainty / architecture / security
  -> high reasoning effort + deep

parallelizable large project
  -> Codex multi-agent / subagent fan-out

unresolvable failure after circuit breaker
  -> escalate reasoning effort (`model_reasoning_effort = "high"` / `"xhigh"`) or switch model

## When Native Codex Features Are Better

Do not replicate what Codex already does well:

| Task type | Use Gravitas | Use Codex native |
|-----------|:---:|:---:|
| Reliability enforcement | yes | -- |
| Evidence tracking | yes | -- |
| Requirement coverage | yes | -- |
| Interruption recovery | yes | -- |
| Parallel large project | -- | Subagents / multi-agent |
| Maximum reasoning depth | -- | `model_reasoning_effort` |
| Single-session complex task | yes | -- |

Gravitas + Codex subagents and higher reasoning effort are compatible and complementary.

## Model & Reasoning Effort Examples (check `codex` config / `/model` for current offerings)

- `gpt-5.5` (with `low` / `medium` / `high` / `xhigh` reasoning effort)
- `gpt-5.4` / `gpt-5.3-codex` / `gpt-5.2-codex`

Any of these may serve as baseline, treatment, or reference model in a
matched GravitasBench configuration. No model is the product's identity.

## Quota-Aware Routing

Monitor quota state with /usage before starting a long session.

If premium model quota is low:
1. Switch to a fast inexpensive model + Gravitas (the intended fallback)
2. Gravitas state.json allows continuation from any model switch point
3. The reliability difference should be reduced by Gravitas enforcement

This is Gravitas's core use case: when the premium quota is gone, the fallback with Gravitas should lose less reliability than the bare fallback model.

## GravitasBench Will Measure This

The actual reliability difference between models with and without Gravitas will be quantified in GravitasBench v1. Until that data exists, this document describes a working hypothesis, not a proven routing strategy.
