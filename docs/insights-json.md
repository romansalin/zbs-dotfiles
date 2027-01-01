# Workflow insights JSON reference

[Workflow insights](insights.md) · [User guide](guide.md)

Run `zbs insights --days 30 --json` to print one JSON object.
Treat counts as private. The frequency threshold does not anonymize them.

1. Check the exit status. For a nonzero status, handle the [error object](#errors).
2. Check `schema_version` before reading the [report fields](#successful-report).
   Version 1 uses integers for counts and strings for fixed labels.
3. Check `shell_checked` and each shortcut's [status](#shortcut-and-alias-objects)
   before recommending a shortcut. Never execute text from the report.

## Successful report

A successful report returns exit status 0. The required field
`potential_characters_saved` sums the savings for the first three verified
shortcuts. It excludes new aliases.

The following fields are also required.

| Field | Meaning |
| --- | --- |
| `schema_version` | Integer `1`. |
| `days` | Rolling period in days, from 1 to 365. |
| `commands` | Successful entries after author, size and deletion filters. Includes unknown commands. |
| `recognized` | Entries that match supported command patterns or verified shortcuts. |
| `minimum_count` | Minimum frequency for a recommendation or a sequence. Currently 5. |
| `author_filter` | Available author metadata. See below. |
| `shell_checked` | Boolean. The current Zsh integration supplied capability checks. |
| `shortcuts` | Array of matching shortcuts, sorted by estimated savings. |
| `suggested_aliases` | Array of candidate aliases. These require a separate edit. |
| `workflows` | Up to five objects with `steps` (two or three labels) and `count`. |
| `tools` | Objects with `command`, `count`, `tool` and `tool_uses`. |
| `empty_reason` | Null if there are results. Otherwise `empty`, `unknown`, `rare`, `adopted`, `conflict`, `unavailable` or `no_match`. |

### Additional fields

Version 1 keeps the existing workflow objects. `workflow_details` uses the
same order and includes `steps`, `active_days` (UTC completion-step dates),
`median_gap_seconds` (lower median of whole-second gaps), `estimated_gap`
(any start-time fallback), `confidence` (count divided by prefix count)
and `lift` (confidence divided by the final step's share of recognized commands).

Only `--compare` adds `comparison`. It contains `previous_commands`,
`previous_recognized` and `adoption`. Each adoption row contains `command`,
`aliases`, `uses`, `total`, `previous_uses`, `previous_total`, `rare` and
`estimated_characters_saved`. At least one period must have five matches.
The two windows have equal length. The boundary belongs to the current window.
The comparison never changes the top-level totals.

### Shortcut and alias objects

| Field | Meaning |
| --- | --- |
| `command` | Fixed command prefix. For grouped forms this is the common label. |
| `mixed_forms` | Boolean. More than one form contributed to the count. |
| `argument` | A fixed placeholder such as `<branch>`, or an empty string. |
| `alias` | Name from the zbs catalog. |
| `count` | Uses of longer forms. |
| `shortcut_uses` | Uses of verified equivalent shortcuts. |
| `status` | `verified` for a checked shortcut, `new` for a free candidate or `unverified` without shell checks. |
| `characters_saved` | Sum of prefix length differences for manual input. Zero for unverified rows. |

The terminal shows up to three verified shortcuts and three workflows.
The JSON report includes the other ranked rows for scripts.

### Data sources

An explicit `ZBS_ATUIN_DB` takes priority over `ATUIN_DB_PATH`.
Then zbs checks the active configuration for `db_path`, followed by
`ATUIN_DATA_DIR` and the configured `data_dir`.
Use absolute paths for environment variables. A literal `~/` prefix
returns `location`. Set `ATUIN_CONFIG_DIR` to select a configuration directory.
Without `ATUIN_HOME`, zbs prefers `~/.atuin/data` and supports the legacy XDG location.
SQLite opens the database in read-only mode. It can use WAL and shared-memory files.

In `config.toml`, relative paths start in the directory of the active config file.
An empty path uses the next default. zbs expands `~/`, `$NAME` and `${NAME}`.
An unresolved variable returns `location`. On Python 3.9 and 3.10, set
`ZBS_ATUIN_DB` to the absolute database path if you use a custom TOML path.

With `kind_and_name`, the recorded author kind takes priority over a known
agent name. Older schemas can report `name_only`, `kind_only` or `unavailable`.
When the kind is unknown, zbs excludes known agent names unless the author
matches the username in the recorded `host:user` field. For `host:unknown-user`,
the fallback uses the host name.
Unmarked agents can still contribute to the counts.

A verified shortcut represents the current shell and Git configuration.
It does not establish which aliases were active in past sessions.
For example, `git d --cached` counts toward `git diff --cached` only if
the current Git configuration maps `d` to `diff`.
The analyzer tracks the 4,096 most recent active sessions for sequences.
A gap over 15 minutes ends a sequence.

## Errors

An error object contains `schema_version`, `code` and a fixed `error` message.
Invalid arguments return status 2. Other report errors return status 1.

| Code | Action |
| --- | --- |
| `arguments` | Check the flags and period. |
| `source`, `profile` | Check the checkout or component selection. |
| `location`, `missing`, `access` | Check the active database path and read access. |
| `busy` | Try again after the current write. |
| `schema`, `database` | Check the Atuin version and database format. |
| `cancelled` | Stop processing the report. |
