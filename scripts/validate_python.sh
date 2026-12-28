#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
root="$PWD"
work="$(mktemp -d "${TMPDIR:-/tmp}/mathforge-python.XXXXXXXX")"
trap 'rm -rf "$work"' EXIT
"${PYTHON:-python3}" -m venv "$work/venv"
python="$work/venv/bin/python"
"$python" -m pip wheel --no-deps --wheel-dir "$work/wheels" "$root"
"$python" -m pip install "$work"/wheels/mathforge-*.whl pytest mypy
cd "$work"
"$python" -I -c 'import mathforge; print(mathforge.__version__, mathforge.__file__)'
"$python" -m pip check
"$python" -m pytest -q "$root/tests/python"
"$python" -m mypy --strict --config-file "$root/pyproject.toml" --cache-dir "$work/mypy-cache" "$root/python/mathforge" "$root/tests/python"
