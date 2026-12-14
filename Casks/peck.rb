cask "peck" do
  version "0.1.5"
  sha256 "7d787cc88a7ee86953ea7b25cb05be8a84ecfff7240db3943c017ff07f1438f0"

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
