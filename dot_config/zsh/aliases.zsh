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

zbs() {
  local root
  root=$(chezmoi source-path) || return
  "$root/install.sh" "$@"
}
alias macdev=zbs
