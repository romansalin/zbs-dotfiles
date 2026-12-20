# Interactive shell defaults.
export PROJECTS="$HOME/Developer"
if [[ -z $EDITOR ]]; then
  if (( $+commands[nvim] )); then export EDITOR=nvim; else export EDITOR=vi; fi
fi
export VISUAL="${VISUAL:-$EDITOR}"

# Keep inherited paths unique. Homebrew rustup is keg-only.
typeset -U path PATH
if [[ -d "${HOMEBREW_PREFIX:-/opt/homebrew}/opt/rustup/bin" ]]; then
  path+=("${HOMEBREW_PREFIX:-/opt/homebrew}/opt/rustup/bin")
fi
[[ -d "$HOME/.cargo/bin" ]] && path+=("$HOME/.cargo/bin")
# path=("$HOME/.local/bin" "$HOME/Developer/scripts" $path)

export FZF_DEFAULT_OPTS='--height=45% --layout=reverse --border --color=bg+:#313244,bg:#1e1e2e,fg:#cdd6f4,hl:#f38ba8,pointer:#cba6f7,prompt:#89b4fa,info:#a6e3a1'
