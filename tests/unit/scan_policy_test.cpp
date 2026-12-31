#include "scan_preference_cache.hpp"
#include "scan_selector.hpp"
#include <array>
#include <gtest/gtest.h>
#include <limits>

namespace {
using namespace mathforge::detail;

constexpr ScanPolicyIdentity identity{"test-device", "GNU", "13.3.0", "runtime-dispatch", "1.0.7"};
constexpr ScanPolicyRecord record{scan_policy_version, identity, 4097, 65536,
                                  ScanImplementation::avx2, "test-revision", "test-evidence", true};

TEST(ScanPolicy, ExactIdentityAndSize) {
    const std::array records{record};
    EXPECT_EQ(match_scan_policy(identity, 4097, records).implementation, ScanImplementation::avx2);
    EXPECT_EQ(match_scan_policy(identity, 65536, records).status, ScanPolicyStatus::matched);
    EXPECT_EQ(match_scan_policy(identity, 4096, records).status, ScanPolicyStatus::no_match);
    EXPECT_EQ(match_scan_policy(identity, 65537, records).status, ScanPolicyStatus::no_match);
    auto other = identity;
    other.compiler_version = "14.2.0";
    EXPECT_EQ(match_scan_policy(other, 4097, records).status, ScanPolicyStatus::no_match);
    other.deployment = "";
    EXPECT_EQ(match_scan_policy(other, 4097, records).status, ScanPolicyStatus::unknown_identity);
}

TEST(ScanPolicy, RejectsInvalidAndAmbiguousEvidence) {
    std::array records{record};
    records[0].schema = 99;
    EXPECT_EQ(match_scan_policy(identity, 4097, records).status, ScanPolicyStatus::invalid_record);
    records[0] = record;
    records[0].qualified = false;
    EXPECT_EQ(match_scan_policy(identity, 4097, records).status, ScanPolicyStatus::invalid_record);
    records[0] = record;
    records[0].evidence_reference = "";
    EXPECT_EQ(match_scan_policy(identity, 4097, records).status, ScanPolicyStatus::invalid_record);
    const std::array duplicates{record, record};
    const auto result = match_scan_policy(identity, 4097, duplicates);
    EXPECT_EQ(result.status, ScanPolicyStatus::ambiguous);
    EXPECT_EQ(result.implementation, ScanImplementation::portable);
}

TEST(ScanPolicy, CacheRespectsWorkloadSize) {
    const std::array records{record};
    ScanPreferenceCache cache(identity, records);
    EXPECT_EQ(cache.preference(4097).implementation, ScanImplementation::avx2);
    EXPECT_EQ(cache.preference(4097).status, ScanPolicyStatus::matched);
    EXPECT_EQ(cache.preference(1).implementation, ScanImplementation::portable);
    EXPECT_EQ(cache.preference(4097).status, ScanPolicyStatus::matched);
}

TEST(ScanSelector, IndependentEligibilityAndShortCircuit) {
    const ScanPreference preference{ScanImplementation::avx2, ScanPolicyStatus::matched};
    int calls = 0;
    const auto accept = [&calls](ScanImplementation) {
        ++calls;
        return true;
    };
    const auto reject = [&calls](ScanImplementation) {
        ++calls;
        return false;
    };
    EXPECT_EQ(select_scan(preference, reject, accept, accept).status,
              ScanSelectionStatus::unavailable);
    EXPECT_EQ(calls, 1);
    calls = 0;
    EXPECT_EQ(select_scan(preference, accept, reject, accept).status,
              ScanSelectionStatus::platform_ineligible);
    EXPECT_EQ(calls, 2);
    calls = 0;
    EXPECT_EQ(select_scan(preference, accept, accept, reject).status,
              ScanSelectionStatus::highway_ineligible);
    EXPECT_EQ(calls, 3);
    EXPECT_EQ(select_scan(preference, accept, accept, accept).implementation,
              ScanImplementation::avx2);
    calls = 0;
    EXPECT_EQ(select_scan({ScanImplementation::avx2, ScanPolicyStatus::no_match},
                          accept, accept, accept).implementation, ScanImplementation::portable);
    EXPECT_EQ(calls, 0);
}

TEST(ScanSelector, RechecksEligibilityAfterCachedPreference) {
    const std::array records{record};
    ScanPreferenceCache cache(identity, records);
    const auto accept = [](ScanImplementation) { return true; };
    bool eligible = true;
    const auto platform = [&eligible](ScanImplementation) { return eligible; };
    EXPECT_EQ(select_scan(cache.preference(4097), accept, platform, accept).status,
              ScanSelectionStatus::selected);
    eligible = false;
    EXPECT_EQ(select_scan(cache.preference(4097), accept, platform, accept).status,
              ScanSelectionStatus::platform_ineligible);
}

TEST(GuardedScan, PortableFallbackAndNumericalParity) {
    EXPECT_TRUE(scan_implementation_available(ScanImplementation::portable));
    std::array<double, 17> samples{};
    for (const auto implementation :
         {ScanImplementation::portable, ScanImplementation::avx2, ScanImplementation::neon,
          ScanImplementation::neon_without_aes, ScanImplementation::neon_bf16,
          ScanImplementation::sve2_128}) {
        const ScanPreference preference{implementation, ScanPolicyStatus::matched};
        for (std::size_t size = 0; size <= samples.size(); ++size) {
            const auto input = std::span(samples).first(size);
            EXPECT_TRUE(scan_finite_report(input, preference).result.finite);
            for (auto& sample : input) {
                for (const double invalid : {std::numeric_limits<double>::infinity(),
                                             -std::numeric_limits<double>::infinity(),
                                             std::numeric_limits<double>::quiet_NaN()}) {
                    sample = invalid;
                    EXPECT_FALSE(scan_finite_preferred(input, preference).finite);
                }
                sample = 0;
            }
        }
    }
    const auto fallback = scan_finite_report(samples,
        {ScanImplementation::avx2, ScanPolicyStatus::unknown_identity});
    EXPECT_EQ(fallback.selection.implementation, ScanImplementation::portable);
    EXPECT_STREQ(fallback.result.backend, "portable");
}
} // namespace
