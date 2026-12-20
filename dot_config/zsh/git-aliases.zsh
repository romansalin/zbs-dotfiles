# Keep argument handling in Git. Interactive pickers live in git-functions.zsh.
alias g=git

# Inspect a checkout.
alias gs='git st' gd='git d' gsh='git show'
alias gds='git dc' gdc='git dc'
alias gl='git l' glg='git l' grb='git recent-branches'

# Prepare and record changes.
alias ga='git a --all' gap='git a --patch' guns='git unstage'
alias gci='git ci' gcm='git c' gcim='git c'
alias gst='git ss' gstl='git sl' gsa='git sa' gsp='git stash pop'

# Work with branches and tags.
alias gb='git b' gnb='git nb' gt='git t' gcp='git cp'
alias gm='git merge' gms='git merge --squash'
alias gr='git rebase' gbi='git rebase --interactive'
alias grc='git rc' ggrc='git rc' gra='git rebase --abort'

# Synchronize with remotes.
alias grv='git r' gf='git fetch' gfa='git fetch --all' gfp='git fetch --prune'
alias gpl='git pl' gplr='git pl --rebase'
alias gps='git ps' gpsh='git ps --set-upstream origin HEAD'
