#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
root="$PWD"
work="$(mktemp -d "${TMPDIR:-/tmp}/mathforge-sdk.XXXXXXXX")"
trap 'rm -rf "$work"' EXIT
cmake -S "$root" -B "$work/build" -DBUILD_TESTING=OFF -DMATHFORGE_BUILD_PYTHON=OFF -DCMAKE_BUILD_TYPE=Release
cmake --build "$work/build" --parallel 2
cmake --install "$work/build" --prefix "$work/sdk"
mv "$work/sdk" "$work/relocated"
cmake -S "$root/tests/integration/sdk" -B "$work/consumer" -DCMAKE_PREFIX_PATH="$work/relocated"
cmake --build "$work/consumer" --parallel 2
ctest --test-dir "$work/consumer" --output-on-failure
