#pragma once
#include "scan_policy.hpp"

#include <optional>

namespace mathforge::detail {

/// Single-entry preference cache for a fixed immutable identity and policy table.
/// The caller owns the referenced strings and records for the cache lifetime.
/// Use one cache per thread or externally synchronize access.
/// No hardware eligibility, function pointers or execution decisions are cached.
class ScanPreferenceCache {
  public:
    ScanPreferenceCache(ScanPolicyIdentity identity, std::span<const ScanPolicyRecord> records)
        : identity_(identity), records_(records) {}

    [[nodiscard]] ScanPreference preference(std::size_t size) {
        if (!entry_ || entry_->size != size) {
            entry_ = Entry{size, match_scan_policy(identity_, size, records_)};
        }
        return entry_->preference;
    }

  private:
    struct Entry {
        std::size_t size;
        ScanPreference preference;
    };

    const ScanPolicyIdentity identity_;
    const std::span<const ScanPolicyRecord> records_;
    std::optional<Entry> entry_;
};

} // namespace mathforge::detail
