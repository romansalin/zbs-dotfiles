# Only run in the private repository created by zbs check.
[[ "$PWD" == */zbs.*/demo && "$HOME" == "${PWD:h}/home" && -d .git ]] || return 1
set -e
[[ $(git branch --show-current) == main ]]
[[ $(git config --get core.pager) == delta ]]
[[ $(git config --get pull.ff) == only ]]
[[ $(bindkey "^R") == *atuin-search* && $(bindkey "^T") == *fzf-file-widget* ]]
[[ $(bindkey "^[[A") == *up-line-or-beginning-search && $(bindkey "^[[B") == *down-line-or-beginning-search ]]
[[ $(bindkey "^[OA") == *up-line-or-beginning-search && $(bindkey "^[OB") == *down-line-or-beginning-search ]]
[[ $(bindkey "^[[1;3D") == *zbs-backward-word && $(bindkey "^[[1;3C") == *zbs-forward-word ]]
[[ $(bindkey "^[b") == *zbs-backward-word && $(bindkey "^[f") == *zbs-forward-word ]]
[[ $(bindkey "^[[Z") == *reverse-menu-complete && $(bindkey "^X^E") == *edit-command-line ]]
[[ ${_comps[zbs]} == _zbs ]]
[[ $(bindkey "^A") == *beginning-of-line && $(bindkey "^E") == *end-of-line ]]
[[ $(bindkey "^[^?") == *backward-kill-word ]]
[[ $(bindkey "^U") == *kill-whole-line && $(bindkey "^Y") == *yank ]]
[[ $PROMPT == *starship* ]]
whence -w gl gs gco glog gadd gstash gpr gdiff groot

print seed > main.txt
ga
gcm "Seed" >/dev/null
gnb topic
print next >> main.txt
mkdir sub
print one > 'sub/two [1].txt'
print two > 'sub/two 1.txt'
cd sub
FZF_DEFAULT_OPTS="--filter=[1]" gadd
groot
[[ $(git diff --cached --name-only) == 'sub/two [1].txt' ]]
git add 'sub/two 1.txt'
(cd sub && guns 'two [1].txt' >/dev/null)
[[ $(git diff --cached --name-only) == 'sub/two 1.txt' ]]
guns 'sub/two 1.txt' >/dev/null
if FZF_DEFAULT_OPTS="--filter=no-such-file" gadd; then return 1; fi
git diff --cached --quiet
[[ $(FZF_DEFAULT_OPTS="--filter=main" gdiff) == *next* ]]
ga
guns >/dev/null
git diff --cached --quiet
[[ $(gd) == *next* && -f 'sub/two [1].txt' ]]
ga
gcm "Second" >/dev/null
[[ $(gl -1) == *Second* ]]
[[ $(FZF_DEFAULT_OPTS="--filter=Second" glog) == *Second* ]]
gco -
FZF_DEFAULT_OPTS='--filter=topic' gco
[[ $(git branch --show-current) == topic ]]
print wip >> main.txt
gst -m draft >/dev/null
[[ $(FZF_DEFAULT_OPTS="--filter=draft" gstash) == *wip* ]]
gsp >/dev/null
[[ $(gd) == *wip* ]]

# Stage the fix and leave the debug line unstaged, as in the skill example.
print -l original {1..10} > app.py
git add -- app.py
git commit -qm "Seed staging example" -- app.py
print -l fix {1..10} debug > app.py

printf 'y\nn\n' | gap -- app.py >/dev/null

[[ $(gds -- app.py) == *+fix* && $(gd -- app.py) == *+debug* ]]
[[ $(git show :app.py) != *debug* ]]
