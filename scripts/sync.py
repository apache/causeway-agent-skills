#
# Licensed to the Apache Software Foundation (ASF) under one
# or more contributor license agreements.  See the NOTICE file
# distributed with this work for additional information
# regarding copyright ownership.  The ASF licenses this file
# to you under the Apache License, Version 2.0 (the
# "License"); you may not use this file except in compliance
# with the License.  You may obtain a copy of the License at
#
#       https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing,
# software distributed under the License is distributed on an
# "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
# KIND, either express or implied.  See the License for the
# specific language governing permissions and limitations
# under the License.

"""Preview and install committed Causeway skills into one consumer worktree."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import unicodedata
from typing import NamedTuple

SOURCE = Path(__file__).resolve().parents[1]
LOCK = ".agents/upstream.lock"
PAYLOAD = ("skills", "standards", "LICENSE", "NOTICE", "licenses")
COMMIT = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")


class Conflict(Exception):
    """A condition the maintainer must resolve before applying."""


class Entry(NamedTuple):
    mode: str
    data: bytes


def git(root, *args):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1",
               GIT_NO_REPLACE_OBJECTS="1")
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE",
                "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_PREFIX"):
        env.pop(key, None)
    result = subprocess.run(["git", "-C", root, *args], capture_output=True, env=env)
    if result.returncode:
        raise Conflict(result.stderr.decode(errors="replace").strip() or f"git {args[0]} failed")
    return result.stdout


def arguments():
    parser = argparse.ArgumentParser(prog="sync.sh", description=__doc__, allow_abbrev=False)
    parser.add_argument("--target", type=Path, default=Path.cwd(),
                        help="consumer Git worktree root (default: current directory)")
    parser.add_argument("--revision", help="local branch, tag or full commit ID (default: local main)")
    parser.add_argument("--harness", choices=["claude"], help="also manage Claude Code skill links")
    parser.add_argument("--apply", action="store_true", help="write changes (default: preview)")
    return parser.parse_args()


def check_target(target):
    for root in (SOURCE, target):
        inside = git(root, "rev-parse", "--is-inside-work-tree").strip()
        if inside != b"true" or git(root, "rev-parse", "--show-prefix").rstrip(b"\n"):
            raise Conflict(f"{root}: use the root of a Git worktree")
    if target.samefile(SOURCE):
        raise Conflict("Choose a consumer checkout distinct from the source")


def resolve(revision):
    if revision is None:
        ref = "refs/heads/main"
    elif COMMIT.fullmatch(revision):
        ref = revision
    else:
        choices = [f"refs/{kind}/{revision}" for kind in ("heads", "tags")]
        matches = set(git(SOURCE, "for-each-ref", "--format=%(refname)").decode().splitlines())
        found = [name for name in choices if name in matches]
        if len(found) != 1:
            raise Conflict(f"{revision!r}: missing or ambiguous local branch/tag, use a full commit ID")
        ref = found[0]
    try:
        oid = git(SOURCE, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()
    except Conflict as error:
        raise Conflict(f"{ref}: fetch the required commit in the shared clone") from error
    if COMMIT.fullmatch(ref) and oid != ref:
        raise Conflict(f"{ref}: expected a full commit ID")
    return oid


def payload(oid):
    files = {}
    for row in git(SOURCE, "ls-tree", "-rz", oid, "--", *PAYLOAD).split(b"\0"):
        if not row:
            continue
        meta, raw = row.split(b"\t", 1)
        mode, kind, blob = meta.decode().split()
        name = raw.decode("utf-8")
        if mode not in ("100644", "100755") or kind != "blob":
            raise Conflict(f"{name}: source must contain only regular files")
        if not name.isprintable() or "\\" in name or any(
                part in ("", ".", "..") or part.casefold() == ".git" for part in name.split("/")):
            raise Conflict(f"{name!r}: unsafe source path")
        files[".agents/" + name] = Entry(mode, git(SOURCE, "cat-file", "blob", blob))

    for notice in ("LICENSE", "NOTICE", "licenses/OpenSpec-MIT.txt"):
        if ".agents/" + notice not in files:
            raise Conflict(f"{oid}: missing {notice}")
    if not any(key.startswith(".agents/standards/") for key in files):
        raise Conflict(f"{oid}: missing standards")
    if not skill_names(files):
        raise Conflict(f"{oid}: missing skills/*/SKILL.md")
    return files


def skill_names(files):
    return sorted(Path(name).parent.name for name in files
                  if re.fullmatch(r"\.agents/skills/[^/]+/SKILL\.md", name))


def inventory(oid, harness):
    files = payload(oid)
    manifest = {
        "version": 1,
        "source": "apache/causeway-agent-skills",
        "commit": oid,
        "files": [{"path": path, "mode": entry.mode, "sha256": hashlib.sha256(entry.data).hexdigest()}
                  for path, entry in sorted(files.items())],
        "harness": harness,
        "links": [],
    }
    if harness == "claude":
        for name in skill_names(files):
            path = f".claude/skills/{name}"
            target = f"../../.agents/skills/{name}"
            manifest["links"].append({"path": path, "target": target})
            files[path] = Entry("120000", target.encode())
    files[LOCK] = Entry("100644", (json.dumps(manifest, indent=2) + "\n").encode())
    return files


def previous(lock):
    if lock is None:
        return {}, None
    try:
        record = json.loads(lock.data)
        oid, harness = record["commit"], record["harness"]
        if not COMMIT.fullmatch(oid) or harness not in (None, "claude"):
            raise ValueError("unknown commit or harness")
        # Never use paths supplied by the consumer lock as filesystem instructions.
        files = inventory(resolve(oid), harness)
        if files[LOCK] != lock:
            raise ValueError("inventory differs from its recorded revision")
    except (KeyError, ValueError, TypeError, Conflict) as error:
        raise Conflict(f"{LOCK}: {error}. Restore the lock or fetch its recorded history.") from error
    return files, harness


class Consumer:
    def __init__(self, root):
        self.root = root
        self.names = {}
        staged = git(root, "diff", "--cached", "--name-only", "--no-renames", "-z")
        self.staged = set(os.fsdecode(staged).split("\0"))
        self.tracked = set(os.fsdecode(git(root, "ls-files", "-z")).split("\0"))

    def check_name(self, parent, part):
        # Also detect collisions before creating a directory on a case-insensitive volume.
        def key(name):
            return unicodedata.normalize("NFC", name).casefold()

        if parent not in self.names:
            self.names[parent] = {}
            if parent.is_dir():
                for name in os.listdir(parent):
                    self.names[parent].setdefault(key(name), set()).add(name)
        names = self.names[parent].setdefault(key(part), set())
        names.add(part)
        if len(names) > 1:
            raise Conflict(f"{parent / part}: ambiguous path spellings {sorted(names)}")

    def read(self, name):
        path = self.root
        for part in name.split("/"):
            self.check_name(path, part)
            path = path / part
            relative = path.relative_to(self.root).as_posix()
            if relative in self.staged:
                raise Conflict(f"{relative}: staged or unmerged change, resolve it first")
            if relative == name:
                break
            if path.is_symlink() or relative in self.tracked or (path.exists() and not path.is_dir()):
                raise Conflict(f"{relative}: expected an ordinary directory")
            if os.path.lexists(path / ".git"):
                raise Conflict(f"{relative}: refusing to enter a nested repository")

        try:
            mode = path.lstat().st_mode
        except FileNotFoundError:
            if name in self.tracked:
                raise Conflict(f"{name}: restore the locally deleted file")
            return None
        if stat.S_ISLNK(mode) and name.startswith(".claude/skills/"):
            return Entry("120000", os.fsencode(os.readlink(path)))
        if not stat.S_ISREG(mode):
            raise Conflict(f"{name}: expected an ordinary file, check for symlinks or collisions")
        return Entry("100755" if mode & stat.S_IXUSR else "100644", path.read_bytes())

    def plan(self, old, new):
        changes = {}
        conflicts = []
        for name in sorted(set(old) | set(new)):
            before, after = old.get(name), new.get(name)
            try:
                actual = self.read(name)
                if before is not None and actual != before:
                    raise Conflict(f"{name}: managed path changed locally, reconcile it first")
                if before is None and actual is not None:
                    if actual != after or actual.mode == "120000":
                        raise Conflict(f"{name}: unmanaged collision, move it first")
                    print("adopt", name)
                elif actual != after:
                    action = "delete" if after is None else "add" if actual is None else "update"
                    print(action, name)
                    changes[name] = (actual, after)
            except Conflict as error:
                conflicts.append(str(error))
        if conflicts:
            raise Conflict("\n".join(conflicts))
        return changes


def prepare(path, entry):
    if entry.mode == "120000":
        path.symlink_to(os.fsdecode(entry.data))
    else:
        path.write_bytes(entry.data)
        path.chmod(0o755 if entry.mode == "100755" else 0o644)


def apply(root, changes):
    """Prepare on the target volume and keep originals until the lock is installed."""
    order = sorted(changes, key=lambda name: (name == LOCK, name))
    backups = []
    created = []
    with tempfile.TemporaryDirectory(dir=root, prefix=".skills-sync-") as temp:
        work = Path(temp)
        for index, name in enumerate(order):
            after = changes[name][1]
            if after is not None:
                prepare(work / str(index), after)
        try:
            for index, name in enumerate(order):
                path = root / name
                before, after = changes[name]
                for parent in reversed(path.relative_to(root).parents):
                    directory = root / parent
                    if not directory.exists():
                        directory.mkdir()
                        created.append(directory)
                backup = None
                if before is not None:
                    backup = work / f"old-{index}"
                    os.replace(path, backup)
                backups.append((path, backup))
                if after is not None:
                    os.replace(work / str(index), path)
        except OSError as error:
            failures = []
            for path, backup in reversed(backups):
                try:
                    if backup is None:
                        path.unlink(missing_ok=True)
                    else:
                        os.replace(backup, path)
                except OSError as failure:
                    failures.append(str(failure))
            for directory in reversed(created):
                try:
                    directory.rmdir()
                except OSError as failure:
                    failures.append(str(failure))
            if failures:
                rescue = work.with_name(work.name + "-recovery")
                work.rename(rescue)
                raise Conflict(f"{error}. Incomplete restoration, check {rescue}: {failures}") from error
            raise Conflict(f"{error}. Restored previous files.") from error


def main():
    args = arguments()
    target = args.target.resolve(strict=True)
    check_target(target)
    oid = resolve(args.revision)
    print("Apply" if args.apply else "Preview", oid, "to", target)
    consumer = Consumer(target)
    old, harness = previous(consumer.read(LOCK))
    new = inventory(oid, args.harness or harness)
    changes = consumer.plan(old, new)
    if not changes:
        print("Already up to date")
    elif args.apply:
        apply(target, changes)


if __name__ == "__main__":
    try:
        main()
    except (Conflict, OSError, UnicodeError, RuntimeError) as error:
        sys.exit(f"sync: {error}")
