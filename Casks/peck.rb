cask "peck" do
  version "0.1.7"
  sha256 "e90fed1fd08f67b64930532b18b87df7f9afa207d35f366d20bb983f91353f64"

  url "https://github.com/sayinkoAI/homebrew-tap/releases/download/v#{version}/peck-#{version}-source.tar.gz"
  name "Peck"
  desc "Menu bar app for marking screen content and copying local references"
  homepage "https://github.com/sayinkoAI/homebrew-tap"

  depends_on formula: "rustup"
  depends_on macos: :sonoma

  app "peck-#{version}/peck/build/Peck.app"
  installer script: {
    executable: "peck-#{version}/peck/scripts/homebrew-build.sh",
    args:       ["#{HOMEBREW_PREFIX}/opt/rustup/bin", appdir.to_s],
    sudo:       false,
  }

  uninstall script: {
    executable: "peck-#{version}/peck/scripts/homebrew-build.sh",
    args:       ["--check-quit", appdir.to_s],
    sudo:       false,
  }

  zap trash: "~/Library/Caches/ai.sayinko.Peck/Homebrew"

  caveats <<~EOS
    Open Peck from Applications and enable Screen Recording for captures.
    Accessibility is optional for text. Keep Peck Local Signing in your
    login Keychain so future builds can use the same signing identity.
    Copy unfinished selections and quit Peck before upgrading.
  EOS
end
