# Sayinko Homebrew Tap

Official [Homebrew](https://brew.sh/) tap for [Sayinko](https://sayinko.ai) macOS apps and tools.

## Packages

### Tandem

Lets Skydive (the computer-use agent in the ChatGPT Mac app) quit while a build, video, or app runs, then reopens it with a note when done.

```sh
brew install sayinkoAI/tap/tandem
tandem
```

- Repository & docs: [sayinkoAI/Tandem](https://github.com/sayinkoAI/Tandem)
- Formula: [`Formula/tandem.rb`](Formula/tandem.rb)

### Peck

Mark part of a window, then paste an image or verified text into a chat or editor. Builds locally from source on macOS 14+.

```sh
brew install --cask sayinkoAI/tap/peck
open -a Peck
```

- Setup, signing, and build details: [`docs/peck.md`](docs/peck.md)
- Cask: [`Casks/peck.rb`](Casks/peck.rb)

## Updating

```sh
brew update
brew upgrade sayinkoAI/tap/tandem
brew upgrade --cask sayinkoAI/tap/peck
```

---

Made by [Sayinko](https://sayinko.ai).
