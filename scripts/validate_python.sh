#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
root="$PWD"
work="$(mktemp -d "${TMPDIR:-/tmp}/mathforge-python.XXXXXXXX")"
trap 'rm -rf "$work"' EXIT
"${PYTHON:-python3}" -m venv "$work/venv"
python="$work/venv/bin/python"
case $# in
    0) profile=portable; provider=OFF; highway=OFF ;;
    2) profile=runtime-dispatch; provider=ON; highway=ON
       export CMAKE_PREFIX_PATH="$1:$2${CMAKE_PREFIX_PATH:+:$CMAKE_PREFIX_PATH}" ;;
    *) echo "Usage: $0 [ForgePlatform-prefix Highway-prefix]" >&2; exit 2 ;;
esac
"$python" -m pip wheel --no-deps --no-cache-dir --wheel-dir "$work/wheels" \
    -Ccmake.define.MATHFORGE_PROFILE="$profile" -Ccmake.define.MATHFORGE_PLATFORM="$provider" \
    -Ccmake.define.MATHFORGE_HIGHWAY="$highway" "$root"
"$python" -I - "$work"/wheels/mathforge-*.whl <<'PYTHON'
import sys
from pathlib import Path
from zipfile import ZipFile

with ZipFile(sys.argv[1]) as wheel:
    files = set(wheel.namelist())
    required = {"mathforge/__init__.py", "mathforge/py.typed", "mathforge/_native.pyi"}
    if not required <= files:
        raise SystemExit(f"Missing wheel files: {required - files}")
    notices = [f for f in files if f.endswith(".dist-info/licenses/LICENSE")]
    if len(notices) != 1 or wheel.read(notices[0]) != Path("LICENSE").read_bytes():
        raise SystemExit("Missing or mismatched MathForge license")
    extensions = [f for f in files if f.startswith("mathforge/_native") and f.endswith(".so")]
    if len(extensions) != 1 or any(f.endswith((".cmake", ".hpp", ".a")) for f in files):
        raise SystemExit("Expected one native extension and no development SDK payload")
PYTHON
"$python" -m pip install "$work"/wheels/mathforge-*.whl pytest mypy "numpy>=1.26"
cd "$work"
"$python" -I - <<'PYTHON'
from importlib.metadata import version

import mathforge

if version("mathforge") != mathforge.__version__:
    raise SystemExit("Distribution and native versions disagree")
print(mathforge.__version__, mathforge.__file__)
PYTHON
"$python" -m pip check
"$python" -I -m pytest -q "$root/tests/python"
# Termux's native mypy parser dependency can fail to load.
# Preserve strict checking using the standard parser.
mypy_args=()
if [[ "${PREFIX:-}" == */com.termux/files/usr ]]; then
    mypy_args+=(--no-native-parser)
fi
"$python" -m mypy --strict "${mypy_args[@]}" --config-file "$root/pyproject.toml" --cache-dir "$work/mypy-cache" "$root/python/mathforge" "$root/tests/python"
