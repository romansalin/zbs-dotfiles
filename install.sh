#!/bin/bash
set -euo pipefail
root=$(cd "$(dirname "$0")" && pwd -P)
case "${1:-}" in
  --apply|--extensions)
    [[ $(uname -s) == Darwin ]] || { echo 'macOS required.' >&2; exit 1; }
    xcode-select -p >/dev/null 2>&1 || { echo 'Install Apple Command Line Tools first: xcode-select --install' >&2; exit 1; } ;;
esac
if ! command -v brew >/dev/null; then
  for prefix in /opt/homebrew /usr/local; do
    if [[ -x "$prefix/bin/brew" ]]; then eval "$("$prefix/bin/brew" shellenv bash)"; break; fi
  done
fi
if ! command -v python3 >/dev/null || ! python3 -B -c 'import sys; sys.exit(sys.version_info < (3, 9))' 2>/dev/null; then
  echo 'ZBS needs Python 3.9 or later. Install Apple Command Line Tools or use brew install python.' >&2
  exit 1
fi
case "${1:-}" in
  --plan|--apply|--extensions|--check|--backups|--restore|--recover|--undo|--update|--doctor|--audit|--keys)
    set -- "${1#--}" "${@:2}" ;;
esac
cd "$root/src"
if [[ $# -eq 0 ]]; then
  if [[ -t 0 && -t 1 && ${TERM:-dumb} != dumb ]]; then
    set -- apply --select
  else
    set -- --help
  fi
fi
exec python3 -B -m zbs --source "$root" "$@"
