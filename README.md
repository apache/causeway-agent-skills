# Apache Causeway Agent Skills

This repository is the shared source of OpenSpec skills and contribution standards for Apache Causeway projects.
Maintainers review shared changes here and adopt them separately in each consumer.
Use the [sync command](scripts/sync.sh) for a manual update in a consumer checkout.

See the [maintenance roadmap](openspec/planned-changes/README.md) for planned upstream reconciliation and downstream update PRs.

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

## Synchronise a consumer

Maintainers need Bash, Git 2.31 or newer and Python 3.9 or newer with its standard library on macOS or Linux.
Keep a local clone of this repository and update its local `main` deliberately.
Only run one writer per checkout.
From the root of a separate consumer Git checkout, preview the update.

```sh
tool="$HOME/repos/github/apache/causeway-agent-skills/scripts/sync.sh"
"$tool"
```

Adjust the path or put the shared repository's `scripts/` directory on PATH and use `sync.sh`.
The preview prints the full commit ID, target directory and planned changes, including new files.
Review the source revision and changes before applying.
For an exact repeat of the preview, substitute its full commit ID below.

```sh
"$tool" --revision FULL_COMMIT_ID --apply
git status --short
git diff -- .agents
```

Check new files separately because Git diff omits untracked content.
Stage the managed files and lock together after review and open a consumer PR.
The tool leaves staging, commits and publication to you.

| Option | Behaviour |
|---|---|
| `--target PATH` | Defaults to the caller's current directory and accepts a relative or absolute worktree root. |
| `--revision REV` | Defaults to the shared clone's local main branch, regardless of the current branch. Accepts a local branch, tag or full commit ID. |
| `--apply` | Writes the planned changes. Without this flag the command only previews. |
| `--harness claude` | Adds relative per-skill links for Claude Code and remembers this choice in the lock. |

For example, `"$tool" --apply` applies the current local main revision, which might have advanced since preview.
No automatic fetch or branch switch occurs.
The script reads committed Git blobs, including nested resources, executable modes, LICENSE, NOTICE and the licences under `licenses/`.
Successful previews, updates and unchanged runs exit zero.
Conflicts and command failures exit 1 and invalid arguments exit 2.

### Harness links

Use the defaults for core and viewer.
First adoption leaves existing harness files alone.
To opt into Claude Code links, preview with `"$tool" --harness claude` and repeat with `--apply`.
For example, `.claude/skills/openspec` points to `../../.agents/skills/openspec`.
Subsequent updates maintain these links even when you omit the option.
Unmanaged links are never adopted, even when their destinations match.

### Lock, conflicts and recovery

The deterministic JSON file `.agents/upstream.lock` records format version 1, the canonical source, resolved commit, sorted file paths, Git modes and SHA-256 hashes, plus the harness selection and literal link targets.
The tool regenerates the previous inventory from the source commit before trusting ownership.
Ensure both the old and new commits are available in the shared clone, fetching missing history there if necessary.

On first adoption identical ordinary files stay in place.
Reconcile differing files manually, preserve local additions under distinct names and resolve staged or unmerged changes on affected paths before retrying.
Check unexpected links and case or Unicode aliases reported by the preview.
Save any local changes before restoring a missing or changed managed file or lock from a known good consumer commit.
There is no force option.

To roll back a committed adoption, preview and apply the earlier source commit using `--revision`.
Updates remove only unchanged, previously managed files and links.
The lock is written last.
On a write error the tool attempts to restore the originals and reports any incomplete recovery.
A crash or concurrent edit can interrupt recovery.
Inspect Git status, the previous lock and any remaining `.skills-sync-*` directory before restoring only the affected paths and retrying.

### Offline tests

From this repository run `python3 -B tests/test_sync.py -v`.
The tests create temporary source and consumer repositories and require no network or live agent harness.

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
3. Test the committed branch with `scripts/sync.sh --revision BRANCH --target PATH --apply` in the disposable consumer and verify routing, references and the affected workflow.
   Confirm the consumer's local verification instructions remain intact.
4. Open a pull request here with the reproduction, expected behaviour and checks performed.
   After review, offer the resulting revision to each consumer in a separate pull request.

## Licensing

See the [Apache License 2.0](LICENSE) and [NOTICE](NOTICE).
The imported files retain their existing licence declarations, including the MIT declaration on `openspec-oneshot`.
The [OpenSpec](https://github.com/Fission-AI/OpenSpec) MIT copyright and permission notice is included in [licenses/OpenSpec-MIT.txt](licenses/OpenSpec-MIT.txt).
Keep applicable licence notices with redistributed material.
