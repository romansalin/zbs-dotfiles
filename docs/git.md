# Git in zbs

[User guide](guide.md) · [Cheatsheet](keys.html)

## Make a small change

Use the `git` component in a new Zsh tab. This example starts from `main`
and creates `fix/login`. Substitute your project's branch names.

### Prepare the branch

1. In the project directory, run `gs`. Stop if the working tree has changes.
2. Run `gco main` to switch branches, then `gpl` to pull the latest commits.
   If the pull stops, [compare the branches](#if-the-pull-stops) before continuing.
3. Run `gnb fix/login` to create the branch. Make your changes.

### Select the changes for the commit

Run `gd` to review unstaged changes to tracked files. Choose how to stage the fix.

- **Whole files.** Run `gadd`. Press **Tab** to mark each file, then **Enter**
  to stage the selection. Press **Esc** to cancel.
- **Part of a file.** If the fix and a debug statement share a file, run
  `gap -- PATH` with the file's path. Review each change before accepting it.

Run `gds` to review exactly what will go into the commit. Check for passwords,
tokens and private keys. Run `git diff --cached --check`. If Git reports
errors, correct the files, stage the fixes and review the staged diff again.

| Command | Effect |
| --- | --- |
| `gap` | Stage part of a change. |
| `ga` | Stage all changes and all new files that Git does not ignore. |
| `guns PATH` | Unstage one file. Git keeps your changes in the working tree. |
| `guns` | Unstage all files. Git keeps your changes in the working tree. |

### Make the commit

1. Enter `gcm "Fix login"` with the correct message for your change.
2. Enter `gl -3` to see the last three commits.
3. If you want to publish the branch, enter `gps`.

With the zbs settings, Git sets the upstream branch on the first push of a new
branch.

### If the pull stops

The command `gpl` permits only a fast-forward.
If each branch has new commits, Git stops the pull.

1. Enter `gf` to get the remote changes.
2. Enter `git log --left-right --oneline 'HEAD...@{upstream}'`.
3. Compare the local commits (`<`) with the upstream commits (`>`).

For a shared branch, use the procedure for your project.
To rebase only your local, unpublished commits, enter `gplr`.

If a conflict stops the rebase, review each resolution. Git can reuse a
previous resolution through `rerere`.

1. Enter `gs` to identify the files with conflicts.
2. Correct each conflict.
3. Examine each correction.
4. Enter `git add -- PATH` with the path of each corrected file.
5. Enter `grc` to continue the rebase.

To cancel the rebase, enter `gra`.

## Other Git shortcuts

Run `zbs keys` and select **Git** for the full [cheatsheet](keys.html).
You can also [search for Git shortcuts online](https://romansalin.github.io/zbs-dotfiles/?category=Git).

| Command | Function |
| --- | --- |
| `gl` | Show the commit history. |
| `grb` | Show a maximum of 15 local branches in commit date order. |
| `gco` | Select a local branch. Git changes to the selected branch. |
| `glog` | Find a commit by its message. The preview shows the changes. |
| `gdiff` | Show staged and unstaged changes for one file. |
| `gst` | Save changes to tracked files in a stash. |
| `gstash` | Examine a stash. |
| `gpr` | Select an open pull request in GitHub CLI. |
| `lg` | Open LazyGit. Press **?** for commands. Press **q** to exit. |
