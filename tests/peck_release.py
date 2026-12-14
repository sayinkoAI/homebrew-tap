"""Test both sides of a handoff against a temporary Git remote, never GitHub."""

import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import plistlib
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
SCRIPT = Path(__file__).resolve().parents[1] / "scripts/peck_release.py"
spec = importlib.util.spec_from_file_location("publisher", SCRIPT)
publisher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publisher)
git = publisher.git


class TapTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name).resolve()
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(root)
        git("init", "--quiet", "--bare", "-b", "main", "remote")
        git("init", "--quiet", "-b", "main", "tap")
        os.chdir(root / "tap")
        git("remote", "add", "origin", str(root / "remote"))
        Path(publisher.RECORD).write_text(json.dumps({"version": "0.1.2", "build": 3, "source_id": None}))
        Path("Casks").mkdir()
        Path("Casks/peck.rb").write_text("old")
        publisher.commit("Initial release", ["Casks/peck.rb", publisher.RECORD])
        git("push", "--quiet", "origin", "main")
        self.start = git("rev-parse", "HEAD")

        self.output = root / "package"
        self.ready = self.output / "homebrew-tap"
        (self.ready / "Casks").mkdir(parents=True)
        self.record = {"version": "0.1.3", "build": 4, "source_id": "a" * 64}
        (self.ready / publisher.RECORD).write_text(json.dumps(self.record))
        for name in ("LICENSE", "README.md"):
            (self.ready / name).write_text("test")
        self.archive = self.output / "peck-0.1.3-source.tar.gz"
        self.package()

    def package(self, extra=None):
        info = {"CFBundleShortVersionString": "0.1.3", "CFBundleVersion": "4"}
        files = {"peck/macos/Info.plist": plistlib.dumps(info), "peck/scripts/homebrew-build.sh": b"",
                 "peck/.cargo/config.toml": b"[env]\n",
                 "peck-core/Cargo.toml": b"", "peck/Cargo.lock": b"", "peck/LICENSE": b"",
                 "peck-core/LICENSE": b""}
        if extra:
            files[extra] = b"private"
        with tarfile.open(self.archive, "w:gz") as archive:
            for name, data in files.items():
                entry = tarfile.TarInfo("peck-0.1.3/" + name)
                entry.size = len(data)
                archive.addfile(entry, io.BytesIO(data))
        self.digest = hashlib.sha256(self.archive.read_bytes()).hexdigest()
        self.cask = self.ready / "Casks/peck.rb"
        self.cask.write_text('  version "0.1.3"\n  sha256 "' + self.digest + '"\n'
                             '  url "https://github.com/sayinkoAI/homebrew-tap/releases/download/'
                             'v#{version}/peck-#{version}-source.tar.gz"\n')

    def stage(self, preview=False):
        publisher.stage(self.output, self.record["source_id"], self.digest, preview)

    def stage_only(self):
        with patch.object(publisher.time, "sleep", side_effect=InterruptedError), self.assertRaises(InterruptedError):
            self.stage()
        git("fetch", "--quiet", "--tags", "origin")
        self.assertEqual(git("rev-parse", "origin/main"), self.start)
        self.assertEqual(git("rev-parse", "v0.1.3"), git("rev-parse", "HEAD"))

    def test_preview_and_rejected_inputs_never_push(self):
        self.stage(preview=True)
        self.archive.write_bytes(b"corrupt")
        with self.assertRaisesRegex(ValueError, "checksum"):
            self.stage()
        for path in ("peck/.git/config", "peck/../key", "peck/build/secret.rs", "peck/key.pem",
                     "peck/.cargo/credentials.toml"):
            self.package(path)
            with self.assertRaises(ValueError):
                self.stage()
        self.assertEqual(git("ls-remote", "--tags", "origin"), "")
        self.assertEqual(git("rev-parse", "HEAD"), self.start)

    def test_failed_upload_can_resume_without_retagging(self):
        self.stage_only()
        tagged = git("rev-parse", "HEAD")
        with patch.object(publisher, "ensure_asset", side_effect=OSError), self.assertRaises(OSError):
            publisher.publish("v0.1.3")
        self.assertEqual(git("rev-parse", "origin/main"), self.start)
        git("switch", "--quiet", "--detach", "origin/main")
        self.stage_only_retry()
        self.assertEqual(git("rev-parse", "v0.1.3"), tagged)
        git("switch", "--quiet", "--detach", "v0.1.3")
        with patch.object(publisher, "ensure_asset") as asset:
            publisher.publish("v0.1.3")
            publisher.publish("v0.1.3")
            asset.assert_called_once()
        self.assertEqual(git("rev-parse", "origin/main"), git("rev-parse", "v0.1.3^"))
        self.assertNotIn(self.archive.name, git("ls-tree", "--name-only", "origin/main"))
        self.assertEqual(git("show", "origin/main:Casks/peck.rb"), self.cask.read_text().strip())

    def stage_only_retry(self):
        with patch.object(publisher.time, "sleep", side_effect=InterruptedError), self.assertRaises(InterruptedError):
            self.stage()
        self.assertEqual(git("rev-parse", "HEAD"), self.start)

    def test_conflicting_tag_is_never_replaced(self):
        self.stage_only()
        git("switch", "--quiet", "--detach", "origin/main")
        self.record["source_id"] = "b" * 64
        (self.ready / publisher.RECORD).write_text(json.dumps(self.record))
        with self.assertRaisesRegex(ValueError, "different release"):
            self.stage()

    def test_draft_and_public_download_verification(self):
        operations = []
        asset = {"name": self.archive.name, "digest": "sha256:" + self.digest}
        draft = {"isDraft": True, "isPrerelease": False, "assets": []}

        def gh(action, *args):
            operations.append(action)
            if action == "view":
                if "create" not in operations:
                    raise subprocess.CalledProcessError(1, "gh", stderr="release not found")
                return json.dumps(draft)
            if action == "upload":
                draft["assets"].append(asset)
            if action == "edit":
                draft["isDraft"] = False

        def ensure(data):
            with patch.object(publisher, "gh", gh), patch.object(publisher.urllib.request, "urlopen",
                                                               return_value=io.BytesIO(data)):
                publisher.ensure_asset("v0.1.3", self.archive, self.digest)

        ensure(self.archive.read_bytes())
        ensure(self.archive.read_bytes())
        self.assertEqual([op for op in operations if op != "view"], ["create", "upload", "edit"])
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            ensure(b"bad download")
        asset["digest"] = "sha256:bad"
        with self.assertRaisesRegex(ValueError, "asset conflict"):
            ensure(self.archive.read_bytes())

    def test_unknown_api_error_does_not_create_a_release(self):
        failure = subprocess.CalledProcessError(1, "gh", stderr="network error")
        with patch.object(publisher, "gh", side_effect=failure) as gh, self.assertRaises(type(failure)):
            publisher.ensure_asset("v0.1.3", self.archive, self.digest)
        gh.assert_called_once()


if __name__ == "__main__":
    unittest.main()
