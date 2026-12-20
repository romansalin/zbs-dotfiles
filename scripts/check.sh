#!/bin/bash
# Render into an isolated home. Never apply CI test data to the caller's HOME.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd -P)
cd "$root"
PYTHONPATH=src python3 -B -c 'from zbs.components import check_exports; from zbs.workspace import Workspace; check_exports(Workspace.locate())'
tmp=$(mktemp -d "${TMPDIR:-/tmp}/zbs.XXXXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
export HOME="$tmp/home"
mkdir -p "$HOME"
for name in "${!GIT_@}" "${!XDG_@}" "${!CHEZMOI_@}"; do
  if [[ -n "$name" ]]; then unset "$name"; fi
done
unset ZDOTDIR
export GIT_CONFIG_NOSYSTEM=1
cm=(chezmoi --source "$root" --destination "$HOME" --persistent-state "$tmp/state.boltdb")
"${cm[@]}" managed -i files,symlinks > "$tmp/managed"
diff -u scripts/managed.txt "$tmp/managed"
"${cm[@]}" apply --include=files,dirs,symlinks
"${cm[@]}" verify
cmp dot_config/git/ignore "$HOME/.config/git/ignore"
skill="$HOME/.agents/skills/mac-dotfiles"
link="$HOME/.claude/skills/mac-dotfiles"
[[ -d "$skill" && ! -L "$skill" && -L "$link" && "$link" -ef "$skill" ]]
[[ -f "$link/SKILL.md" && -f "$skill/agents/openai.yaml" ]]
for file in "$HOME/.zshrc" "$HOME/.zprofile" "$HOME"/.config/zsh/*.zsh; do
  zsh -n "$file"
done
if git config --file "$HOME/.config/git/config" --includes --name-only \
    --get-regexp '^user\.(name|email)$' >/dev/null; then
  echo 'Personal identity leaked into render.' >&2
  exit 1
else
  # Git returns 1 for no matching keys.
  [[ $? == 1 ]] || exit 1
fi
echo "OK · clean home, managed paths, Zsh syntax, Git includes"
if [[ ${1:-} == --render ]]; then exit 0; fi

python3 scripts/verify.py "$HOME"
cd "$tmp"
git init -q demo
cd demo
git config user.name 'zbs CI'
git config user.email 'ci@example.invalid'
export TERM=xterm-256color TERM_PROGRAM=zbs-test GIT_PAGER=cat
unset LC_TERMINAL
# shellcheck disable=SC2016
python3 -c '
import os, pty, sys
if not os.isatty(0):
    master, slave = pty.openpty()
    os.dup2(slave, 0)
    os.set_inheritable(master, True)
os.execvp("zsh", ["zsh", "-ic", *sys.argv[1:]])
' '
  set -e
  [[ $(git branch --show-current) == main ]]
  [[ $(git config --get core.pager) == delta ]]
  [[ $(git config --get pull.ff) == only ]]
  [[ $(bindkey "^R") == *atuin-search* && $(bindkey "^T") == *fzf-file-widget* ]]
  [[ $(bindkey "^[[A") != *atuin* ]]
  [[ $PROMPT == *starship* ]]
  whence -w gl gs gco glog gadd gstash gpr gdiff groot
  source "$1/scripts/test-git.zsh"
' zbs "$root"
echo 'OK · interactive shell, Git aliases, fzf selection and cancellation'
