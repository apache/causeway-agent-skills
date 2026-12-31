# Causeway agent skills maintenance

[Shared skills and manual updates](../../README.md)

The initial rollout under [CAUSEWAY-4088](https://issues.apache.org/jira/browse/CAUSEWAY-4088) is complete.
[CAUSEWAY-4089](https://issues.apache.org/jira/browse/CAUSEWAY-4089) tracks step 5a, including the upstream baseline, reconciliation tooling and the maintainer-only `$openspec-reconcile` skill.
Both stages are deferred and can be proposed independently when needed.

| Step | Plan | Outcome |
|---|---|---|
| 5a.1 | [Establish the upstream baseline](reconcile-upstream-skills/proposal.md#5a1-establish-the-baseline) | Reproducible pristine OpenSpec output with provenance |
| 5a.2 | [Reconcile releases](reconcile-upstream-skills/proposal.md#5a2-reconcile-releases) | Deterministic three-way comparison and reviewable changes |
| 5a.3 | [Guide maintainer review](reconcile-upstream-skills/proposal.md#5a3-guide-maintainer-review) | A dedicated local `$openspec-reconcile` skill and workflow checks |
| 5b | [Automate consumer updates](automate-skill-updates/proposal.md) | Separate PRs offering a reviewed Causeway revision |

A maintainer chooses an OpenSpec release for 5a.
Only a reviewed Causeway commit becomes input to 5b.
The existing manual [sync procedure](../../README.md#synchronise-a-consumer) remains available throughout.
Keep planned work here until it is promoted to an active change under `openspec/changes/`.
