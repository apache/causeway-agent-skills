# Apache Causeway Agent Skills

This repository is the shared source of OpenSpec skills and contribution standards for Apache Causeway projects.
Maintainers review shared changes here and adopt them separately in each consumer.
The first import establishes the source files only.
Automated synchronisation and consumer adoption are separate steps.

## Consumer layout

A consuming repository commits ordinary files under its own `.agents/` directory.

| Shared source | Path in a consumer | Contents |
|---|---|---|
| [skills](skills/) | `.agents/skills/` | Complete skill directories including references and harness metadata |
| [standards](standards/) | `.agents/standards/` | [OpenSpec workflow](standards/openspec-workflow.md) and [commit conventions](standards/commit-messages.md) |

Start with the [OpenSpec router](skills/openspec/SKILL.md) in a consumer with the OpenSpec CLI installed.
A fresh consumer clone should contain everything the skills reference without submodules, global skill installation or symlinks.
Paths beginning with `.agents/` resolve from the consumer root.
The router's `references/` paths resolve from its own skill directory.

Keep `AGENTS.md`, repository-specific skills, harness settings and `openspec/` in the consuming repository.
Its `AGENTS.md` should identify the applicable build, test and documentation checks and point to the two standards.
For example, core can require Maven checks for affected modules while an image repository can specify a Docker smoke test.
The shared workflow delegates those commands to the consumer.
The issue keys and consumer examples in the standards illustrate Causeway practice.

## Initial import

The source is [apache/causeway at bd3abfa79e3634bd827080e2f7d7e6a5062b033f](https://github.com/apache/causeway/tree/bd3abfa79e3634bd827080e2f7d7e6a5062b033f/.agents).
The initial commit preserves both directory trees exactly.

| Origin | Skills | Evidence in the import |
|---|---|---|
| OpenSpec router | `openspec` | Reference identifier `eac6a9f83d3b` and both reference documents |
| Customised OpenSpec skills | `openspec-propose`, `openspec-update-change`, `openspec-explore`, `openspec-apply-change`, `openspec-sync-specs`, `openspec-archive-change` | Each declares `generatedBy` as `1.6.0` |
| Causeway workflow | [openspec-oneshot](skills/openspec-oneshot/SKILL.md), [openspec-review](skills/openspec-review/SKILL.md) | End-to-end coordination and independent review with [interface metadata](skills/openspec-review/agents/openai.yaml) |

The table records the imported metadata.
The router identifier is not a verified upstream commit.
The generator version describes the original templates and does not establish a minimum CLI version.
The workflow standard includes fallbacks for OpenSpec 1.3.
Local customisations cover one change per worktree, proposal and implementation commits, manual test packs, independent review and archive checks.

To verify the initial import, run this in the shared repository at its first commit with a core checkout containing the recorded revision.
Adjust the path to core as needed.

```sh
core=../causeway
baseline=bd3abfa79e3634bd827080e2f7d7e6a5062b033f
for dir in skills standards; do
    test "$(git rev-parse "HEAD:$dir")" = "$(git -C "$core" rev-parse "$baseline:.agents/$dir")" || exit 1
done
```

## Propose a shared fix

1. Reproduce the problem in a disposable consumer with its own `AGENTS.md`.
2. Branch from this repository's main branch and edit the affected skill, resource or standard.
   Keep Causeway customisations identifiable when refreshing upstream templates.
3. Copy the two directories under the disposable consumer's `.agents/` and verify routing, references and the affected workflow.
   Confirm the consumer's local verification instructions remain intact.
4. Open a pull request here with the reproduction, expected behaviour and checks performed.
   After review, offer the resulting revision to each consumer in a separate pull request.

## Licensing

See the [Apache License 2.0](LICENSE) and [NOTICE](NOTICE).
The imported files retain their existing licence declarations, including the MIT declaration on `openspec-oneshot`.
The [OpenSpec](https://github.com/Fission-AI/OpenSpec) MIT copyright and permission notice is included in [licenses/OpenSpec-MIT.txt](licenses/OpenSpec-MIT.txt).
Keep applicable licence notices with redistributed material.
