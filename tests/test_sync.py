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

"""Offline integration tests using real Git objects and disposable consumers."""

import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
ENV = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
           GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.invalid",
           GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.invalid")
LOCK = ".agents/upstream.lock"
SKILL = ".agents/skills/openspec-review"


def git(root, *args):
    return subprocess.check_output(["git", "-C", root, *args], env=ENV, text=True).strip()


def commit(root):
    git(root, "add", "-A")
    git(root, "commit", "-qm", "fixture", "--allow-empty")
    return git(root, "rev-parse", "HEAD")


def snapshot(root):
    result = {}
    for path in root.rglob("*"):
        name = path.relative_to(root)
        if name.parts[0] == ".git":
            continue
        info = path.lstat()
        data = os.readlink(path) if path.is_symlink() else path.read_bytes() if path.is_file() else None
        result[str(name)] = (data, info.st_mode, info.st_mtime_ns)
    return result


class SyncTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.source = self.base / "shared source"
        self.target = self.base / "consumer repo"
        for repo in (self.source, self.target):
            repo.mkdir()
            git(repo, "init", "-q", "-b", "main")
        for name in ("scripts", "skills", "standards", "licenses"):
            shutil.copytree(ROOT / name, self.source / name)
        for name in ("LICENSE", "NOTICE"):
            shutil.copy(ROOT / name, self.source)
        self.script = self.source / "scripts/sync.sh"
        self.oid = commit(self.source)
        self.lock = self.target / LOCK
        self.link = self.target / ".claude/skills/openspec-review"
        self.skill = self.target / SKILL

    def sync(self, *args, cwd=None, ok=True):
        result = subprocess.run([self.script, *args], cwd=cwd or self.target, env=ENV,
                                text=True, capture_output=True)
        self.assertEqual(result.returncode == 0, ok, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result.stdout + result.stderr

    def reject(self, *args, reason):
        before = snapshot(self.target)
        for mode in ([], ["--apply"]):
            self.assertIn(reason, self.sync(*args, *mode, ok=False))
            self.assertEqual(before, snapshot(self.target))

    def test_defaults_and_revision_selection(self):
        git(self.source, "checkout", "-qb", "topic")
        (self.source / "NOTICE").write_text("topic")
        topic = commit(self.source)
        (self.source / "NOTICE").write_text("unstaged")
        (self.source / "skills/local").touch()
        preview = self.sync()
        self.assertIn(self.oid, preview)
        self.assertIn("add " + LOCK, preview)
        self.assertEqual({}, snapshot(self.target))
        git(self.source, "branch", "-f", "main", topic)
        self.sync("--revision", self.oid, "--apply")
        self.assertEqual(json.loads(self.lock.read_text())["commit"], self.oid)
        self.assertEqual((self.target / ".agents/NOTICE").read_bytes(), (ROOT / "NOTICE").read_bytes())
        self.assertFalse((self.target / ".agents/skills/local").exists())
        git(self.source, "tag", "release")
        for rev in ["release", "topic"]:
            out = self.sync("--target", self.target.name, "--revision", rev, cwd=self.base)
            self.assertIn(topic, out)
        git(self.source, "tag", "topic")
        self.reject("--revision", "topic", reason="ambiguous")
        git(self.source, "branch", "-D", "main")
        self.reject(reason="refs/heads/main")

    def test_adoption_and_fresh_clone(self):
        (self.target / ".agents").mkdir()
        for name in ["skills", "standards"]:
            shutil.copytree(self.source / name, self.target / ".agents" / name)
        for name in [".pi", ".codex"]:
            (self.target / name).mkdir()
            (self.target / name / "skills").symlink_to("../.agents/skills")
        commit(self.target)
        initial = snapshot(self.target)
        self.assertIn("adopt " + SKILL, self.sync("--apply"))
        for name, value in initial.items():
            if name != ".agents":
                self.assertEqual(value, snapshot(self.target)[name])
        self.assertFalse(self.link.parent.exists())
        before = snapshot(self.target)
        self.assertIn("Already up to date", self.sync("--apply"))
        self.assertEqual(before, snapshot(self.target))
        other = self.base / "viewer"
        git(self.base, "init", "-q", "-b", "main", str(other))
        self.sync("--apply", cwd=other)
        self.assertEqual(self.lock.read_bytes(), (other / LOCK).read_bytes())
        self.assertFalse((other / ".pi").exists())
        commit(other)
        self.source.rename(self.base / "offline")
        clone = self.base / "fresh"
        git(self.base, "clone", "-q", "--no-local", str(other), str(clone))
        files = clone / ".agents"
        self.assertFalse(any(p.is_symlink() for p in files.rglob("*")))
        router = files / "skills/openspec/SKILL.md"
        for name in re.findall(r'\| `(openspec-[a-z-]+)` \|', router.read_text()):
            self.assertTrue((files / "skills" / name / "SKILL.md").is_file())
        for path in files.rglob("*.md"):
            for ref in re.findall(r'`((?:\.agents/|references/)[^`]+)`', path.read_text()):
                self.assertTrue(((clone if ref.startswith(".agents/") else path.parent) / ref).exists())
        for row in json.loads((clone / LOCK).read_text())["files"]:
            self.assertEqual((clone / row["path"]).read_bytes(),
                             (ROOT / Path(row["path"]).relative_to(".agents")).read_bytes())

    def test_upgrade_and_rollback(self):
        self.sync("--apply")
        local = self.skill / "notes"
        local.write_text("keep")
        original = self.lock.read_bytes()
        head = commit(self.target)
        (self.target / "AGENTS.md").write_text("local")
        git(self.target, "add", "AGENTS.md")
        index = git(self.target, "ls-files", "--stage")
        commit(self.source)
        self.assertEqual(self.sync("--apply").splitlines()[1:], ["update " + LOCK])
        resource = self.source / "skills/openspec-review/agents/openai.yaml"
        resource.rename(resource.with_name("new.yaml"))
        (self.source / "skills/openspec/references/answers.md").unlink()
        (self.source / "NOTICE").write_text("changed")
        (self.source / "skills/tool").write_bytes(b"\0\xff")
        (self.source / "skills/tool").chmod(0o755)
        commit(self.source)
        self.sync("--apply")
        self.assertFalse((self.skill / "agents/openai.yaml").exists())
        self.assertTrue((self.skill / "agents/new.yaml").exists())
        self.assertTrue(os.access(self.target / ".agents/skills/tool", os.X_OK))
        self.assertEqual(local.read_text(), "keep")
        self.assertEqual(index, git(self.target, "ls-files", "--stage"))
        self.assertEqual(head, git(self.target, "rev-parse", "HEAD"))
        commit(self.target)
        self.sync("--revision", self.oid, "--apply")
        self.assertEqual(original, self.lock.read_bytes())
        self.assertTrue((self.skill / "agents/openai.yaml").exists())
        self.assertEqual(local.read_text(), "keep")

    def test_claude(self):
        self.reject("--harness", "unknown", reason="invalid choice")
        self.assertIn("add .claude/skills", self.sync("--harness", "claude"))
        self.sync("--apply", "--harness", "claude")
        self.assertEqual(os.readlink(self.link), "../../" + SKILL)
        self.assertEqual(len(json.loads(self.lock.read_text())["links"]), 9)
        self.assertIn("Already up to date", self.sync("--apply"))
        self.link.unlink()
        self.link.symlink_to("../different")
        self.reject(reason="changed locally")
        self.link.unlink()
        self.link.symlink_to("../../" + SKILL)
        shutil.rmtree(self.source / "skills/openspec-review")
        commit(self.source)
        self.sync("--apply")
        self.assertFalse(self.link.is_symlink())
        self.assertTrue(self.link.with_name("openspec").is_symlink())

    def test_collisions(self):
        self.link.parent.mkdir(parents=True)
        self.link.symlink_to("../../" + SKILL)
        self.reject("--harness", "claude", reason="unmanaged")
        self.link.unlink()
        self.link.parent.rmdir()
        self.link.parent.symlink_to(self.base)
        self.reject("--harness", "claude", reason="ordinary directory")
        (self.target / ".agents").symlink_to(self.source)
        self.reject(reason="ordinary directory")
        (self.target / ".agents").unlink()
        self.skill.mkdir(parents=True)
        (self.skill / "SKILL.md").write_text("different")
        self.reject(reason="collision")
        (self.skill / "SKILL.md").unlink()
        (self.skill / "skill.md").touch()
        self.reject(reason="ambiguous")

    def test_tampered_lock(self):
        self.sync("--apply")
        commit(self.target)
        lock = self.lock.read_bytes()
        data = json.loads(lock)
        for change in [{"commit": "1" * 40}, {"files": data["files"] * 2},
                       {"files": [{"path": "../../AGENTS.md"}]}, {"version": 2}]:
            self.lock.write_text(json.dumps({**data, **change}))
            self.reject(reason=LOCK)
        self.lock.write_text("{")
        self.reject(reason=LOCK)
        self.lock.unlink()
        self.reject(reason=LOCK)
        self.lock.symlink_to(self.source / "NOTICE")
        self.reject(reason=LOCK)

    def test_staged_or_modified(self):
        self.sync("--apply")
        commit(self.target)
        (self.source / "skills/addition").touch()
        commit(self.source)
        md = self.skill / "SKILL.md"
        md.write_text("edited")
        self.reject(reason="changed locally")
        git(self.target, "add", str(md))
        shutil.copy(self.source / "skills/openspec-review/SKILL.md", md)
        self.reject(reason="staged")
        git(self.target, "restore", "--staged", str(md))
        md.unlink()
        self.reject(reason="deleted")
        md.symlink_to(self.source / "NOTICE")
        self.reject(reason="symlinks")

    def test_unmerged_and_missing_history(self):
        self.sync("--apply")
        commit(self.target)
        path = SKILL + "/SKILL.md"
        blob = git(self.target, "rev-parse", f"HEAD:{path}")
        git(self.target, "update-index", "--force-remove", path)
        subprocess.run(["git", "-C", self.target, "update-index", "--index-info"],
                       input=f"100644 {blob} 2\t{path}\n100644 {blob} 3\t{path}\n",
                       env=ENV, text=True, check=True)
        self.reject(reason="unmerged")
        git(self.target, "restore", "--staged", path)
        commit(self.source)
        shutil.move(self.source, self.base / "original")
        git(self.base, "clone", "-q", "--depth", "1", (self.base / "original").as_uri(),
            str(self.source))
        self.reject(reason="fetch")

    def test_source_and_target_checks(self):
        self.assertIn("distinct", self.sync(cwd=self.source, ok=False))
        (self.target / "sub").mkdir()
        self.reject("--target", self.target / "sub", reason="root")
        self.reject("--revision", "missing", reason="missing")
        (self.source / "skills/unsafe").symlink_to("outside")
        commit(self.source)
        self.reject(reason="regular files")
        (self.source / "skills/unsafe").unlink()
        (self.source / "LICENSE").unlink()
        commit(self.source)
        self.reject(reason="LICENSE")

    def test_failed_write_restores_files_and_links(self):
        spec = importlib.util.spec_from_file_location("sync", self.script.with_suffix(".py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.sync("--harness", "claude", "--apply")
        before = snapshot(self.target)
        shutil.rmtree(self.source / "skills/openspec-review")
        (self.source / "skills/new").mkdir()
        (self.source / "skills/new/SKILL.md").touch()
        oid = commit(self.source)
        consumer = module.Consumer(self.target)
        old, harness = module.previous(consumer.read(LOCK))
        changes = consumer.plan(old, module.inventory(oid, harness))
        replace = os.replace

        def fail_on_lock(source, target):
            if target == self.lock and source.name.isdigit():
                raise OSError("test failure")
            replace(source, target)

        with patch.object(os, "replace", fail_on_lock):
            with self.assertRaisesRegex(module.Conflict, "Restored previous files"):
                module.apply(self.target, changes)
        for path in before:
            if not (self.target / path).is_dir():
                self.assertEqual(before[path], snapshot(self.target)[path])
        self.assertEqual(before.keys(), snapshot(self.target).keys())


if __name__ == "__main__":
    unittest.main()
