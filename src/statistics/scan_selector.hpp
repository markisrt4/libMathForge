#pragma once
#include "scan_policy.hpp"

namespace mathforge::detail {

enum class ScanSelectionStatus {
    portable_preference,
    unavailable,
    platform_ineligible,
    highway_ineligible,
    selected
};

struct ScanSelection {
    ScanImplementation implementation;
    ScanPolicyStatus policy_status;
    ScanSelectionStatus status;
};

/// Result of one guarded invocation, including the decision and actual backend.
struct ScanExecution {
    ScanPreference preference;
    ScanSelection selection;
    ScanResult result;
};

ScanExecution scan_finite_report(std::span<const double> samples, ScanPreference preference);

/// Report the automatic policy decision and actual execution.
ScanExecution scan_finite_automatic_report(std::span<const double> samples);

/// Resolve a preference using independent, current execution evidence.
/// Predicates must not mutate affinity, vector length or target overrides.
/// The result is valid only within the execution scope of these checks.
template <class Available, class PlatformEligible, class HighwayEligible>
[[nodiscard]] ScanSelection select_scan(ScanPreference preference, Available available,
                                        PlatformEligible platform_eligible,
                                        HighwayEligible highway_eligible) {
    const auto requested = preference.implementation;
    const auto fallback = [preference](ScanSelectionStatus status) {
        return ScanSelection{ScanImplementation::portable, preference.status, status};
    };
    if (preference.status != ScanPolicyStatus::matched ||
        requested == ScanImplementation::portable) {
        return fallback(ScanSelectionStatus::portable_preference);
    }
    if (!available(requested)) {
        return fallback(ScanSelectionStatus::unavailable);
    }
    if (!platform_eligible(requested)) {
        return fallback(ScanSelectionStatus::platform_ineligible);
    }
    if (!highway_eligible(requested)) {
        return fallback(ScanSelectionStatus::highway_ineligible);
    }
    return {requested, preference.status, ScanSelectionStatus::selected};
}

} // namespace mathforge::detail
