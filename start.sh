#!/bin/sh
set -eu
cd "$(dirname "$0")"
# Reviewed course material is the default. Live drafts are optional during development.
exec python3 -m learning.server "$@"
