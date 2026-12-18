# Peck for macOS

Mark part of a window, then paste an image or verified text into a chat or editor. Peck keeps captures on your Mac. An optional skill lets a local agent read a short `peck:` reference.

## Install

On macOS 14 or later with [Homebrew](https://brew.sh/) and Apple Command Line Tools, run

```sh
brew install --cask sayinkoai/tap/peck
open -a Peck
```

If you already installed Peck another way, copy any unfinished marks, quit the app and move the old copy out of Applications first. Keep it as a backup until you have tested the new version.

Homebrew checks the source archive's SHA-256 and builds Peck and peck-core locally. The first build downloads a minimal Rust toolchain through Homebrew's rustup and compiles the locked dependencies. Allow several minutes and a few gigabytes of free space. The build cache is in `~/Library/Caches/ai.sayinko.Peck/Homebrew`. Your default Rust toolchain stays unchanged.

The build creates or reuses **Peck Local Signing** in your login Keychain. The private key stays on this Mac. Keep it so updates can sign Peck with the same identity. This local build has no Apple notarization. It makes no changes to certificate trust or privacy settings.

During a build you started, macOS may ask whether `codesign` can use the **Peck Local Signing** key. **Allow Once** applies to this build. **Deny** cancels signing. Only approve a prompt you recognize. Peck never asks for a password in Terminal.

## First capture

1. Open **Applications → Peck** and follow the setup window to grant Screen Recording. For selected text, also enable **Accessibility** in Peck's Settings. macOS may call it **Device Control and Data Access**. Reopen Peck if prompted.
2. Press **⌘⇧E**, drag over something and paste with **⌘V**. Hold Option as you start dragging for a lasso. Press Escape to cancel.
3. New installs use **Automatic**. An upgrade keeps your saved choice. To change it, choose **Show Peck → Settings → Clipboard format**.

**Automatic** copies a clean crop for a box, plain text when Accessibility and on-device recognition agree, and an outlined image for a lasso or click. Multiple marks paste as one numbered image. Use **Show Peck → Automatic preview** to review the result or copy another available format once.

For short references, choose **Show Peck → Settings → Agent skill → Install via npx skills**. This optional step requires Node.js 22.20 or later and npx. Restart your agent, then choose **Clipboard format → Reference**. You can also choose **Text + paths** to paste selected text with local file paths.

Captures can contain sensitive text and images. Review them before sharing. The saved bundles are under `~/Library/Application Support/Peck/Bundles`.

## Update or remove

Copy any unfinished marks and quit Peck from the menu bar, then run

```sh
brew update
brew upgrade --cask peck
open -a Peck
```

Use the same macOS account for updates. Changing the signing key or switching from another build can require granting access again. macOS controls permissions and may ask again even when the key stays the same.

Quit Peck, then run `brew uninstall --cask peck` to remove the app. Add `--zap` to move its build cache to the Trash too. Both options preserve captures, settings, the signing key and any installed agent skill. To remove the skill, use **Remove** in Peck's Settings before uninstalling.

## Inspect the source

Each [release](https://github.com/sayinkoAI/homebrew-tap/releases) includes a versioned `peck-…-source.tar.gz` with both Rust projects and their MIT licenses. The [cask](Casks/peck.rb) pins the archive checksum. After extraction, run `cargo test --locked` in each project directory with stable Rust, or run `scripts/package.sh` from the extracted `peck/` directory to build the app yourself.
