#include "finite_scan.hpp"

#ifdef MATHFORGE_USE_HIGHWAY
#include "scan_identity.hpp"
#include "scan_policy_table.hpp"
#include "scan_preference_cache.hpp"
#include "scan_selector.hpp"
#include <forge_platform/cpu.hpp>
#include <limits>

#undef HWY_TARGET_INCLUDE
#define HWY_TARGET_INCLUDE "finite_scan.cpp"
#include <hwy/foreach_target.h>
#include <hwy/highway.h>
#include <hwy/targets.h>

HWY_BEFORE_NAMESPACE();
namespace mathforge::detail::HWY_NAMESPACE {
namespace hn = hwy::HWY_NAMESPACE;

ScanResult Scan(const double* data, std::size_t count) {
#if HWY_HAVE_FLOAT64
    const hn::ScalableTag<double> d;
    const auto lanes = hn::Lanes(d);
    const auto infinity = hn::Set(d, std::numeric_limits<double>::infinity());
    const char* target = hwy::TargetName(HWY_TARGET);
    std::size_t i = 0;
    for (; count - i >= lanes; i += lanes) {
        // Ordered comparison rejects both infinities and unordered NaNs.
        if (!hn::AllTrue(d, hn::Lt(hn::Abs(hn::LoadU(d, data + i)), infinity))) {
            return {false, "highway", target};
        }
    }
    return {portable_finite(std::span(data, count).subspan(i)), "highway", target};
#else
    return {portable_finite({data, count}), "portable", "scalar"};
#endif
}
} // namespace mathforge::detail::HWY_NAMESPACE
HWY_AFTER_NAMESPACE();

#if HWY_ONCE
namespace mathforge::detail {

namespace {
using ScanFunction = ScanResult (*)(const double*, std::size_t);

ScanFunction compiled_scan(ScanImplementation implementation) {
    switch (implementation) {
    case ScanImplementation::portable:
        return nullptr;
    case ScanImplementation::avx2:
        return HWY_CHOOSE_AVX2(Scan);
    case ScanImplementation::neon:
        return HWY_CHOOSE_NEON(Scan);
    case ScanImplementation::neon_without_aes:
        return HWY_CHOOSE_NEON_WITHOUT_AES(Scan);
    case ScanImplementation::neon_bf16:
#ifdef HWY_CHOOSE_NEON_BF16
        return HWY_CHOOSE_NEON_BF16(Scan);
#else
        return nullptr;
#endif
    case ScanImplementation::sve2_128:
        return HWY_CHOOSE_SVE2_128(Scan);
    }
    return nullptr;
}
// Restrict the first execution adapter to targets with established prerequisites.
bool platform_eligible(ScanImplementation implementation) {
    namespace cpu = forge::platform::cpu;
    switch (implementation) {
    case ScanImplementation::avx2:
        return cpu::eligible(cpu::Isa::avx2);
    case ScanImplementation::neon_without_aes:
        return cpu::eligible(cpu::Isa::neon_fp);
    default:
        return false;
    }
}

bool highway_eligible(ScanImplementation implementation) {
    const auto supported = hwy::SupportedTargets();
    switch (implementation) {
    case ScanImplementation::avx2:
        return (supported & HWY_AVX2) != 0;
    case ScanImplementation::neon_without_aes:
        return (supported & HWY_NEON_WITHOUT_AES) != 0;
    default:
        return false;
    }
}
} // namespace

bool scan_implementation_available(ScanImplementation implementation) {
    return implementation == ScanImplementation::portable ||
           compiled_scan(implementation) != nullptr;
}

ScanExecution scan_finite_report(std::span<const double> samples, ScanPreference preference) {
    const auto decision =
        select_scan(preference, scan_implementation_available, platform_eligible, highway_eligible);
    if (decision.status == ScanSelectionStatus::selected) {
        if (const auto function = compiled_scan(decision.implementation)) {
            return {preference, decision, function(samples.data(), samples.size())};
        }
    }
    return {preference, decision, {portable_finite(samples), "portable", "scalar"}};
}

ScanResult scan_finite_preferred(std::span<const double> samples, ScanPreference preference) {
    return scan_finite_report(samples, preference).result;
}

ScanExecution scan_finite_automatic_report(std::span<const double> samples) {
    static constexpr auto records = production_scan_policy(
        MATHFORGE_SCAN_TARGET, MATHFORGE_SCAN_CONFIGURATION, MATHFORGE_SCAN_PROVIDER);
    thread_local ScanPreferenceCache cache(scan_identity().view(), records);
    return scan_finite_report(samples, cache.preference(samples.size()));
}

ScanResult scan_finite(std::span<const double> samples) {
    return scan_finite_automatic_report(samples).result;
}
} // namespace mathforge::detail
#endif
#else
#include "scan_selector.hpp"
namespace mathforge::detail {
ScanExecution scan_finite_report(std::span<const double> samples, ScanPreference preference) {
    const auto reject = [](ScanImplementation) { return false; };
    const auto decision = select_scan(preference, scan_implementation_available, reject, reject);
    return {preference, decision, {portable_finite(samples), "portable", "scalar"}};
}

ScanResult scan_finite_preferred(std::span<const double> samples, ScanPreference preference) {
    return scan_finite_report(samples, preference).result;
}

bool scan_implementation_available(ScanImplementation implementation) {
    return implementation == ScanImplementation::portable;
}

ScanExecution scan_finite_automatic_report(std::span<const double> samples) {
    return scan_finite_report(samples,
                              {ScanImplementation::portable, ScanPolicyStatus::unknown_identity});
}

ScanResult scan_finite(std::span<const double> samples) {
    return scan_finite_automatic_report(samples).result;
}
} // namespace mathforge::detail
#endif
