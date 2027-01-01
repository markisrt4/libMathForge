#include "scan_policy_table.hpp"
#include "scan_preference_cache.hpp"
#include "scan_selector.hpp"
#include <array>
#include <gtest/gtest.h>
#include <limits>
#include <vector>

namespace {
using namespace mathforge::detail;

constexpr ScanPolicyIdentity identity{"test-device", "GNU", "13.3.0", "runtime-dispatch", "1.0.7"};
constexpr ScanPolicyRecord record{
    scan_policy_version, identity,        4097, 65536, ScanImplementation::avx2,
    "test-revision",     "test-evidence", true};

constexpr auto qualified =
    production_scan_policy("Android/aarch64", "Release", "ForgePlatform-0.4.2");
constexpr std::size_t qualified_size = 1048576;

TEST(ProductionScanPolicy, ExactBuildAndSizeOnly) {
    ASSERT_EQ(qualified.size(), 1U);
    const auto& evidence = qualified.front();
    EXPECT_EQ(evidence.evidence_revision, "c76002d33d7b72f55125404b645171f6e1ccbe42");
    EXPECT_EQ(evidence.evidence_reference,
              "benchmarks/evidence/v0.4.0/android-aarch64/scan-neon-qualified-1048576.json.gz");
    EXPECT_TRUE(production_scan_policy("Linux/aarch64", "Release", "ForgePlatform-0.4.2").empty());
    EXPECT_TRUE(production_scan_policy("Android/aarch64", "Debug", "ForgePlatform-0.4.2").empty());
    EXPECT_TRUE(production_scan_policy("Android/aarch64", "Release", "ForgePlatform-0.4.3").empty());

    ScanPreferenceCache cache(evidence.identity, qualified);
    for (const auto size : std::array<std::size_t, 4>{4097, 65536, qualified_size - 1,
                                                     qualified_size + 1}) {
        const auto exact = cache.preference(qualified_size);
        EXPECT_EQ(exact.status, ScanPolicyStatus::matched);
        EXPECT_EQ(exact.implementation, ScanImplementation::neon_without_aes);
        EXPECT_EQ(cache.preference(size).status, ScanPolicyStatus::no_match);
        EXPECT_EQ(cache.preference(size).implementation, ScanImplementation::portable);
    }
}

TEST(ProductionScanPolicy, RejectsEveryIdentityMismatch) {
    ASSERT_FALSE(qualified.empty());
    const auto key = qualified.front().identity;
    EXPECT_EQ(key.deployment,
              "cpu-v1/aarch64/physical/[[[[81.8.2.2.1],[81.8.2.2.1],[81.8.2.2.1],"
              "[81.8.2.2.1],[81.8.2.2.1],[81.8.2.2.1]],[[81.8.2.3.1],[81.8.2.3.1]]]]");
    EXPECT_EQ(key.compiler, "Clang");
    EXPECT_EQ(key.compiler_version, "21.1.8");
    EXPECT_EQ(key.profile, "runtime-dispatch");
    EXPECT_EQ(key.highway_version, "1.4.0");
    for (const auto field : {&ScanPolicyIdentity::deployment, &ScanPolicyIdentity::compiler,
                             &ScanPolicyIdentity::compiler_version, &ScanPolicyIdentity::profile,
                             &ScanPolicyIdentity::highway_version}) {
        auto other = key;
        other.*field = "different";
        const auto miss = match_scan_policy(other, qualified_size, qualified);
        EXPECT_EQ(miss.status, ScanPolicyStatus::no_match);
        EXPECT_EQ(miss.implementation, ScanImplementation::portable);
        other.*field = "";
        EXPECT_EQ(match_scan_policy(other, qualified_size, qualified).status,
                  ScanPolicyStatus::unknown_identity);
    }
}

TEST(ProductionScanPolicy, CachedPreferenceNeverBypassesGuards) {
    ASSERT_FALSE(qualified.empty());
    ScanPreferenceCache cache(qualified.front().identity, qualified);
    const auto yes = [](ScanImplementation) { return true; };
    const auto no = [](ScanImplementation) { return false; };
    const auto preference = [&] { return cache.preference(qualified_size); };
    EXPECT_EQ(select_scan(preference(), yes, yes, yes).implementation,
              ScanImplementation::neon_without_aes);
    for (const auto decision : {select_scan(preference(), no, yes, yes),
                                select_scan(preference(), yes, no, yes),
                                select_scan(preference(), yes, yes, no)}) {
        EXPECT_EQ(decision.implementation, ScanImplementation::portable);
        EXPECT_NE(decision.status, ScanSelectionStatus::selected);
    }
}

TEST(ProductionScanPolicy, QualifiedSizeAgreesWithPortable) {
    ASSERT_FALSE(qualified.empty());
    const auto preference = match_scan_policy(qualified.front().identity, qualified_size, qualified);
    std::vector<double> samples(qualified_size, 1.0);
    const auto check = [&] {
        const bool expected = portable_finite(samples);
        EXPECT_EQ(scan_finite_preferred(samples, preference).finite, expected);
        EXPECT_EQ(scan_finite_automatic_report(samples).result.finite, expected);
    };
    check();
    const auto smaller = scan_finite_automatic_report(std::span(samples).first(qualified_size - 1));
    EXPECT_STREQ(smaller.result.backend, "portable");
    samples.push_back(1.0);
    EXPECT_STREQ(scan_finite_automatic_report(samples).result.backend, "portable");
    samples.pop_back();
    samples.back() = std::numeric_limits<double>::quiet_NaN();
    check();
    samples.back() = 1.0;
    samples[qualified_size / 2] = std::numeric_limits<double>::infinity();
    check();
    samples[qualified_size / 2] = 1.0;
    samples.front() = -std::numeric_limits<double>::infinity();
    check();
}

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
    EXPECT_EQ(
        select_scan({ScanImplementation::avx2, ScanPolicyStatus::no_match}, accept, accept, accept)
            .implementation,
        ScanImplementation::portable);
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
    const auto fallback =
        scan_finite_report(samples, {ScanImplementation::avx2, ScanPolicyStatus::unknown_identity});
    EXPECT_EQ(fallback.selection.implementation, ScanImplementation::portable);
    EXPECT_STREQ(fallback.result.backend, "portable");
}
} // namespace
