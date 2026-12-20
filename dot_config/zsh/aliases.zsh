if (( $+commands[eza] )); then
  alias ls='eza --icons=auto --group-directories-first'
  alias ll='eza -lah --git --icons=auto --group-directories-first'
  alias la='eza -a --icons=auto --group-directories-first'
  alias lt='eza --tree --level=2 --icons=auto'
fi
(( $+commands[lazygit] )) && alias lg=lazygit

alias dev='cd "$PROJECTS"'
alias personal='cd "$PROJECTS/personal"'
alias work='cd "$PROJECTS/work"'
alias ..='cd ..'
alias ...='cd ../..'

_zbs_edit() {
  if (( $+commands[code] )); then
    command code "$1"
  elif [[ -d "$1" ]]; then
    builtin cd -- "$1"
  else
    local -a editor
    editor=( "${(@Q)${(z)EDITOR}}" )
    "${editor[@]}" "$1"
  fi
}
alias zshconfig='_zbs_edit "$HOME/.config/zsh"'
alias zshenv='_zbs_edit "$HOME/.config/zsh/env.zsh"'
alias zshaliases='_zbs_edit "$HOME/.config/zsh/aliases.zsh"'
alias zshlocal='_zbs_edit "$HOME/.config/zsh/local.zsh"'
alias gitconfig='_zbs_edit "$HOME/.config/git"'
alias dotfiles='_zbs_edit "$(chezmoi source-path)"'
alias reload='exec zsh -l'

mkcd() {
  [[ $# == 1 && -n $1 ]] || { print -u2 'mkcd <directory>'; return 2; }
  mkdir -p -- "$1" && builtin cd -- "$1"
}

_zbs_insights_shell() {
  local expand_aliases=$options[aliases]
  emulate -L zsh
  setopt extendedglob
  # Compare locally. Only fixed names and capability flags cross into Python.
  local name key row expected word
  local -A configured git_aliases=(
    st status d diff dc 'diff --staged' a add ci commit c 'ci --message'
    sl 'stash list' pl pull ps push
  )
  local -A bindings=(
    gs 'git st' gd 'git d' gds 'git dc' gdc 'git dc' gsh 'git show'
    ga 'git a --all' gap 'git a --patch' gci 'git ci' gcm 'git c' gcim 'git c'
    gstl 'git sl' gsp 'git stash pop' gf 'git fetch' gfa 'git fetch --all'
    gfp 'git fetch --prune' gpl 'git pl' gplr 'git pl --rebase' gps 'git ps'
  )
  ZBS_INSIGHTS_SHELL=v3
  [[ $expand_aliases == on ]] || ZBS_INSIGHTS_SHELL+=' aliases-off'
  for name in rg fd uv docker; do
    if (( $+commands[$name] && ! $+functions[$name] && ! $+aliases[$name] && ! $+galiases[$name] )); then
      ZBS_INSIGHTS_SHELL+=" $name"
    fi
  done
  if [[ $expand_aliases == on ]]; then
    for name in dcup dcl pyt; do
      builtin whence -w "$name" >/dev/null || ZBS_INSIGHTS_SHELL+=" free-$name"
    done
    for name in '..' '...'; do
      (( $+aliases[cd] || $+galiases[cd] || $+functions[cd] || $+galiases[$name] )) && continue
      expected='cd ..'
      [[ $name == '...' ]] && expected='cd ../..'
      (( $+galiases[${expected#cd }] )) && continue
      [[ ${aliases[$name]-} == "$expected" ]] && ZBS_INSIGHTS_SHELL+=" $name"
    done
  fi
  if (( $+functions[__zoxide_z] && ! $+aliases[z] && ! $+galiases[z] )) &&
      [[ ${functions[z]-} == [[:space:]]#'__zoxide_z "$@"' ]]; then
    ZBS_INSIGHTS_SHELL+=" z"
  fi
  (( $+commands[git] && ! $+aliases[git] && ! $+galiases[git] && ! $+functions[git] )) || return 0
  for row in "${(@0)$(command git config -z --get-regexp '^alias\.(s|st|d|dc|a|ci|c|sl|pl|ps)$' 2>/dev/null)}"; do
    [[ $row == alias.*$'\n'* ]] || continue
    key=${${row%%$'\n'*}#alias.}
    configured[$key]=${row#*$'\n'}
  done
  for key in st d dc; do
    (( $+galiases[$key] )) && continue
    [[ ${configured[$key]-} == "${git_aliases[$key]}" ]] && ZBS_INSIGHTS_SHELL+=" git-$key"
  done
  if (( ! $+galiases[s] )) &&
      [[ ${configured[s]-} == status || ( ${configured[s]-} == st && ${configured[st]-} == status ) ]]; then
    ZBS_INSIGHTS_SHELL+=" git-s"
  fi
  # Only the argument-taking branch of gco is used for a switch tip.
  local switch_prefix=$'\tif (( $# ))\n\tthen\n\t\tgit switch "$@"\n\t\treturn\n\tfi\n'
  if (( $+functions[gco] && ! $+aliases[gco] && ! $+galiases[gco] )) &&
      [[ ${functions_source[gco]:A} == "${HOME:A}/.config/zsh/git-functions.zsh" &&
         ${functions[gco]} == "$switch_prefix"* ]]; then
    ZBS_INSIGHTS_SHELL+=" gco"
  fi
  [[ $expand_aliases == on ]] || return 0
  for name expected in "${(@kv)bindings}"; do
    [[ ${aliases[$name]-} == "$expected" ]] || continue
    # A global alias can replace any word after the command name.
    for word in $name ${=expected}; do
      (( $+galiases[$word] )) && continue 2
    done
    key=${${expected#git }%% *}
    if (( $+git_aliases[$key] )) && [[ ${configured[$key]-} != "${git_aliases[$key]}" ]]; then
      continue
    fi
    [[ $key != c || ${configured[ci]-} == commit ]] || continue
    ZBS_INSIGHTS_SHELL+=" $name"
  done
  return 0
}

zbs() {
  local root
  if [[ ${1:-} == onboard ]]; then
    # Discovery must not launch chezmoi to resolve a custom source.
    root=${XDG_DATA_HOME:-$HOME/.local/share}/chezmoi
    if [[ $root != /* || -n ${CHEZMOI_SOURCE_DIR:-} || -n ${CHEZMOI_CONFIG_FILE:-} ||
          -e ${XDG_CONFIG_HOME:-$HOME/.config}/chezmoi || -L $root || -L $root/install.sh ||
          ! -f $root/scripts/components.json || ! -f $root/src/zbs/onboarding.py ]]; then
      print -u2 'Run ./install.sh onboard from your trusted zbs checkout. Add --scan for discovery only.'
      return 1
    fi
  else
    root=$(chezmoi source-path) || return
  fi
  (( $# )) || set -- menu
  if (( ${@[(I)insights]} || ${@[(I)menu]} )); then
    local -x ZBS_INSIGHTS_SHELL=''
    _zbs_insights_shell
  fi
  "$root/install.sh" "$@"
}
alias macdev=zbs
