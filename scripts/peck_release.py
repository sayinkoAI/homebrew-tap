#!/usr/bin/env python3
"""Transfer a tested Peck archive by tag, then publish it before advancing main."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import plistlib
import re
import shutil
import subprocess
import tarfile
import tempfile
import time
import urllib.request

REPO = "sayinkoAI/homebrew-tap"
RECORD = "peck-release.json"
PUBLIC = ("Casks/peck.rb", "README.md", "LICENSE", RECORD)
SEMVER = r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def validate_record(record):
    require(set(record) == {"version", "build", "source_id"}, "Unexpected release metadata")
    require(re.fullmatch(SEMVER, record["version"]), "Invalid version")
    require(type(record["build"]) is int and record["build"] > 0, "Invalid build number")
    require(re.fullmatch("[a-f0-9]{64}", record["source_id"]), "Invalid source identifier")


def check_next(current, previous):
    major, minor, patch = map(int, previous["version"].split("."))
    require(current["version"] == f"{major}.{minor}.{patch + 1}", "Expected the next patch")
    require(current["build"] == previous["build"] + 1, "Expected the next build")
    require(current["source_id"] != previous["source_id"], "Source already published")


def verify(folder, tap, record):
    """Inspect data without extracting or running anything from the source archive."""
    validate_record(record)
    version = record["version"]
    archive = folder / f"peck-{version}-source.tar.gz"
    for item in [archive, *(tap / name for name in PUBLIC)]:
        require(item.is_file() and item.resolve() == item.absolute(), f"Missing or linked file: {item}")
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    cask = (tap / "Casks/peck.rb").read_text().splitlines()
    require(f'  version "{version}"' in cask and f'  sha256 "{digest}"' in cask,
            "Cask version or checksum does not match the archive")
    require('  url "https://github.com/' + REPO +
            '/releases/download/v#{version}/peck-#{version}-source.tar.gz"' in cask,
            "Unexpected download URL")
    seen = set()
    with tarfile.open(archive, "r:gz") as source:
        for item in source:
            path = PurePosixPath(item.name)
            parts = path.parts
            require(item.isfile() and len(parts) >= 3 and parts[0] == f"peck-{version}"
                    and parts[1] in ("peck", "peck-core") and path.as_posix() == item.name,
                    f"Unexpected archive member: {item.name}")
            name = "/".join(parts[1:])
            require(name not in seen and not ({"..", "build", "target", "Bundles"} & set(parts))
                    and (name == "peck/.cargo/config.toml" or not any(p.startswith(".") for p in parts)),
                    f"Unsafe or duplicate path: {name}")
            require(name == "peck/.cargo/config.toml" or path.name in ("Cargo.lock", "Cargo.toml", "LICENSE")
                    or path.suffix in (".rs", ".md", ".sh", ".py", ".h", ".m", ".plist", ".svg", ".yaml"),
                    f"Unexpected source file: {name}")
            seen.add(name)
            if name == "peck/macos/Info.plist":
                info = plistlib.loads(source.extractfile(item).read())
                require(info["CFBundleShortVersionString"] == version
                        and info["CFBundleVersion"] == str(record["build"]), "Bundle version mismatch")
    require({"peck/macos/Info.plist", "peck/scripts/homebrew-build.sh", "peck-core/Cargo.toml",
             "peck/Cargo.lock", "peck/LICENSE", "peck-core/LICENSE"} <= seen, "Incomplete source archive")
    return archive, digest


def commit(message, files):
    git("add", "--", *files)
    git("-c", "user.name=github-actions[bot]", "-c",
        "user.email=41898282+github-actions[bot]@users.noreply.github.com", "commit", "-m", message)


def stage(folder, source_id, expected_digest, preview=False):
    """Only push an immutable version tag. Consumers still see the previous main."""
    folder = folder.resolve()
    tap = folder / "homebrew-tap"
    record = json.loads((tap / RECORD).read_text())
    archive, digest = verify(folder, tap, record)
    require(record["source_id"] == source_id and digest == expected_digest, "Unexpected build artifact")
    tag = "v" + record["version"]
    require(not git("status", "--porcelain"), "Expected a clean tap checkout")
    current = json.loads(Path(RECORD).read_text())
    if current == record:
        print(f"{tag} is already published.")
        return
    check_next(record, current)
    if preview:
        print(f"Verified {tag} and {archive.name}, no push requested.")
        return
    git("fetch", "origin", "main", "--tags")
    require(git("rev-parse", "HEAD") == git("rev-parse", "origin/main"), "Tap changed. Re-run the build.")
    if git("tag", "--list", tag):
        require(json.loads(git("show", f"{tag}:{RECORD}")) == record,
                "Tag already belongs to a different release. Check the tap workflow.")
        blob = subprocess.check_output(["git", "show", f"{tag}:{archive.name}"])
        require(hashlib.sha256(blob).hexdigest() == digest, "Existing tag has a different checksum")
        print(f"Reusing existing {tag}. Re-run its tap workflow if publication previously failed.")
    else:
        for name in PUBLIC:
            shutil.copyfile(tap / name, name)
        commit(f"Update Peck to {record['version']}", PUBLIC)
        # The tag holds the source asset. Its parent is the exact cask commit
        # the tap can fast-forward to after the release download is verified.
        shutil.copyfile(archive, archive.name)
        commit(f"Stage source for Peck {record['version']}", [archive.name])
        git("push", "--no-follow-tags", "origin", f"HEAD:refs/tags/{tag}")
    for _ in range(60):
        git("fetch", "--quiet", "origin", "main")
        if json.loads(git("show", f"origin/main:{RECORD}")) == record:
            print(f"Tap confirmed publication of {tag}.")
            return
        time.sleep(5)
    raise RuntimeError(f"Check the {tag} release run in {REPO}. The tag was not overwritten.")


def gh(*args):
    return subprocess.check_output(["gh", "release", *args, "--repo", REPO], text=True,
                                   stderr=subprocess.PIPE).strip()


def ensure_asset(tag, archive, digest):
    # A retry may find a draft with no asset, an uploaded draft or a live release.
    def details():
        return json.loads(gh("view", tag, "--json", "isDraft,isPrerelease,assets"))

    try:
        release = details()
    except subprocess.CalledProcessError as exc:
        # An authorization or transport error does not establish that a tag is unused.
        if (exc.stderr or "").strip() != "release not found":
            raise
        notes = ("Install with `brew install --cask sayinkoai/tap/peck` or quit Peck and run "
                 "`brew upgrade --cask peck`.\n\n"
                 f"[Setup and permissions](https://github.com/{REPO}#readme)\n\n"
                 f"Source archive SHA-256 `{digest}`")
        gh("create", tag, "--verify-tag", "--draft", "--title", f"Peck {tag[1:]} for macOS",
           "--notes", notes)
        release = details()
    require(not release["isPrerelease"], "Refusing to promote a prerelease")
    if not release["assets"] and release["isDraft"]:
        gh("upload", tag, str(archive))
        release = details()
    assets = release["assets"]
    require(len(assets) == 1 and assets[0]["name"] == archive.name
            and assets[0]["digest"] == f"sha256:{digest}", "Release asset conflict. No overwrite allowed.")
    if release["isDraft"]:
        gh("edit", tag, "--draft=false")
    url = f"https://github.com/{REPO}/releases/download/{tag}/{archive.name}"
    for attempt in range(5):
        try:
            with urllib.request.urlopen(url, timeout=30) as response:
                require(hashlib.sha256(response.read()).hexdigest() == digest,
                        "Public download checksum mismatch")
            return
        except OSError:
            if attempt == 4:
                raise
            time.sleep(5)


def publish(tag):
    record = json.loads(Path(RECORD).read_text())
    archive, digest = verify(Path.cwd(), Path.cwd(), record)
    require(tag == "v" + record["version"], "Tag does not match the release")
    require(git("rev-parse", "HEAD") == git("rev-parse", f"refs/tags/{tag}^{{commit}}"),
            "Unexpected tag commit")
    require(git("diff", "--name-only", "HEAD^", "HEAD") == archive.name, "Invalid asset commit")
    require(set(git("diff", "--name-only", "HEAD~2", "HEAD^").splitlines()) <= set(PUBLIC),
            "Unexpected changes in release commit")
    check_next(record, json.loads(git("show", f"HEAD~2:{RECORD}")))
    git("fetch", "origin", "main")
    if subprocess.run(["git", "merge-base", "--is-ancestor", "HEAD^", "origin/main"]).returncode == 0:
        print(f"{tag} was already promoted.")
        return
    require(git("rev-parse", "origin/main") == git("rev-parse", "HEAD~2"), "Tap main has moved")
    ensure_asset(tag, archive, digest)
    git("push", "--no-follow-tags", "origin", "HEAD^:refs/heads/main")
    print(f"Published {tag} and verified the public download.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("stage")
    prepare.add_argument("folder", type=Path)
    prepare.add_argument("source_id")
    prepare.add_argument("digest")
    prepare.add_argument("--preview", action="store_true")
    commands.add_parser("publish")
    args = parser.parse_args()
    if args.command == "stage":
        stage(args.folder, args.source_id, args.digest, args.preview)
    else:
        publish(os.environ["GITHUB_REF_NAME"])
