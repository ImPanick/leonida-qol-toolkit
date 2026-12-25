from __future__ import annotations

import io
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
import zipfile

from scripts.check_public import validate_paths
from tests.support import Case

ROOT = Path(__file__).resolve().parents[1]


class ReleaseTests(Case):
    def test_private_and_generated_paths_refused(self):
        for name in (".development/plan.md", "docs/.Development/plan.md", "docs/backup.zip", "tests/state.sqlite3", "docs/state.sqlite3-wal", "docs/.env",
                     "../outside", "/absolute", "unexpected/private.md"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                validate_paths([name])
        validate_paths(["README.md", "leonida_qol/core.py", "tests/test_release.py"])

    def prepare_repository(self, directory):
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=directory, check=True)
        for name in (".gitignore", ".gitattributes", "README.md", "LICENSE", "NOTICE.md", "scripts/check_public.py", "scripts/distribution_policy.py", "scripts/build_source.py", ".githooks/pre-commit"):
            target = directory / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, target)
        (directory / ".development").mkdir()
        (directory / ".development" / "private.md").write_text("PRIVATE DEVELOPMENT DOCUMENT: fixture")
        subprocess.run(["git", "config", "core.hooksPath", ".githooks"], cwd=directory, check=True)
        subprocess.run(["git", "add", "."], cwd=directory, check=True)

    def commit(self, directory, *, bypass_fixture_hook=False):
        command = ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@localhost"]
        if bypass_fixture_hook:
            command += ["-c", "core.hooksPath=/dev/null"]
        return subprocess.run([*command, "commit", "-qm", "fixture"], cwd=directory, capture_output=True, text=True)

    def test_normal_add_ignores_private_and_hook_rejects_force_add(self):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            self.prepare_repository(directory)
            paths = subprocess.check_output(["git", "ls-files"], cwd=directory).decode()
            self.assertNotIn(".development", paths)
            subprocess.run(["git", "add", "-f", ".development/private.md"], cwd=directory, check=True)
            result = self.commit(directory)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Private/generated path", result.stderr)

    def test_git_archive_excludes_even_forced_private_path(self):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            self.prepare_repository(directory)
            subprocess.run(["git", "add", "-f", ".development/private.md"], cwd=directory, check=True)
            # Deliberately bypass the hook only in this throwaway fixture to test export-ignore.
            result = self.commit(directory, bypass_fixture_hook=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            data = subprocess.check_output(["git", "archive", "--format=tar", "HEAD"], cwd=directory)
            with tarfile.open(fileobj=io.BytesIO(data)) as archive:
                self.assertFalse(any(".development" in name for name in archive.getnames()))

    def test_hook_rejects_private_content_and_symlinks(self):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            self.prepare_repository(directory)
            (directory / "docs").mkdir()
            private_copy = directory / "docs" / "copied-plan.md"
            private_copy.write_text("PRIVATE DEVELOPMENT DOCUMENT: fixture")
            subprocess.run(["git", "add", "docs/copied-plan.md"], cwd=directory, check=True)
            result = self.commit(directory)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Private document content", result.stderr)
            private_copy.unlink()
            private_copy.symlink_to("../.development/private.md")
            subprocess.run(["git", "add", "docs/copied-plan.md"], cwd=directory, check=True)
            result = self.commit(directory)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Non-regular public file", result.stderr)

    def test_clean_source_export_is_deterministic_and_dirty_tree_refused(self):
        with TemporaryDirectory() as tmp:
            directory = Path(tmp) / "repository"
            directory.mkdir()
            self.prepare_repository(directory)
            result = self.commit(directory)
            self.assertEqual(result.returncode, 0, result.stderr)
            outputs = [Path(tmp) / "first.zip", Path(tmp) / "second.zip"]
            for path in outputs:
                result = subprocess.run([sys.executable, "scripts/build_source.py", "--output", str(path)], cwd=directory,
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(outputs[0].read_bytes(), outputs[1].read_bytes())
            with zipfile.ZipFile(outputs[0]) as archive:
                self.assertFalse(any(".development" in name or "/.git/" in name for name in archive.namelist()))
            (directory / "README.md").write_text("uncommitted change")
            refused = Path(tmp) / "refused.zip"
            result = subprocess.run([sys.executable, "scripts/build_source.py", "--output", str(refused)], cwd=directory,
                                    capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(refused.exists())
