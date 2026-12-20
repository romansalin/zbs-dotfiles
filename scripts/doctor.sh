#!/bin/bash
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd -P)
exec "$root/install.sh" --doctor "$@"
