#include "finite_scan.hpp"

#ifdef MATHFORGE_USE_HIGHWAY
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
HWY_EXPORT(Scan);

ScanResult scan_finite(std::span<const double> samples) {
    return HWY_DYNAMIC_DISPATCH(Scan)(samples.data(), samples.size());
}
} // namespace mathforge::detail
#endif
#else
namespace mathforge::detail {
ScanResult scan_finite(std::span<const double> samples) {
    return {portable_finite(samples), "portable", "scalar"};
}
} // namespace mathforge::detail
#endif
