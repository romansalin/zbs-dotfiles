# Git in ZBS

[User guide](guide.md) · [Cheatsheet](keys.html)

## Make a small change

This example uses `main` as the base branch and `fix/login` as the new branch.
If your project uses different branch names, change the names in the commands.

### Prepare the branch

1. In the project directory, enter `gs`.
2. If the working tree has changes, stop here.
3. Enter `gco main`.
4. Enter `gpl`.
5. If the pull stops, [examine the branch history](#if-the-pull-stops).
6. When the pull is complete, enter `gnb fix/login`.
7. Make the necessary changes to the files.

### Select the changes for the commit

1. Enter `gd` to see unstaged changes to tracked files.
2. Enter `gadd`.
3. Press **Tab** for each file that you want to stage.
4. Press **Enter** to stage the selected files.
5. Enter `gds` to see the staged changes.
6. Make sure that the staged changes contain no passwords, tokens or private
   keys.
7. Enter `git diff --cached --check`.
8. If Git shows errors, correct the files before you stage the changes again.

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

With the ZBS settings, Git sets the upstream branch on the first push of a new
branch.

### If the pull stops

The command `gpl` permits only a fast-forward.
If each branch has new commits, Git stops the pull.

1. Enter `gf` to get the remote changes.
2. Enter `git log --left-right --oneline 'HEAD...@{upstream}'`.
3. Compare the local commits (`<`) with the upstream commits (`>`).

For a shared branch, use the procedure for your project.
To rebase only your local, unpublished commits, enter `gplr`.

Git can use a previous correction again through `rerere`.
If a conflict stops the rebase, do the steps below.

1. Enter `gs` to identify the files with conflicts.
2. Correct each conflict.
3. Examine each correction.
4. Enter `git add -- PATH` with the path of each corrected file.
5. Enter `grc` to continue the rebase.

To cancel the rebase, enter `gra`.

## Other Git shortcuts

For the full list, open the [cheatsheet](keys.html) and select **Git**.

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
