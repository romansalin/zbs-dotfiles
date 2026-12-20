# In pickers, cancel before executing a Git action. Keep paths NUL-delimited.
groot() {
  local root
  root=$(git rev-parse --show-toplevel) || return
  builtin cd -- "$root"
}

gco() {
  if (( $# )); then
    git switch "$@"
    return
  fi
  git rev-parse --git-dir >/dev/null || return
  local branch
  branch=$(git for-each-ref --sort=-committerdate --format='%(refname:lstrip=2)' refs/heads/ |
    fzf --no-multi --prompt='Branch > ' --preview='git --no-pager log --color=always --oneline -12 refs/heads/{} --') || return
  [[ -n $branch ]] && git switch -- "$branch"
}

glog() {
  git rev-parse --git-dir >/dev/null || return
  setopt localoptions extendedglob
  local row
  row=$(git log --color=always --format='%h %C(auto)%d%Creset %s %C(blue)%ar%Creset' "$@" |
    fzf --ansi --no-multi --prompt='Commit > ' --preview='git --no-pager show --no-ext-diff --stat --patch {1} -- | delta --paging=never --width="$FZF_PREVIEW_COLUMNS"') || return
  [[ ${row%% *} == [0-9a-f]## ]] && git show "${row%% *}" --
}

gadd() {
  local root
  root=$(git rev-parse --show-toplevel) || return
  (
    builtin cd -- "$root" || exit 1
    local -a chosen
    local file
    while IFS= read -r -d '' file; do
      chosen+=("$file")
    done < <(git ls-files --modified --others --exclude-standard --deduplicate -z |
      fzf --read0 --print0 --multi --prompt='Stage > ' --header='Tab: select   Enter: stage   Esc: cancel' \
        --preview='if git --literal-pathspecs ls-files --error-unmatch -- {} >/dev/null 2>&1; then git --literal-pathspecs diff --no-ext-diff --color=always -- {}; elif test -f {} && ! test -L {}; then bat --color=always --paging=never --line-range=:150 -- {}; fi')
    (( ${#chosen} )) || exit 1
    git --literal-pathspecs add -- "${chosen[@]}"
  )
}

gdiff() {
  local root file
  root=$(git rev-parse --show-toplevel) || return
  (
    builtin cd -- "$root" || exit 1
    IFS= read -r -d '' file < <(
      { git diff --name-only --no-renames -z; git diff --cached --name-only --no-renames -z; } |
        perl -0ne 'print unless $seen{$_}++' | fzf --read0 --print0 --no-multi --prompt='Diff > ' \
        --preview='for mode in unstaged staged; do echo "$mode"; opt=""; if test "$mode" = staged; then opt="--cached"; fi; git --literal-pathspecs diff $opt --no-ext-diff -- {} | delta --paging=never --width="$FZF_PREVIEW_COLUMNS"; done') || exit 1
    git --literal-pathspecs diff -- "$file"
    git --literal-pathspecs diff --cached -- "$file"
  )
}

gstash() {
  local rows row
  rows=$(git stash list --format='%gd %s') || return
  [[ -n $rows ]] || { print 'No stashes'; return 0; }
  row=$(print -r -- "$rows" |
    fzf --no-multi --prompt='Stash > ' --preview='git --no-pager stash show -p --color=always {1}') || return
  [[ -n $row ]] && git stash show -p "${row%% *}"
}

gpr() {
  local rows row
  rows=$(gh pr list --limit 100 --json number,title,headRefName --jq '.[] | [.number,.headRefName,.title] | @tsv') || return
  [[ -n $rows ]] || { print 'No open pull requests'; return 0; }
  row=$(print -r -- "$rows" | fzf --no-multi --prompt='Pull request > ') || return
  gh pr view "${row%%$'\t'*}"
}
