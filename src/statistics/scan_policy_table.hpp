#pragma once
#include "scan_policy.hpp"

namespace mathforge::detail {

/// Qualified finite-double scans. Keep the compressed report beside its SHA256SUMS manifest.
inline constexpr ScanPolicyRecord android_scan_records[] = {
    {.schema = scan_policy_version,
     .identity = {"cpu-v1/aarch64/physical/[[[[81.8.2.2.1],[81.8.2.2.1],[81.8.2.2.1],"
                  "[81.8.2.2.1],[81.8.2.2.1],[81.8.2.2.1]],[[81.8.2.3.1],[81.8.2.3.1]]]]",
                  "Clang", "21.1.8", "runtime-dispatch", "1.4.0"},
     .minimum_size = 1048576,
     .maximum_size = 1048576,
     .preferred = ScanImplementation::neon_without_aes,
     .evidence_revision = "c76002d33d7b72f55125404b645171f6e1ccbe42",
     .evidence_reference =
         "benchmarks/evidence/v0.4.0/android-aarch64/scan-neon-qualified-1048576.json.gz",
     .qualified = true},
};

/// Scope the table to the measured build before matching the deployment and toolchain.
[[nodiscard]] constexpr std::span<const ScanPolicyRecord>
production_scan_policy(std::string_view target, std::string_view configuration,
                       std::string_view provider) {
    if (target == "Android/aarch64" && configuration == "Release" &&
        provider == "ForgePlatform-0.4.2") {
        return android_scan_records;
    }
    return {};
}

} // namespace mathforge::detail
