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

mkdir -p "$work/missing"
cat > "$work/missing/CMakeLists.txt" <<'CMAKE'
cmake_minimum_required(VERSION 3.22)
project(MissingComponent LANGUAGES CXX)
find_package(MathForge 0.2 CONFIG REQUIRED COMPONENTS Nonexistent)
CMAKE
if cmake -S "$work/missing" -B "$work/missing-build" -DCMAKE_PREFIX_PATH="$work/relocated" > "$work/missing.log" 2>&1; then
    echo "ERROR: Missing required component was accepted"
    exit 1
fi
cat "$work/missing.log"
grep -q 'MathForge_FOUND.*FALSE' "$work/missing.log" || {
    echo "ERROR: Missing-component rejection was not confirmed"
    exit 1
}
echo "Missing required component rejection: PASS"
