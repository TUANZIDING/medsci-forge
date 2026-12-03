#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
exec /usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network*)' .venv/bin/python -m pytest -q
