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
# Termux's native mypy parser dependency can fail to load.
# Preserve strict checking using the standard parser.
mypy_args=()
if [[ "${PREFIX:-}" == */com.termux/files/usr ]]; then
    mypy_args+=(--no-native-parser)
fi
"$python" -m mypy --strict "${mypy_args[@]}" --config-file "$root/pyproject.toml" --cache-dir "$work/mypy-cache" "$root/python/mathforge" "$root/tests/python"
