# Search by the text before the cursor in both terminal cursor modes.
autoload -Uz up-line-or-beginning-search down-line-or-beginning-search
zle -N up-line-or-beginning-search
zle -N down-line-or-beginning-search
bindkey '^[[A' up-line-or-beginning-search
bindkey '^[[B' down-line-or-beginning-search
bindkey '^[OA' up-line-or-beginning-search
bindkey '^[OB' down-line-or-beginning-search

# Stop at path separators without changing word deletion or completion.
_zbs_path_word() {
  local WORDCHARS=${WORDCHARS//\//}
  zle "${WIDGET#zbs-}"
}
zle -N zbs-backward-word _zbs_path_word
zle -N zbs-forward-word _zbs_path_word
bindkey '^[b' zbs-backward-word
bindkey '^[f' zbs-forward-word
bindkey '^[[1;3D' zbs-backward-word
bindkey '^[[1;3C' zbs-forward-word

autoload -Uz edit-command-line
zle -N edit-command-line
bindkey '^X^E' edit-command-line
bindkey '^[[Z' reverse-menu-complete

_zbs() {
  local -a actions options groups
  local profile=$HOME/.config/zbs/components
  local -i start=2
  if (( CURRENT > 2 )) && [[ $words[2] == --source ]]; then
    if (( CURRENT == 3 )); then
      _directories
      return
    fi
    start=4
  fi
  local action=$words[start]
  if (( CURRENT == start )); then
    actions=(
      'menu:Open the main menu' 'keys:Open the cheatsheet' 'insights:Find shortcut suggestions'
      'cleanup:Review caches and old backups'
      'status:Show local settings' 'diff:Preview differences' 'sync:Synchronize settings'
      'edit:Edit configuration' 'local:Create and print the personal settings path'
      'theme:Choose application colors'
      'onboard:Discover tools' 'setup:Choose components' 'plan:Preview installation'
      'apply:Install selected components' 'extensions:Install VS Code extensions'
      'backups:List backups' 'restore:Restore a backup' 'undo:Undo the last operation'
      'recover:Resolve an interrupted operation' 'update:Update zbs'
      'bench:Measure shell and CLI startup'
      'doctor:Check installed tools' 'audit:Run security checks' 'check:Test the checkout'
    )
    if [[ $PREFIX == -* ]]; then
      compadd -- --help --version --source
    else
      _describe 'zbs command' actions
    fi
    return
  fi
  case $words[CURRENT-1] in
    --exclude) compadd -- iterm starship nvim vscode zbs; return ;;
    --channel) compadd -- stable main; return ;;
    --components)
      [[ $PREFIX == all,* ]] && return 1
      groups=(shell git security vscode nvim containers web python go rust cpp ruby ios
              android jvm flutter dotnet php devops elixir lua zig ai)
      [[ $PREFIX == *,* ]] || groups+=(all)
      _values -s , 'component' "${groups[@]}"
      return ;;
    --restore-removed|--days|--runs) return 1 ;;
  esac
  case $action in
    sync|edit|diff)
      [[ $words[start+1] == --private ]] && (( start++ ))
      if [[ $PREFIX != -* ]] && (( CURRENT == start + 1 )); then
        groups=(shell git vscode nvim ai)
        if [[ -f $profile && -r $profile ]]; then
          local -a enabled
          enabled=("${(@s:,:)$(<"$profile")}")
          groups=("${(@)groups:*enabled}")
        fi
        if [[ $action == edit && ${groups[(Ie)shell]} != 0 ]]; then
          groups+=(atuin starship packages)
          (( ${groups[(Ie)vscode]} )) && groups+=(extensions)
        fi
        compadd -- "${groups[@]}"
        return
      fi
      [[ $action == diff ]] && options+=(--private) ;;
    theme)
      if [[ $PREFIX != -* && CURRENT -eq start+1 ]]; then
        compadd -- mocha macchiato frappe latte
        return
      fi
      options=(--preview --exclude) ;;
    plan|apply) options=(--components --select --diff --restore-removed) ;;
    extensions) options=(--components --select) ;;
    setup) options=(--diff --restore-removed) ;;
    update) options=(--check --diff --channel --rollback) ;;
    insights) options=(--days --compare --json) ;;
    audit) options=(--json --secrets) ;;
    cleanup) options=(--scan --projects --docker) ;;
    onboard) options=(--scan) ;;
    status) options=(--json) ;;
    backups) options=(--verify) ;;
    restore|undo) options=(--diff) ;;
    recover) options=(--resume --rollback --dismiss) ;;
    bench) options=(--runs --no-save) ;;
    doctor) options=(--deep) ;;
    check) options=(--render) ;;
  esac
  compadd -- --help "${(@)options:|words}"
}
compdef _zbs zbs
