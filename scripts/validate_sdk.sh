#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
root="$PWD"
work="$(mktemp -d "${TMPDIR:-/tmp}/mathforge-sdk.XXXXXXXX")"
trap 'rm -rf "$work"' EXIT
if (( $# > 3 )); then
    echo "Usage: $0 [profile [ForgePlatform-prefix [Highway-prefix]]]" >&2
    exit 2
fi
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
common=(-DCMAKE_BUILD_TYPE=Release -DCMAKE_FIND_USE_PACKAGE_REGISTRY=OFF)
if [[ -n ${CMAKE_TOOLCHAIN_FILE:-} ]]; then
    if [[ $# -ge 2 ]]; then
        common+=("-DMATHFORGE_TARGET_PREFIXES=$2;${3:-$2}")
    fi
    common+=("-DCMAKE_TOOLCHAIN_FILE=$CMAKE_TOOLCHAIN_FILE")
fi
cmake -S "$root" "${common[@]}" "${producer[@]}" -B "$work/build" \
    -DBUILD_TESTING=OFF -DMATHFORGE_BUILD_PYTHON=OFF -DCMAKE_INSTALL_LIBDIR=lib -DCMAKE_INSTALL_DATADIR=share
cmake --build "$work/build" --config Release --parallel 2
cmake --install "$work/build" --config Release --prefix "$work/sdk"
cmp "$root/LICENSE" "$work/sdk/share/licenses/MathForge/LICENSE"
if grep -rF -e "$work/build" -e "$work/sdk" -e "$root/src" -e "$root/include" \
    "$work/sdk/lib/cmake/MathForge"; then
    echo "SDK metadata embeds a producer path" >&2
    exit 1
fi
report="$work/build/mathforge-profile-Release.txt"
version=$(sed -n 's/^mathforge=//p' "$report")
[[ -n "$version" ]] || { echo "Missing producer version" >&2; exit 1; }
cross=$(sed -n 's/^cross=//p' "$report")
case "$cross" in
    TRUE|FALSE) ;;
    *) echo "Missing cross-compilation evidence" >&2; exit 1 ;;
esac
consumer=(-S "$root/tests/integration/sdk" "${common[@]}" "-DEXPECT_CROSS=$cross" "-DEXPECT_VERSION=$version"
    "-DEXPECT_CPU=$needs_cpu" "-DEXPECT_HWY=$needs_hwy")
if [[ -n ${MATHFORGE_EXPECT_PROCESSOR:-} ]]; then
    consumer+=("-DEXPECT_PROCESSOR=$MATHFORGE_EXPECT_PROCESSOR")
    target=$(grep '^target=' "$report")
    [[ ${target##*/} == "$MATHFORGE_EXPECT_PROCESSOR" ]]
fi
if [[ "$needs_hwy" == OFF ]]; then
    consumer+=(-DCMAKE_DISABLE_FIND_PACKAGE_hwy=TRUE)
fi
if [[ "$needs_cpu" == OFF ]]; then
    consumer+=(-DCMAKE_DISABLE_FIND_PACKAGE_ForgePlatform=TRUE)
fi

check_consumer() {
    local prefix=$1 build=$2
    cmake "${consumer[@]}" -B "$build" "-DEXPECT_PREFIX=$prefix" \
        "-DMathForge_DIR=$prefix/lib/cmake/MathForge"
    cmake --build "$build" --config Release --parallel 2
    if [[ "$cross" == FALSE ]]; then
        ctest --test-dir "$build" -C Release --output-on-failure --no-tests=error
    else
        echo "Cross consumer linked. Target execution skipped."
    fi
}

check_consumer "$work/sdk" "$work/installed-build"
mv "$work/sdk" "$work/relocated"
check_consumer "$work/relocated" "$work/relocated-build"
package="-DMathForge_DIR=$work/relocated/lib/cmake/MathForge"
consumer+=("$package")
if [[ "$needs_hwy" == ON ]]; then
    if cmake "${consumer[@]}" -B "$work/no-hwy" -DCMAKE_DISABLE_FIND_PACKAGE_hwy=TRUE \
        >"$work/no-hwy.log" 2>&1; then
        echo "Expected missing Highway dependency to reject consumer" >&2
        exit 1
    fi
    grep -q CMAKE_DISABLE_FIND_PACKAGE_hwy "$work/no-hwy.log"
fi
if [[ "$needs_cpu" == ON ]]; then
    if cmake "${consumer[@]}" -B "$work/no-cpu" -DCMAKE_DISABLE_FIND_PACKAGE_ForgePlatform=TRUE \
        >"$work/no-cpu.log" 2>&1; then
        echo "Expected missing CPU dependency to reject consumer" >&2
        exit 1
    fi
    grep -q ForgePlatform "$work/no-cpu.log"
fi

mkdir -p "$work/missing"
cat > "$work/missing/CMakeLists.txt" <<'CMAKE'
cmake_minimum_required(VERSION 3.22)
project(MissingComponent LANGUAGES CXX)
set(installed_dir "${MathForge_DIR}")
find_package(MathForge 0.3 CONFIG QUIET PATHS "${installed_dir}" NO_DEFAULT_PATH NO_CMAKE_FIND_ROOT_PATH)
if(MathForge_FOUND)
    message(FATAL_ERROR "Incompatible minor version accepted")
endif()
set(MathForge_DIR "${installed_dir}")
find_package(MathForge 0.4 CONFIG REQUIRED COMPONENTS Nonexistent)
CMAKE
if cmake -S "$work/missing" -B "$work/missing-build" "${common[@]}" "$package" > "$work/missing.log" 2>&1; then
    echo "ERROR: Missing required component was accepted"
    exit 1
fi
cat "$work/missing.log"
grep -q 'MathForge_FOUND.*FALSE' "$work/missing.log" || {
    echo "ERROR: Missing-component rejection was not confirmed"
    exit 1
}
echo "Missing required component rejection: PASS"
