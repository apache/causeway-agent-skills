# Reconcile upstream OpenSpec skills

[Maintenance roadmap](../README.md) · Step 5a · [CAUSEWAY-4089](https://issues.apache.org/jira/browse/CAUSEWAY-4089) · Deferred

## Why

An upstream release may change the order or meaning of workflow steps that Causeway has customised.
Reconcile those changes once in this repository before offering a reviewed revision to consumers.
Start with a maintainer-triggered process.

## 5a.1 Establish the baseline

Use pristine generated Markdown and supporting resources as the comparison base.
Keep the snapshot in `upstream/skills/` outside the distributed inventory.
Record the exact release, immutable source identity, generation profile, tool version, reproduction commands, licences and file hashes in or alongside `upstream/openspec.lock`.
The separate consumer lock `.agents/upstream.lock` continues to identify a reviewed Causeway commit and its managed files.

Use the [initial import inventory](../../../README.md#initial-import) to classify the files.

- Six customised skills declare generator version `1.6.0`.
  Verify the generated originals before treating them as ancestors.
- The router and its two reference documents carry a reference identifier that has not been verified as a source commit.
  Establish their provenance separately.
- Protect Causeway's `openspec-oneshot`, `openspec-review`, review interface metadata and both standards as locally owned files.

Where the original cannot be reproduced, record the uncertainty.
Review a selected pristine snapshot against the current files by hand, identify local changes and approve that starting point before automating future merges.

## 5a.2 Reconcile releases

Propose a maintainer command such as `./scripts/reconcile.sh --version VERSION` that previews a selected release in isolation.
For each upstream-owned file compare the previous pristine output, the current Causeway version and the incoming pristine output.
Use a three-way merge for matching files and report upstream additions, deletions, possible renames and local name collisions separately.
Keep conflicts visible and require a decision before accepting removals or replacing local content.

Show upstream changes, retained Causeway edits and proposed results separately.
Require explicit application after preview.
Keep the old baseline available until conflicts are resolved and include the new pristine snapshot, provenance, licence changes and reconciled output together in a central review.
Do not modify consumer checkouts during reconciliation.

## 5a.3 Guide maintainer review

Plan a dedicated `$openspec-reconcile` skill at `.agents/skills/openspec-reconcile/SKILL.md` in this repository only.
Keep it out of the distributed `skills/` tree.
The script handles reproducible file operations.
The skill explains upstream intent, guides conflict resolution and reviews workflow semantics even when the textual merge succeeds.

Check routing and references, one active change per worktree, proposal and implementation commit boundaries, manual test packs, independent review, archive validation and supported CLI fallbacks.
Exercise affected workflows with Codex and Pi in disposable consumers using their own verification instructions.
Keep human approval of the central PR separate from downstream updates.

## Acceptance

- Reproduce the baseline and demonstrate an unchanged run without drift.
- Rehearse both a textual conflict and a clean merge that changes workflow behaviour.
  Show how the maintainer detects and resolves each.
- Confirm that local-only skills and standards survive, including when upstream introduces a similarly named skill.
- Verify the existing sync inventory excludes the pristine snapshot, upstream lock, reconciliation script and maintainer skill.
- Repeat the accepted update and confirm no further changes.
