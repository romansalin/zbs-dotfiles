#!/bin/bash
# GitHub-hosted Intel test tools only. Keep Neovim next to its runtime files.
set -euo pipefail
[[ ${GITHUB_ACTIONS:-} == true && ${RUNNER_ENVIRONMENT:-} == github-hosted &&
   $(uname -sm) == "Darwin x86_64" ]] || exit 1
root=$(mktemp -d "$RUNNER_TEMP/zbs-tools.XXXXXXXX")
while read -r tool digest asset; do
  echo "Preparing $tool from $asset"
  dir="$root/$tool"
  mkdir "$dir"
  curl --fail --location --silent --show-error --retry 3 --max-time 120 \
    --proto '=https' "https://github.com/$asset" -o "$dir/archive.tar.gz"
  (cd "$dir" && printf '%s  archive.tar.gz\n' "$digest" | shasum -a 256 -c -)
  tar -xzf "$dir/archive.tar.gz" -C "$dir"
  binary=$(find "$dir" -type f -name "$tool" -print)
  [[ -x "$binary" ]] || { echo "Missing executable: $tool" >&2; exit 1; }
  dirname "$binary" >> "$GITHUB_PATH"
done < scripts/intel-tools.txt
