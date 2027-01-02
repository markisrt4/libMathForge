#pragma once
#include "finite_scan.hpp"

#include <cstddef>
#include <span>
#include <string_view>

namespace mathforge::detail {
inline constexpr unsigned scan_policy_version = 1;

/// Exact deployment and build identity; empty fields represent unknown evidence.
struct ScanPolicyIdentity {
    std::string_view deployment;
    std::string_view compiler;
    std::string_view compiler_version;
    std::string_view profile;
    std::string_view highway_version;

    bool operator==(const ScanPolicyIdentity&) const = default;

    [[nodiscard]] bool complete() const {
        return !deployment.empty() && !compiler.empty() && !compiler_version.empty() &&
               !profile.empty() && !highway_version.empty();
    }
};

/// A finite-double-scan preference for an explicitly qualified size interval.
struct ScanPolicyRecord {
    unsigned schema;
    ScanPolicyIdentity identity;
    std::size_t minimum_size;
    std::size_t maximum_size;
    ScanImplementation preferred;
    std::string_view evidence_revision;
    std::string_view evidence_reference;
    bool qualified;
};

enum class ScanPolicyStatus { matched, unknown_identity, no_match, invalid_record, ambiguous };

struct ScanPreference {
    ScanImplementation implementation;
    ScanPolicyStatus status;
};

/// Execute a preference with fresh platform and backend eligibility checks.
ScanResult scan_finite_preferred(std::span<const double> samples, ScanPreference preference);

/// Match immutable preferences only; this does not authorize ISA execution.
[[nodiscard]] inline ScanPreference match_scan_policy(const ScanPolicyIdentity& identity,
                                                      std::size_t size,
                                                      std::span<const ScanPolicyRecord> records) {
    if (!identity.complete()) {
        return {ScanImplementation::portable, ScanPolicyStatus::unknown_identity};
    }
    const ScanPolicyRecord* match = nullptr;
    for (const auto& record : records) {
        if (record.identity != identity) {
            continue;
        }
        if (record.schema != scan_policy_version || record.minimum_size > record.maximum_size) {
            return {ScanImplementation::portable, ScanPolicyStatus::invalid_record};
        }
        if (size < record.minimum_size || size > record.maximum_size) {
            continue;
        }
        if (!record.qualified || record.evidence_revision.empty() ||
            record.evidence_reference.empty()) {
            return {ScanImplementation::portable, ScanPolicyStatus::invalid_record};
        }
        if (match != nullptr) {
            return {ScanImplementation::portable, ScanPolicyStatus::ambiguous};
        }
        match = &record;
    }
    if (match == nullptr) {
        return {ScanImplementation::portable, ScanPolicyStatus::no_match};
    }
    return {match->preferred, ScanPolicyStatus::matched};
}
} // namespace mathforge::detail
