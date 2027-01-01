# Workflow insights

[User guide](guide.md) · [Cheatsheet](keys.html) · [JSON reference](insights-json.md)

Use `zbs insights` to find shortcuts for commands you repeat.
The report reads [local Atuin history](#data-and-limits) and works without an AI account.

| Goal | Command |
| --- | --- |
| Find shortcuts for the last 30 days | `zbs insights` |
| Review the last seven days | `zbs insights --days 7` |
| [Compare two consecutive weeks](#compare-shortcut-use) | `zbs insights --days 7 --compare` |
| [Read the report in a script](insights-json.md) | `zbs insights --days 30 --json` |

## Get a report

1. Open a new Zsh tab in the project where you want to use the shortcuts.
2. Enter `zbs insights` or select **Insights** in the main menu.
3. Look at **Verified shortcuts**. Try one shortcut with your usual arguments.

Use `--days` with a number from 1 to 365. Each day covers 24 hours.
The period ends when you request the report. If you get no suggestions,
check the [troubleshooting steps](#troubleshooting).

## Read the results

This example uses sample data.

```text
  Verified shortcuts
    1  git add -p → gap
       83× · Shortcut 0× · Up to 581 characters
    2  git status → gs
       19× across variants · Shortcut 2× · Up to 127 characters
```

In this example, you typed `git add -p` 83 times and never used `gap`.
Typing `gap -- README.md` saves seven characters each time you would
have typed `git add -p -- README.md`. Over 83 uses, that adds up to 581.
Completion and history search can reduce the actual benefit.

zbs shows up to three verified shortcuts in order of potential savings.
It checks the current shell and the Git aliases for the current project.
Local overrides can differ in another project or tab.

A command needs at least five uses. Equivalent forms count together.
For example, `git status`, `git st` and `git s` can all count toward `gs`.
The estimate uses the length of each form. zbs omits a tip if you use
the shortcut at least as often as the longer forms.

### Other results

- **New alias ideas** shows names that are free in the current shell.
  Each estimate assumes that you add the alias. The total for verified shortcuts
  excludes these estimates. Check that the command works before you add an alias.
- **Repeated workflows** shows pairs and triples from the same session.
  A failure, an unknown command or a gap over 15 minutes breaks the sequence.
- **Tools worth exploring** shows how often you used a command and gives
  an example for an installed tool. For example, `z myproject` uses zoxide
  to jump to a directory you visited. Replace `myproject` with part of its name.

To add a personal alias, check the name with `whence -w pyt`.
If the name is free, add the line below to [shell.zsh](configuration.md#personal-shell-settings).
Open a new tab to use it.

```zsh
alias pyt='uv run pytest'
```

## Compare shortcut use

Run `zbs insights --days 7 --compare` to compare two seven-day periods.
The earlier period appears first. Both use the same checks in your current shell.

For example, `gs  1/12 → 8/10` means you used `gs` once in 12 matches
during the earlier week and eight times in 10 matches during the latest week.
A dash means there were no matches in that period.

Only `--compare` expands the time window. zbs marks a shortcut as rare
if you use it in less than 20% of at least five current matches.
The savings estimate compares typed aliases with the shortest supported
full command spelling. It excludes arguments.

## Read a sequence

A repeated pair or triple can be a one-off burst. Check the active days,
typical gap and how often the final step follows the prefix. zbs ranks
patterns across more UTC dates first, then weighs frequency, confidence and
how much more common the final step is after the prefix than overall.
It groups cyclic repetitions and hides pairs fully explained by a triple.

The gap starts when the earlier command finishes. If duration data is missing
or invalid, zbs estimates from start times. Overlapping commands break the
sequence. A repeated pattern is a prompt to review your routine. The report
does not know whether the commands worked on the same project or arguments.

## Ask an assistant

With the [shared skill](configuration.md#coding-assistants), you can ask
Codex or Claude Code to review a specific period.

> Review my terminal workflow for the last 30 days. Which two shortcuts would help most?

The assistant uses `zbs insights --days 30 --json`.
The [report](insights-json.md) can reveal which tools you use and how often.
For a private review, run the command outside the assistant.
Review any proposed changes before you approve them.

## Data and limits

zbs reads the local [Atuin database](https://docs.atuin.sh/18.25/configuration/config/)
on request. This database can include sessions from other devices.
zbs skips failed and deleted entries, entries over 4 KiB and known agent commands.
Older records can lack author information. The report warns about limited author support.

The analyzer recognizes a fixed set of command patterns.
It excludes argument values, paths and original history lines from the report.
It does not execute history entries, upload data, store reports or change your settings.

## Troubleshooting

- **No verified shortcuts.** Run `reload` after you update the shell settings.
  A direct script run cannot verify the shortcuts in your interactive shell.
- **No matching patterns.** Check the number of recognized commands.
  The report can be empty if you already use the matching shortcuts.
- **Database unavailable.** Check the active profile with `atuin info` in your terminal.
  Keep this output private. To select a database, set `ZBS_ATUIN_DB` to its absolute path.
  Python 3.9 and 3.10 need this override for custom paths in Atuin's TOML file.
- **Database busy.** Wait for the current operation to finish. Run the report again.
