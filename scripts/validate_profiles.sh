#!/usr/bin/env bash
# Optional argument: installed native ForgePlatform 0.4.2 prefix.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
work="$(mktemp -d "${TMPDIR:-/tmp}/mathforge-profiles.XXXXXXXX")"
trap 'rm -rf "$work"' EXIT

configure_profile() {
    local name=$1 profile=$2
    shift 2
    cmake -S . -B "$work/$name" -DCMAKE_EXPORT_COMPILE_COMMANDS=ON -DBUILD_TESTING=OFF -DCMAKE_BUILD_TYPE=Release \
        -DMATHFORGE_PROFILE="$profile" "$@"
}

expect_failure() {
    local reason=$1
    shift
    if "$@" >"$work/rejection.log" 2>&1; then
        echo "Unexpected success: $*" >&2
        exit 1
    fi
    grep -Fq "$reason" "$work/rejection.log" || { cat "$work/rejection.log"; exit 1; }
}

missing=-DCMAKE_DISABLE_FIND_PACKAGE_ForgePlatform=TRUE
expect_failure 'Unknown MATHFORGE_PROFILE' configure_profile invalid unknown
expect_failure 'MathForge requires ForgePlatform' configure_profile required portable \
    -DMATHFORGE_PLATFORM=ON "$missing"
for profile in portable auto-vectorized runtime-dispatch native-local diagnostic; do
    configure_profile "$profile" "$profile" "$missing"
    report="$work/$profile/mathforge-profile-Release.txt"
    grep -Fxq "requested=$profile" "$report"
    grep -Fxq 'effective=portable' "$report"
    grep -Fxq 'provider=standalone' "$report"
done

if [[ $# -gt 0 ]]; then
    sdk=(-DCMAKE_PREFIX_PATH="$1" -DMATHFORGE_PLATFORM=ON)
    configure_profile no-hwy runtime-dispatch "${sdk[@]}" -DCMAKE_DISABLE_FIND_PACKAGE_hwy=TRUE
    grep -Fxq backend=portable "$work/no-hwy/mathforge-profile-Release.txt"
    expect_failure "Highway requires" configure_profile require-hwy runtime-dispatch "${sdk[@]}" \
        -DMATHFORGE_HIGHWAY=ON -DCMAKE_DISABLE_FIND_PACKAGE_hwy=TRUE
    expect_failure 'native-local requires a native toolchain' configure_profile rejected native-local \
        "${sdk[@]}" -DCMAKE_SYSTEM_NAME=Linux
    for profile in portable auto-vectorized runtime-dispatch native-local diagnostic; do
        configure_profile "sdk-$profile" "$profile" "${sdk[@]}"
        report="$work/sdk-$profile/mathforge-profile-Release.txt"
        grep -Fxq "effective=$profile" "$report"
        grep -q '^provider=ForgePlatform-0\.4\.' "$report"
        commands="$work/sdk-$profile/compile_commands.json"
        if grep -Eq '^compiler=(GNU|Clang|AppleClang) ' "$report"; then
            grep -q -- '-ffp-contract=off' "$commands"
            grep -q -- '-fno-fast-math' "$commands"
            if grep -Eq -- '-ffast-math|-Ofast|-march=native|-mcpu=native|-mavx|-mfma' "$commands"; then
                echo "Unsafe baseline flags in $profile" >&2
                exit 1
            fi
            if [[ "$profile" == auto-vectorized || "$profile" == diagnostic ]]; then
                grep -Eq -- '-fopt-info-vec-optimized|-Rpass=loop-vectorize' "$commands"
                grep -Eq -- '-fopt-info-vec-missed|-Rpass-missed=loop-vectorize' "$commands"
                if grep -Eq "^compiler=(Clang|AppleClang) " "$report"; then
                    grep -q slp-vectorizer "$commands"
                fi
            fi
        fi
    done
fi
