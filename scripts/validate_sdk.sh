#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
root="$PWD"
work="$(mktemp -d "${TMPDIR:-/tmp}/mathforge-sdk.XXXXXXXX")"
trap 'rm -rf "$work"' EXIT
profile=${1:-portable}
provider=OFF
needs_cpu=OFF
needs_hwy=OFF
if [[ $# -ge 3 ]]; then
    needs_hwy=ON
    export CMAKE_PREFIX_PATH="$3${CMAKE_PREFIX_PATH:+:$CMAKE_PREFIX_PATH}"
fi
if [[ $# -ge 2 ]]; then
    provider=ON
    export CMAKE_PREFIX_PATH="$2${CMAKE_PREFIX_PATH:+:$CMAKE_PREFIX_PATH}"
    case "$profile" in
        runtime-dispatch|native-local) needs_cpu=ON ;;
    esac
elif [[ "$profile" != portable ]]; then
    provider=AUTO
fi
producer=("-DMATHFORGE_HIGHWAY=$needs_hwy" "-DMATHFORGE_PROFILE=$profile" "-DMATHFORGE_PLATFORM=$provider")
if [[ $# -lt 2 ]]; then
    producer+=(-DCMAKE_DISABLE_FIND_PACKAGE_ForgePlatform=TRUE)
fi
cmake -S "$root" "${producer[@]}" -B "$work/build" -DBUILD_TESTING=OFF -DMATHFORGE_BUILD_PYTHON=OFF -DCMAKE_BUILD_TYPE=Release
cmake --build "$work/build" --parallel 2
cmake --install "$work/build" --prefix "$work/sdk"
mv "$work/sdk" "$work/relocated"
consumer=(-S "$root/tests/integration/sdk" -DCMAKE_PREFIX_PATH="$work/relocated"
    "-DEXPECT_CPU=$needs_cpu" "-DEXPECT_HWY=$needs_hwy")
if [[ "$needs_hwy" == ON ]]; then
    if cmake "${consumer[@]}" -B "$work/no-hwy" -DCMAKE_DISABLE_FIND_PACKAGE_hwy=TRUE \
        >"$work/no-hwy.log" 2>&1; then
        echo "Expected missing Highway dependency to reject consumer" >&2
        exit 1
    fi
    grep -q CMAKE_DISABLE_FIND_PACKAGE_hwy "$work/no-hwy.log"
else
    consumer+=(-DCMAKE_DISABLE_FIND_PACKAGE_hwy=TRUE)
fi
if [[ "$needs_cpu" == ON ]]; then
    if cmake "${consumer[@]}" -B "$work/no-cpu" -DCMAKE_DISABLE_FIND_PACKAGE_ForgePlatform=TRUE \
        >"$work/no-cpu.log" 2>&1; then
        echo "Expected missing CPU dependency to reject consumer" >&2
        exit 1
    fi
    grep -q ForgePlatform "$work/no-cpu.log"
else
    consumer+=(-DCMAKE_DISABLE_FIND_PACKAGE_ForgePlatform=TRUE)
fi
cmake "${consumer[@]}" -B "$work/consumer"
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
