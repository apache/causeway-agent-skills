# Automate consumer update PRs

[Maintenance roadmap](../README.md) · Step 5b · Deferred

## Why

Offer each consumer a reviewed commit of this repository without repeating the same manual steps or coupling release schedules.

## Approach

Use the existing [sync procedure](../../../README.md#synchronise-a-consumer) with a full reviewed Causeway commit ID.
Maintain explicit repository and branch targets and verify them before each run.
The initial rollout used the following targets.

| Repository under apache | Target |
|---|---|
| causeway, causeway-viewer-webcomponents, causeway-build-image, causeway-workspace | `main` |
| causeway-app-helloworld, causeway-app-simpleapp | `v4-jpa-SNAPSHOT` |
| causeway-app-petclinic | `main` |
| causeway-app-referenceapp, causeway-antora | `master` |
| causeway-site | Separate PRs for `asf-staging` and `asf-site` |

Allow maintainers to revise these targets as branches change.
Skip legacy and release branches unless explicitly selected.
Check ASF permissions before selecting an automation mechanism and retain manual updates for repositories without automation.
Preview each checkout, skip unchanged targets and report conflicts without overwriting local edits.
Open or refresh one PR per changed target with the managed files, lock and verification evidence.
Leave review, merging, deferral, rollback and any site publication to the consumer maintainers.

## Acceptance

Rehearse an update against a changed consumer, an unchanged consumer and one with conflicting local modifications.
Check that repeated runs avoid duplicate PRs, a deferred consumer retains its revision and a site update cannot publish automatically.
