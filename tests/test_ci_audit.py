from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from scripts.check_public import validate_paths
from tests.support import Case

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from audit_public import audit_attribution, audit_content, audit_repository

ROOT = Path(__file__).resolve().parents[1]


class CIAuditTests(Case):
    def test_only_reviewed_workflow_path_is_allowed(self):
        validate_paths([".github/workflows/ci.yml"])
        for path in (".github/workflows/unreviewed.yml", ".github/private.json", "docs/unknown.yml"):
            with self.assertRaises(ValueError):
                validate_paths([path])

    def test_secret_diagnostics_redact_matching_value(self):
        token = "ghp_" + "a" * 36
        with self.assertRaises(ValueError) as raised:
            audit_content("docs/example.md", token.encode())
        self.assertIn("github_token", str(raised.exception))
        self.assertNotIn(token, str(raised.exception))
        audit_content("docs/example.md", b"No credentials or game assets included.")

    def test_private_document_and_binary_data_are_rejected(self):
        for content in (b"PRIVATE DEVELOPMENT DOCUMENT", b"SQLite format 3\x00rest", b"\xff\xfe"):
            with self.assertRaises(ValueError):
                audit_content("docs/private.md", content)

    def git(self, root, *arguments):
        return subprocess.run(["git", *arguments], cwd=root, check=True, capture_output=True)

    def commit(self, root):
        self.git(root, "-c", "user.name=Audit Fixture", "-c", "user.email=fixture@localhost", "-c", "commit.gpgsign=false", "commit", "-qm", "fixture")

    def setup_repository(self, root):
        self.git(root, "init", "-q", "-b", "main")
        shutil.copy2(ROOT / "LICENSE", root / "LICENSE")
        (root / ".gitignore").write_text(".development/\n")
        (root / "README.md").write_text("Offline prototype.\n")
        self.git(root, "add", ".")
        self.commit(root)

    def test_history_audit_catches_removed_private_file(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            self.setup_repository(root)
            (root / ".development").mkdir()
            (root / ".development/private.md").write_text("private fixture")
            self.git(root, "add", "-f", ".development/private.md")
            self.commit(root)
            self.git(root, "rm", ".development/private.md")
            self.commit(root)
            audit_repository(root)
            with self.assertRaises(ValueError):
                audit_repository(root, history=True)

    def test_history_and_staged_audit_validate_distinct_trees(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            self.setup_repository(root)
            result = audit_repository(root, history=True)
            self.assertEqual(result["commits"], 1)
            (root / "README.md").write_text("PRIVATE DEVELOPMENT DOCUMENT")
            self.git(root, "add", "README.md")
            audit_repository(root, history=True)
            with self.assertRaises(ValueError):
                audit_repository(root, staged=True)

    def public_commit(self, root):
        self.git(root, "-c", "user.name=ImPanick", "-c", "user.email=ImPanick@users.noreply.github.com",
                 "-c", "commit.gpgsign=false", "commit", "-qm", "fixture")

    def test_attribution_checks_removed_historical_identity_without_echoing_values(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            self.setup_repository(root)
            (root / "README.md").write_text("Updated fixture\n")
            self.git(root, "add", "README.md")
            self.public_commit(root)
            with self.assertRaises(ValueError) as raised:
                audit_attribution(root)
            self.assertIn("identity values redacted", str(raised.exception))
            self.assertNotIn("fixture@localhost", str(raised.exception))
            self.assertNotIn("Audit Fixture", str(raised.exception))

    def test_handle_attribution_and_staged_license_validation(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            self.git(root, "init", "-q", "-b", "main")
            shutil.copy2(ROOT / "LICENSE", root / "LICENSE")
            self.git(root, "add", "LICENSE")
            self.public_commit(root)
            self.assertEqual(audit_attribution(root), 1)
            (root / "LICENSE").write_text((root / "LICENSE").read_text().replace("ImPanick", "License Fixture"))
            self.git(root, "add", "LICENSE")
            with self.assertRaises(ValueError):
                audit_attribution(root, staged=True)
            self.public_commit(root)
            with self.assertRaises(ValueError):
                audit_attribution(root)
